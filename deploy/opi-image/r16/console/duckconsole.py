"""Unified DuckBuddy web console: control, AI dialog/agent, monitoring, and system config."""

import argparse
import base64
import html
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent


def _add_sys_paths():
    candidates = (
        HERE,
        HERE.parent,
        HERE.parent / "persona",
        HERE.parent / "duckbrain",
        HERE.parents[2] / "tools" / "duckweb" if len(HERE.parents) >= 3 else None,
        HERE.parents[2] / "tools" / "persona" if len(HERE.parents) >= 3 else None,
    )
    for folder in candidates:
        if folder and folder.is_dir():
            text = str(folder)
            if text not in sys.path:
                sys.path.append(text)


_add_sys_paths()

import duckweb  # noqa: E402
import persona_settings  # noqa: E402
from robot_control import CommandError, JOINTS, RobotControl  # noqa: E402

try:
    import ai_settings  # noqa: E402
except ImportError:
    ai_settings = None

ROBOT = os.environ.get("DUCK_CONSOLE_ROBOT_SOCKET", "/tmp/robotd.sock")
DUCKLIFE_SOCKET = os.environ.get("DUCK_CONSOLE_DUCKLIFE_SOCKET", "/tmp/ducklife.sock")
REQUIRE_DUCKLIFE = os.environ.get("DUCK_CONSOLE_REQUIRE_DUCKLIFE", "").strip().lower() in ("1", "true", "yes")
_DUCKLIFE_SEEN_ONLINE = False
_DUCKLIFE_SYSTEMCTL_MISSING = False


def _has_ducklife_unit():
    """Return True when a ducklife.service unit file or enablement symlink exists on this host."""
    if os.name != "posix":
        return False
    for base in (Path.home() / ".config/systemd/user", Path("/etc/systemd/user"), Path("/usr/lib/systemd/user")):
        try:
            unit_file = base / "ducklife.service"
            if unit_file.exists() or unit_file.is_symlink():
                return True
            for pattern in ("*.wants/ducklife.service", "*.requires/ducklife.service"):
                for match in base.glob(pattern):
                    if match.exists() or match.is_symlink():
                        return True
        except OSError:
            continue
    return False


def _is_ducklife_unit_enabled():
    """Detect whether systemd user unit `ducklife.service` is enabled/active (zero false-cache window, zero Windows side effects)."""
    global _DUCKLIFE_SYSTEMCTL_MISSING
    if os.name != "posix":
        return False
    # Fast uncached filesystem check across ALL *.wants / *.requires dirs (matches WantedBy=robotd-dev.service AND default.target!)
    for base in (Path.home() / ".config/systemd/user", Path("/etc/systemd/user")):
        try:
            for pattern in ("*.wants/ducklife.service", "*.requires/ducklife.service"):
                for match in base.glob(pattern):
                    if match.exists() or match.is_symlink():
                        return True
        except OSError:
            continue
    if _DUCKLIFE_SYSTEMCTL_MISSING:
        return False
    for verb in ("is-active", "is-enabled"):
        try:
            res = subprocess.run(
                ["systemctl", "--user", verb, "ducklife.service"],
                capture_output=True,
                text=True,
                timeout=1.0,
            )
            out = (res.stdout or "").strip()
            if res.returncode == 0 or out in ("active", "activating", "reloading", "enabled", "enabled-runtime"):
                return True
        except FileNotFoundError:
            _DUCKLIFE_SYSTEMCTL_MISSING = True
            return False
        except (OSError, subprocess.TimeoutExpired):
            # Do NOT abort loop when `is-active` times out — still query `is-enabled`!
            continue
    return False
CONFIG = os.environ.get("DUCK_CONSOLE_ROBOT_CONFIG", str(Path.home() / "robot/active.toml"))
BRAIN_HEALTH_URL = os.environ.get("DUCK_CONSOLE_BRAIN_URL", "http://127.0.0.1:8210/health")
ASSETS = {
    "/console.css": "text/css; charset=utf-8",
    "/console.js": "text/javascript; charset=utf-8",
    "/persona.js": "text/javascript; charset=utf-8",
}
SERVICE_UNITS = (
    ("ducklife.service", "统一生命核心 ducklife"),
    ("robotd-dev.service", "运动控制 robotd"),
    ("lifed-dev.service", "生命与任务 lifed"),
    ("voiced-dev.service", "语音识别 voiced"),
    ("visiond-dev.service", "视觉服务 visiond"),
    ("tofd-dev.service", "测距服务 tofd"),
    ("padd-dev.service", "手柄服务 padd"),
    ("duckbrain-openrouter.service", "云端大模型网关"),
    ("duckweb-dev.service", "网页后台 duckweb"),
)
PERSONA_LOCK = threading.Lock()
AI_SETTINGS_LOCK = threading.Lock()


def live_robot(method, params=None):
    if not hasattr(socket, "AF_UNIX"):
        return None
    state = method == "robot.state"
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.7)
            sock.connect(ROBOT)
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "robot.subscribe" if state else method,
                "params": {"hz": 10} if state else params or {},
            }
            sock.sendall(json.dumps(payload).encode() + b"\n")
            with sock.makefile("rb") as stream:
                line = stream.readline(256 * 1024)
                if not line:
                    return None
                response = json.loads(line)
                if state:
                    if response.get("result", {}).get("accepted"):
                        packet_line = stream.readline(256 * 1024)
                        if not packet_line:
                            return None
                        packet = json.loads(packet_line)
                        if packet.get("method") == "robot.state":
                            return packet.get("params")
                    return None
            if "result" in response:
                return response["result"]
            if "error" in response:
                return {"accepted": False, "reason": response["error"].get("message", "控制接口拒绝了请求")}
    except (OSError, ValueError):
        return None


class SystemMonitor:
    """Zero-dependency Linux /proc & /sys telemetry collector with lightweight caching."""

    def __init__(self, config_path):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()
        self._prev_cpu = None
        self._cpu_pct = None
        self._services_cache = ([], 0.0)
        self._net_cache = ({"ssid": None, "ip": None}, 0.0)
        self._brain_cache = (None, 0.0)

    def _read_cpu_percent(self):
        try:
            line = Path("/proc/stat").read_text(encoding="ascii").splitlines()[0]
            parts = [int(x) for x in line.split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            total = sum(parts)
            if self._prev_cpu is not None:
                prev_idle, prev_total = self._prev_cpu
                d_total = total - prev_total
                d_idle = idle - prev_idle
                if d_total > 0:
                    self._cpu_pct = round(max(0.0, min(100.0, (1.0 - d_idle / d_total) * 100.0)), 1)
            self._prev_cpu = (idle, total)
        except (OSError, ValueError, IndexError):
            pass
        return self._cpu_pct

    @staticmethod
    def _read_memory():
        try:
            info = {}
            for line in Path("/proc/meminfo").read_text(encoding="ascii").splitlines():
                if ":" not in line:
                    continue
                key, rest = line.split(":", 1)
                val = rest.strip().split()[0]
                info[key] = int(val)
            total_kb = info.get("MemTotal")
            avail_kb = info.get("MemAvailable")
            if avail_kb is None and total_kb is not None:
                avail_kb = info.get("MemFree", 0) + info.get("Buffers", 0) + info.get("Cached", 0)
            if total_kb and avail_kb is not None:
                used_kb = max(0, total_kb - avail_kb)
                return {
                    "used_mb": round(used_kb / 1024.0),
                    "total_mb": round(total_kb / 1024.0),
                    "percent": round(used_kb * 100.0 / total_kb, 1),
                }
        except (OSError, ValueError, KeyError):
            pass
        return None

    @staticmethod
    def _read_disk():
        try:
            usage = shutil.disk_usage("/")
            if usage.total > 0:
                return {
                    "used_gb": round(usage.used / (1024 ** 3), 1),
                    "total_gb": round(usage.total / (1024 ** 3), 1),
                    "percent": round(usage.used * 100.0 / usage.total, 1),
                }
        except OSError:
            pass
        return None

    @staticmethod
    def _read_soc_temp():
        temps = []
        thermal_root = Path("/sys/class/thermal")
        if thermal_root.is_dir():
            for zone in thermal_root.glob("thermal_zone*/temp"):
                try:
                    raw = int(zone.read_text(encoding="ascii").strip())
                    deg = raw / 1000.0 if raw > 200 else float(raw)
                    if -20.0 <= deg <= 140.0:
                        temps.append(deg)
                except (OSError, ValueError):
                    continue
        return round(max(temps), 1) if temps else None

    @staticmethod
    def _read_uptime():
        try:
            return int(float(Path("/proc/uptime").read_text(encoding="ascii").split()[0]))
        except (OSError, ValueError, IndexError):
            return None

    @staticmethod
    def _read_release():
        info = {}
        try:
            for line in Path("/etc/duckbuddy-image-release").read_text(encoding="utf-8").splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    info[k.strip()] = v.strip().strip('"')
        except OSError:
            pass
        return info.get("DUCKBUDDY_IMAGE_REVISION"), info.get("DUCKBUDDY_IMAGE_VARIANT")

    def _detect_hardware_model(self, robot_info):
        walk_link = self.config_path.parent / "walk.toml"
        try:
            if walk_link.is_symlink():
                target = os.readlink(walk_link)
                if "hd1910" in target:
                    return "HD-1910 (2S)"
                if "hl2915" in target:
                    return "HL-2915 (3S)"
        except OSError:
            pass
        cells = (robot_info or {}).get("battery_cells")
        if cells == [2]:
            return "HD-1910 (2S)"
        if cells == [3]:
            return "HL-2915 (3S)"
        return None

    def services(self):
        now = time.monotonic()
        with self._lock:
            cached, at = self._services_cache
            if now - at < 3.0 and cached:
                return cached
        items = []
        if os.name == "posix" and shutil.which("systemctl"):
            show_ducklife = REQUIRE_DUCKLIFE or _DUCKLIFE_SEEN_ONLINE or _has_ducklife_unit()
            units = [pair for pair in SERVICE_UNITS if pair[0] != "ducklife.service" or show_ducklife]
            try:
                proc = subprocess.run(
                    ["systemctl", "--user", "is-active", *[u for u, _ in units]],
                    capture_output=True,
                    text=True,
                    timeout=1.5,
                )
                lines = [line.strip() for line in proc.stdout.splitlines()]
                for idx, (unit, label) in enumerate(units):
                    state = lines[idx] if idx < len(lines) else "unknown"
                    items.append({"unit": unit, "label": label, "state": state})
            except (OSError, subprocess.SubprocessError):
                items = [{"unit": u, "label": l, "state": "unknown"} for u, l in units]
        with self._lock:
            self._services_cache = (items, now)
        return items

    def net(self):
        now = time.monotonic()
        with self._lock:
            cached, at = self._net_cache
            if now - at < 4.0 and (cached.get("ip") or cached.get("ssid") or at > 0):
                return cached
        info = duckweb.network() if hasattr(duckweb, "network") else {"ssid": None, "ip": None}
        if not info.get("ip"):
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.connect(("10.255.255.255", 1))
                    info = {**info, "ip": s.getsockname()[0]}
            except OSError:
                pass
        with self._lock:
            self._net_cache = (info, now)
        return info

    def brain_health(self):
        now = time.monotonic()
        with self._lock:
            cached, at = self._brain_cache
            if now - at < 4.0 and at > 0:
                return cached
        data = None
        try:
            with urllib.request.urlopen(BRAIN_HEALTH_URL, timeout=0.45) as resp:
                data = json.loads(resp.read(16384))
        except (OSError, ValueError, urllib.error.URLError):
            data = None
        with self._lock:
            self._brain_cache = (data, now)
        return data

    def snapshot(self, robot_info=None, server_host=None):
        with self._lock:
            cpu_pct = self._read_cpu_percent()
        try:
            load_avg = [round(x, 2) for x in os.getloadavg()]
        except (OSError, AttributeError):
            load_avg = None
        soc_temp = self._read_soc_temp()
        if soc_temp is None and isinstance(robot_info, dict):
            soc_temp = robot_info.get("cpu_temp_c")
        rev, variant = self._read_release()
        return {
            "hostname": socket.gethostname(),
            "uptime_s": self._read_uptime(),
            "cpu_percent": cpu_pct,
            "cpu_cores": os.cpu_count(),
            "load_avg": load_avg,
            "cpu_temp_c": soc_temp,
            "memory": self._read_memory(),
            "disk": self._read_disk(),
            "image_revision": rev,
            "image_variant": variant,
            "hardware_model": self._detect_hardware_model(robot_info),
            "server_host": server_host,
        }


def _read_ai_settings_public():
    if ai_settings is not None:
        return ai_settings.public()
    return {
        "voice_mode": "human",
        "model": {"provider": "zhipu", "base_url": "https://open.bigmodel.cn/api/paas/v4", "model": "glm-4.6v-flash", "has_key": False},
        "tts": {"provider": "edge", "base_url": "", "model": "", "voice": "zh-CN-XiaoxiaoNeural", "has_key": False},
    }


def _save_ai_settings_portable(changes):
    """Save AI settings via ai_settings.save on Linux, or thread-locked portable fallback on Windows."""
    if ai_settings is None:
        raise ValueError("当前系统未安装 ai_settings 模块")
    if os.name == "posix":
        ai_settings.save(changes)
        return ai_settings.public()
    # Portable fallback for Windows demo/unit-test environments without fcntl.
    with AI_SETTINGS_LOCK:
        ai_settings.CONFIG.mkdir(parents=True, exist_ok=True)
        saved = ai_settings.read_saved()
        state = ai_settings.read(saved)
        credentials = saved.get("credentials", {})
        if "voice_mode" in changes:
            mode = changes["voice_mode"]
            if mode not in ("human", "duck"):
                raise ValueError("请选择人声或鸭语")
            state["voice_mode"] = mode
        for name in ("model", "tts"):
            if name in changes:
                if not isinstance(changes[name], dict):
                    raise ValueError("配置格式不正确")
                old = state[name]
                value = ai_settings.updated(name, changes[name], old)
                keys = credentials.setdefault(name, {})
                if "api_key" in old and old["base_url"]:
                    keys.setdefault(old["provider"], {})[old["base_url"]] = old["api_key"]
                base = value["base_url"]
                if base:
                    by_endpoint = keys.setdefault(value["provider"], {})
                    if "api_key" in value:
                        by_endpoint[base] = value["api_key"]
                    elif base in by_endpoint:
                        value["api_key"] = by_endpoint[base]
                state[name] = value
        if credentials:
            state["credentials"] = credentials
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ai_settings.CONFIG, delete=False) as out:
            json.dump(state, out, ensure_ascii=False)
            out.flush()
            os.fsync(out.fileno())
            tmp_name = out.name
        try:
            os.replace(tmp_name, ai_settings.CONFIG / "ai-settings.json")
        finally:
            Path(tmp_name).unlink(missing_ok=True)
    return ai_settings.public()


class DemoBackend:
    """Synthetic interactive backend for local preview (--demo). Never used on a live robot."""

    def __init__(self, temp_dir):
        self.t0 = time.monotonic()
        self.temp_dir = Path(temp_dir)
        policies_dir = self.temp_dir / "policies"
        policies_dir.mkdir(parents=True, exist_ok=True)
        (policies_dir / "roller.onnx").write_bytes(b"demo")
        self.lock = threading.Lock()
        self.mode = "walk"
        self.policy = "stand"
        self.limp = False
        self.rest = None
        self.vx = self.vy = self.vyaw = 0.0
        self.volume = 80
        self.roam = False
        self.mission_state = "running"
        self.mission_steps = [
            {"words": "站稳并检查前方通路", "status": "done", "note": "ToF 前方 1.42 m 空旷"},
            {"words": "向前走 0.5 米", "status": "running", "note": "已前进 0.31 m"},
            {"words": "左转 90° 并环视周围", "status": "pending", "note": ""},
        ]
        now = time.time()
        self.dialog = [
            {"t": now - 125, "who": "you", "text": "豆豆，来打个招呼吧。"},
            {"t": now - 123, "who": "duck", "text": "ga1 ga1！ni3 hao3 ya5！", "meaning": "你好呀！送你一个开心的点头，今天也一起加油。", "emotion": "开心", "via": "zhipu"},
            {"t": now - 62, "who": "you", "text": "往前走半米再看看左边有什么", "command": "mission"},
            {"t": now - 60, "who": "duck", "text": "hao3 de5，wo3 chu1 fa1 la5！", "meaning": "收到！我已经开始执行路线：前进 0.5 米，再左转 90° 看看周围。", "emotion": "好奇", "via": "mission"},
        ]
        self.events = [
            {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "start", "persona": "豆豆"},
            {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "heard", "text": "豆豆，来打个招呼吧。", "addressed": True, "yaw_deg": -8},
            {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "brain", "what": "express", "ok": True, "ms": 420, "say": "你好呀！"},
            {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "act", "what": "gesture", "name": "nod"},
        ]

    def call_robot(self, method, params=None):
        params = params or {}
        elapsed = time.monotonic() - self.t0
        with self.lock:
            if method == "robot.mode":
                return {"mode": self.mode}
            if method == "robot.setMode":
                target = params.get("mode")
                if target not in ("walk", "roller"):
                    return {"accepted": False, "reason": 'mode must be "walk" or "roller"'}
                self.mode = target
                self.policy = "walk" if target == "roller" else "stand"
                self.vx = self.vy = self.vyaw = 0.0
                return {"accepted": True}
            if method == "robot.subscribe":
                if self.mode == "roller":
                    return {
                        "accepted": True,
                        "walk": "roller.onnx",
                        "sitstand": "alpha_sitstand.onnx",
                        "ground_pick": "roller_crouch.onnx",
                        "kick_left": "ball_kick_left.onnx",
                        "kick_right": "ball_kick_right.onnx",
                    }
                return {
                    "accepted": True,
                    "stand": "hd1910_standup_clearance_13995.onnx",
                    "walk": "hd1910_walk_m6_lateral_9497.onnx",
                    "sitstand": "hd1910_m6_sitstand_8997.onnx",
                    "ground_pick": "hd1910_m6_ground-pick_8497.onnx",
                    "roulade": "hd1910_m6_roulade_11497.onnx",
                }
            if method == "robot.health":
                temps = self._temps(elapsed)
                max_i = max(range(len(temps)), key=lambda i: temps[i])
                return {
                    "healthy": True,
                    "degraded": False,
                    "battery": {"volts": round(7.64 - 0.02 * math.sin(elapsed * 0.1), 2), "percent": 78.0, "pack": "2S LiHV"},
                    "motors": {"hottest": JOINTS[max_i][0], "max_c": temps[max_i], "mean_c": round(sum(temps) / len(temps), 1)},
                    "cpu_temp_c": round(45.7 + 0.6 * math.sin(elapsed * 0.25), 1),
                    "control_loop": {"target_hz": 50.0, "achieved_hz": 50.0, "ticks": int(elapsed * 50) + 12400, "missed": 0, "last_tick_age_ms": 4},
                    "bus": {"consecutive_errors": 0, "startup_failures": 0},
                    "imu": {"ready": True, "stale_blocks": 2, "consecutive_stale_blocks": 0},
                }
            if method == "robot.state":
                temps = self._temps(elapsed)
                base_angles = [0.02, -0.05, 0.34, -0.68, 0.34, -0.08, 0.10, 0.04, 0.01, 0.0, -0.02, 0.05, 0.34, -0.68, 0.34]
                joints = [round(a + 0.018 * math.sin(elapsed * 1.4 + i * 0.5), 4) for i, a in enumerate(base_angles)]
                targets = [round(a + 0.015 * math.sin(elapsed * 1.4 + i * 0.5), 4) for i, a in enumerate(base_angles)]
                currents = [round(85 + (190 if i in (2, 3, 12, 13) else 45) + 22 * abs(math.sin(elapsed * 1.1 + i)), 0) for i in range(15)]
                if self.limp:
                    currents = [18.0] * 15
                return {
                    "t": round(elapsed, 2),
                    "policy": "held" if self.limp else self.policy,
                    "move": {"requested": [self.vx, self.vy, self.vyaw], "applied": [self.vx, self.vy, self.vyaw]},
                    "head": [0.0, 0.0, 0.0, 0.0],
                    "safety": {"fallen": False, "limp": self.limp, "gravity": [0.01, -0.01, -0.99], "gain": 0 if self.limp else 8},
                    "loop": {"hz": 50.0, "missed": 0, "read_ms": 1.85, "step_ms": 1.62, "write_ms": 0.74, "busy_ms": 4.21},
                    "joints": joints,
                    "targets": targets,
                    "temps_c": temps,
                    "currents_ma": currents,
                    "rest": self.rest,
                    "odom": {"position": [0.31, -0.04, 0.21], "yaw": 0.12},
                }
            if method == "robot.enable":
                self.limp = False
                self.rest = None
                self.policy = "walk" if params.get("on") else "stand"
                return {"accepted": True}
            if method == "robot.init":
                self.limp = False
                self.rest = None
                self.policy = "stand"
                return {"accepted": True}
            if method == "robot.relax":
                self.limp = True
                self.policy = "held"
                self.vx = self.vy = self.vyaw = 0.0
                return {"accepted": True}
            if method == "robot.rest":
                on = bool(params.get("on"))
                self.rest = {"phase": "resting", "deep": bool(params.get("deep")), "reason": "asked", "head_limp": bool(params.get("deep"))} if on else None
                self.limp = on
                self.policy = "held" if on else "stand"
                return {"accepted": True}
            if method == "robot.move":
                self.vx, self.vy, self.vyaw = params.get("vx", 0.0), params.get("vy", 0.0), params.get("vyaw", 0.0)
                return {"accepted": True}
            if method == "robot.stop":
                self.vx = self.vy = self.vyaw = 0.0
                return {"accepted": True}
            if method in ("robot.do", "robot.sound", "robot.head", "robot.mouth"):
                return {"accepted": True}
        return {"accepted": False, "reason": "演示模式未模拟该命令"}

    @staticmethod
    def _temps(elapsed):
        base = [28.4, 29.1, 31.8, 34.2, 29.6, 30.1, 28.8, 27.5, 27.2, 26.8, 28.6, 29.4, 32.1, 34.8, 29.9]
        return [round(v + 0.4 * math.sin(elapsed * 0.2 + i * 0.6), 1) for i, v in enumerate(base)]

    def system_snapshot(self, server_host):
        elapsed = time.monotonic() - self.t0
        return {
            "hostname": "duck-demo",
            "uptime_s": int(elapsed) + 4620,
            "cpu_percent": round(24.5 + 4.5 * math.sin(elapsed * 0.4), 1),
            "cpu_cores": 4,
            "load_avg": [0.42, 0.38, 0.31],
            "cpu_temp_c": round(45.7 + 0.6 * math.sin(elapsed * 0.25), 1),
            "memory": {"used_mb": 1168, "total_mb": 4096, "percent": 28.5},
            "disk": {"used_gb": 8.4, "total_gb": 29.1, "percent": 28.9},
            "image_revision": "r15",
            "image_variant": "preview",
            "hardware_model": "HD-1910 (2S)",
            "server_host": server_host,
        }

    def services(self):
        return [{"unit": u, "label": l, "state": "active"} for u, l in SERVICE_UNITS]

    def net(self):
        return {"ssid": "DuckLab-5G", "ip": "192.168.1.86"}

    def brain_health(self):
        pub = _read_ai_settings_public()
        return {
            "ok": True,
            "llm": True,
            "model": pub["model"]["model"],
            "configured_model": pub["model"]["model"],
            "provider": pub["model"]["provider"],
        }

    def life_state(self):
        pub = _read_ai_settings_public()
        with self.lock:
            return {
                "state": "PLAYING" if self.policy == "walk" else ("RESTING" if self.rest else "ATTENDING"),
                "battery_pct": 78.0,
                "max_c": 34.8,
                "brain_online": True,
                "voice_mode": pub.get("voice_mode", "human"),
                "clock": time.strftime("%H:%M"),
                "convo_s_left": 18,
                "volume": {"user": self.volume, "now": self.volume, "night_cap": False},
                "missions_mode": "real",
                "tof_m": 1.42,
                "roam": {"enabled": self.roam, "active": False, "why_not": "someone about", "home_m": 0.31, "leash_m": 1.2, "floor": "ok"},
                "mission": {
                    "mode": "real",
                    "state": self.mission_state,
                    "why": "" if self.mission_state != "cancelled" else "用户取消",
                    "sigma_m": 0.08,
                    "sigma_deg": 6,
                    "steps": list(self.mission_steps),
                },
                "social": 0.72,
                "curiosity": 0.64,
                "arousal": 0.51,
                "valence": 0.68,
                "energy": 0.84,
                "head_energy": 0.91,
                "perception": {"scene": "书桌前的平坦地板，前方约 1.4 米处有一张椅子", "age_s": 3, "people": 1},
                "dialog": list(self.dialog),
            }

    def say(self, text):
        now = time.time()
        name = persona_settings.read()["name"]
        with self.lock:
            self.dialog.append({"t": now, "who": "you", "text": text})
            if any(k in text for k in ("停", "别动", "取消")):
                self.mission_state = "cancelled"
                for step in self.mission_steps:
                    if step["status"] == "running":
                        step["status"] = "failed"
                        step["note"] = "已停止"
                reply = "好的，我立刻停下来啦。"
                via = "mission"
                emotion = "好奇"
            elif any(k in text for k in ("走", "转", "过去", "巡逻", "找")):
                self.mission_state = "running"
                self.mission_steps = [
                    {"words": "确认前方 ToF 通道安全", "status": "done", "note": "前方 1.42 m 空旷"},
                    {"words": text[:28], "status": "running", "note": "正在执行中…"},
                    {"words": "到达后原地停稳汇报", "status": "pending", "note": ""},
                ]
                reply = f"收到指令「{text}」，{name}现在开始执行！"
                via = "mission"
                emotion = "开心"
            elif any(k in text for k in ("看", "眼前", "拍")):
                reply = "我看到前面是一片整洁的桌面空间，光线不错，距离最近的物体约 1.4 米。"
                via = "vision"
                emotion = "好奇"
            else:
                reply = f"嘎嘎！{name}听见啦：{text}"
                via = _read_ai_settings_public()["model"]["provider"]
                emotion = "开心"
            self.dialog.append({
                "t": now + 0.6,
                "who": "duck",
                "text": "ga1 ga1！",
                "meaning": reply,
                "emotion": emotion,
                "via": via,
            })
            self.dialog = self.dialog[-30:]
            self.events.append({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "heard", "text": text, "addressed": True})
            self.events.append({"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kind": "brain", "what": via, "ok": True, "ms": 380, "say": reply[:24]})
            self.events = self.events[-40:]
        return {"ok": True}

    def preview_svg(self, photo=False):
        name = html.escape(persona_settings.read()["name"])
        ts = time.strftime("%H:%M:%S")
        tag = "PHOTO CAPTURE · 1280×720" if photo else "LIVE PREVIEW · 640×360"
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 360">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#E8E1FA"/>
      <stop offset="55%" stop-color="#D4C7F4"/>
      <stop offset="100%" stop-color="#FCEBB6"/>
    </linearGradient>
  </defs>
  <rect width="640" height="360" fill="url(#sky)"/>
  <ellipse cx="140" cy="310" rx="220" ry="60" fill="#FFFFFF" opacity="0.55"/>
  <ellipse cx="500" cy="325" rx="240" ry="70" fill="#FFF7E4" opacity="0.72"/>
  <rect x="24" y="276" width="236" height="30" rx="15" fill="#26211B" opacity="0.72"/>
  <circle cx="42" cy="291" r="4.5" fill="#4ADE80"/>
  <text x="55" y="295" fill="#FFFFFF" font-family="system-ui,sans-serif" font-size="12.5" font-weight="600">{tag}</text>
  <text x="616" y="296" text-anchor="end" fill="#4A3F6B" font-family="ui-monospace,monospace" font-size="13.5" font-weight="600">{ts}</text>
  <g transform="translate(236,52) scale(1.08)">
    <ellipse cx="78" cy="196" rx="54" ry="11" fill="#9A89CF" opacity="0.34"/>
    <!-- Back/left leg -->
    <rect x="40" y="138" width="18" height="24" rx="5" fill="#4F545E" stroke="#282420" stroke-width="2.6"/>
    <rect x="46" y="156" width="14" height="24" rx="4" fill="#2E323A" stroke="#282420" stroke-width="2.6"/>
    <path d="M36 176h28a7 7 0 0 1 7 7v5H31v-5a7 7 0 0 1 5-7Z" fill="#F8C63D" stroke="#282420" stroke-width="2.6"/>
    <rect x="30" y="186" width="42" height="8" rx="4" fill="#8452C9" stroke="#282420" stroke-width="2.4"/>
    <!-- Right leg -->
    <rect x="94" y="138" width="18" height="24" rx="5" fill="#5D626D" stroke="#282420" stroke-width="2.6"/>
    <rect x="92" y="156" width="14" height="24" rx="4" fill="#2E323A" stroke="#282420" stroke-width="2.6"/>
    <path d="M84 176h28a7 7 0 0 1 7 7v5H79v-5a7 7 0 0 1 5-7Z" fill="#F8C63D" stroke="#282420" stroke-width="2.6"/>
    <rect x="78" y="186" width="42" height="8" rx="4" fill="#8452C9" stroke="#282420" stroke-width="2.4"/>
    <!-- Hip servos & silver brackets -->
    <rect x="49" y="122" width="54" height="22" rx="6" fill="#2B2F37" stroke="#282420" stroke-width="2.6"/>
    <rect x="52" y="125" width="16" height="14" rx="5" fill="#DFE3EA" stroke="#282420" stroke-width="2.2"/>
    <rect x="84" y="125" width="16" height="14" rx="5" fill="#DFE3EA" stroke="#282420" stroke-width="2.2"/>
    <!-- Torso box -->
    <rect x="46" y="98" width="60" height="28" rx="10" fill="#6F747E" stroke="#282420" stroke-width="2.8"/>
    <path d="M55 104h42" stroke="#9EA4B0" stroke-width="3" stroke-linecap="round"/>
    <!-- Articulated servo neck -->
    <rect x="65" y="64" width="22" height="36" rx="5" fill="#2E323A" stroke="#282420" stroke-width="2.6"/>
    <rect x="68" y="75" width="16" height="6" rx="3" fill="#D5DAE2" stroke="#282420" stroke-width="1.8"/>
    <!-- Real DuckBuddy Head -->
    <path d="M36 44c0-22 16-36 41-36s41 14 41 36v8H36v-8Z" fill="#32363F" stroke="#282420" stroke-width="2.8"/>
    <path d="M43 45c0-17 13-28 34-28s34 11 34 28v5H43v-5Z" fill="#BEC3CC" stroke="#282420" stroke-width="2.2"/>
    <path d="M111 26c6 4 10 12 10 23l-4 15-8-10Z" fill="#F4C13A" stroke="#282420" stroke-width="2.4"/>
    <!-- Purple camera eye -->
    <circle cx="72" cy="34" r="13.5" fill="#8C59D0" stroke="#282420" stroke-width="2.6"/>
    <circle cx="72" cy="34" r="8.5" fill="#221D2E"/>
    <circle cx="72" cy="34" r="4.5" fill="#3B3154"/>
    <circle cx="75.5" cy="30.5" r="2.6" fill="#FFFFFF"/>
    <circle cx="69" cy="37" r="1.2" fill="#E3D5FF"/>
    <!-- Small ToF sensor -->
    <rect x="91" y="31" width="9" height="5.5" rx="2.7" fill="#23262E"/>
    <!-- Yellow lower duckbill jaw -->
    <path d="M35 51h84c1 10-7 17-22 18H57c-15-1-23-8-22-18Z" fill="#F9C93E" stroke="#282420" stroke-width="2.8"/>
    <path d="M40 55h74" stroke="#282420" stroke-width="2.2" stroke-linecap="round"/>
  </g>
  <text x="320" y="336" text-anchor="middle" fill="#4A3F6B" font-family="system-ui,sans-serif" font-size="15" font-weight="600">{name} · 演示机头模拟画面（连接实机后自动切换实时摄像头）</text>
</svg>"""
        return svg.encode("utf-8")


CONTROL = RobotControl(live_robot, CONFIG)
MONITOR = SystemMonitor(CONFIG)
DEMO = None


def _current_persona_name():
    try:
        return persona_settings.read()["name"]
    except Exception:
        return duckweb.load_persona().name


def _check_origin(handler):
    origin = handler.headers.get("Origin")
    host = handler.headers.get("Host")
    if origin and origin not in (f"http://{host}", f"https://{host}"):
        return False
    return True


class ConsoleHandler(duckweb.Handler):
    def _read_json_body(self, max_bytes=32768):
        if not _check_origin(self):
            self._json(dict(ok=False, reason="请求来源不正确"), 403)
            return None
        if self.headers.get_content_type() != "application/json":
            self._json(dict(ok=False, reason="请求必须使用 JSON 格式"), 415)
            return None
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= max_bytes:
                raise ValueError
            data = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(data, dict):
                raise ValueError
            return data
        except ValueError:
            self._json(dict(ok=False, reason="请求内容无效或超过长度限制"), 400)
            return None

    def do_GET(self):
        route = urlsplit(self.path)
        path = route.path
        query = parse_qs(route.query)
        if path in ("/", "/index.html"):
            page = (HERE / "console.html").read_text(encoding="utf-8")
            return self._send(
                200,
                page.replace("{{NAME}}", html.escape(_current_persona_name())).encode(),
                "text/html; charset=utf-8",
            )
        if path == "/name":
            info = persona_settings.read()
            page = (HERE / "persona.html").read_text(encoding="utf-8")
            for key, value in (
                ("NAME", info["name"]),
                ("ALIASES", info["aliases"]),
                ("PINYIN", info["pinyin"]),
            ):
                page = page.replace("{{" + key + "}}", html.escape(value))
            return self._send(200, page.encode(), "text/html; charset=utf-8")
        if path == "/dialog":
            page = duckweb.PAGE.replace("小白", html.escape(_current_persona_name())).replace(
                "<header>",
                '<header><a href="/" style="color:inherit">← 返回控制台</a> '
                '<a href="/name" style="color:inherit">改名</a>',
                1,
            )
            return self._send(200, page.encode(), "text/html; charset=utf-8")
        if path in ASSETS:
            return self._send(200, (HERE / path[1:]).read_bytes(), ASSETS[path])
        if path == "/api/console":
            snap = CONTROL.snapshot()
            host_header = self.headers.get("Host") or ""
            if DEMO is not None:
                sys_info = DEMO.system_snapshot(host_header)
                services = DEMO.services()
                net_info = DEMO.net()
            else:
                dl_state = self._ducklife_rpc("life.state")
                if isinstance(dl_state, dict) and dl_state.get("service") == "ducklife":
                    snap = {**snap, "controls": bool(dl_state.get("console_driving") and snap.get("ready"))}
                sys_info = MONITOR.snapshot(snap.get("robot"), host_header)
                services = MONITOR.services()
                net_info = MONITOR.net()
            payload = {
                **snap,
                "system": sys_info,
                "services": services,
                "net": net_info,
                "persona": {"name": _current_persona_name()},
                "demo": DEMO is not None,
                "ts": time.time(),
            }
            return self._json(payload)
        if path == "/api/console/preview":
            return self.camera(False)
        if path == "/api/console/persona":
            try:
                return self._json(dict(ok=True, persona=persona_settings.read()))
            except (OSError, ValueError) as error:
                return self._json(dict(ok=False, reason=str(error)), 500)
        if path == "/api/ai-settings":
            return self._json(_read_ai_settings_public())
        if path in ("/api/console/spatial", "/api/spatial/map"):
            if DEMO is not None:
                return self._json({
                    "ok": True,
                    "service": "ducklife-demo",
                    "demo": True,
                    "capability_flags": {
                        "tof_projection_calibrated": False,
                        "odom_tracking_ok": True,
                        "map_registered": False,
                        "passage_bound": False,
                        "dynamic_window_ready": False,
                        "lightnav_ready": False,
                        "places_ready": True,
                        "reloc_verified": False,
                    },
                    "map_2d": {"resolution_m": 0.05, "occupied_count": 0, "free_count": 0, "occupied_xy_m": []},
                    "frontiers": [],
                    "places": [],
                    "passages": [],
                })
            sp = self._ducklife_rpc("spatial.map_preview", timeout=1.5)
            if sp is None:
                return self._json({"ok": False, "reason": "ducklife_unavailable"}, 503)
            if not sp.get("ok", True):
                return self._json(sp, 503)
            return self._json(sp)
        if path == "/api/console/ai":
            include_events = query.get("events") == ["1"]
            ai_pub = _read_ai_settings_public()
            model_cfg = ai_pub.get("model") or {}
            model_configured = bool(model_cfg.get("has_key") or model_cfg.get("provider") == "compatible")
            using_ducklife = False
            life_source = "demo" if DEMO is not None else "lifed"
            if DEMO is not None:
                life = DEMO.life_state()
                vision = {"mode": "idle", "last_look": {"present": True, "activity": "looking_at_duck"}}
                brain = DEMO.brain_health()
                net_info = DEMO.net()
                events = list(DEMO.events) if include_events else []
            else:
                args = getattr(self.server, "args", None)
                lifed_sock = getattr(args, "lifed", "/tmp/lifed.sock")
                vision_sock = getattr(args, "vision", "/tmp/visiond.sock")
                dl_life = self._ducklife_rpc("life.state")
                if isinstance(dl_life, dict) and dl_life.get("service") == "ducklife":
                    life = dl_life
                    using_ducklife = True
                    life_source = "ducklife"
                elif dl_life is not None or self._ducklife_required():
                    # ducklife is configured/active but timed out or restarting: NEVER silently fall back to lifed!
                    life = dl_life
                    using_ducklife = False
                    life_source = "ducklife_unavailable"
                else:
                    life = duckweb.rpc(lifed_sock, "life.state", timeout=1.5)
                    life_source = "lifed" if life is not None else "unavailable"
                vision = duckweb.rpc(vision_sock, "vision.state", timeout=1.5)
                brain = MONITOR.brain_health()
                net_info = MONITOR.net()
                events = []
                if include_events and life is not None and life_source in ("ducklife", "lifed"):
                    ev_res = (
                        self._ducklife_rpc("life.events", {"n": 30})
                        if using_ducklife
                        else duckweb.rpc(lifed_sock, "life.events", {"n": 30}, timeout=1.5)
                    )
                    events = (ev_res or {}).get("events") or []
            return self._json({
                "life": life,
                "life_source": life_source,
                "spatial": (life.get("spatial") if isinstance(life, dict) else None),
                "anima": (life.get("anima") if isinstance(life, dict) else None),
                "latency_summary": (life.get("latency_summary") if isinstance(life, dict) else None),
                "vision": vision,
                "events": events,
                "ai": ai_pub,
                "brain": brain,
                "model_configured": model_configured,
                "net": net_info,
                "persona_name": _current_persona_name(),
                "demo": DEMO is not None,
                "now": time.time(),
            })
        return super().do_GET()

    def _ducklife_required(self):
        """Return True whenever ducklife is the active/configured single MotionOwner (forbids r15 CONTROL bypass!)."""
        global _DUCKLIFE_SEEN_ONLINE
        if DEMO is not None:
            return False
        if REQUIRE_DUCKLIFE:
            return True
        args = getattr(self.server, "args", None)
        if getattr(args, "ducklife", None) is not None:
            return True
        if os.environ.get("DUCK_CONSOLE_DUCKLIFE_SOCKET"):
            return True
        if _is_ducklife_unit_enabled():
            return True
        if _DUCKLIFE_SEEN_ONLINE:
            # P1-21: If operator cleanly rolled back from ducklife to lifed (unit disabled, ducklife socket gone,
            # AND legacy lifed socket answers `life.state`), clear `_DUCKLIFE_SEEN_ONLINE` without needing restart!
            dl_target = DUCKLIFE_SOCKET
            dl_exists = isinstance(dl_target, str) and bool(dl_target) and os.path.exists(dl_target)
            if not dl_exists:
                lifed_sock = getattr(args, "lifed", "/tmp/lifed.sock")
                if lifed_sock and isinstance(duckweb.rpc(lifed_sock, "life.state", {}, timeout=0.5), dict):
                    _DUCKLIFE_SEEN_ONLINE = False
                    return False
            return True
        return False

    def camera(self, photo):
        if DEMO is not None:
            return self._send(200, DEMO.preview_svg(photo=photo), "image/svg+xml; charset=utf-8")
        # Phase 1/4 single-source lock-free read (P1-21): when ducklife is active/required, NEVER fall through
        # to `vision.console_frame` (neither passive preview nor active photo!) which grabs camera behind ducklife!
        peek = self._ducklife_rpc("vision.peek", {"max_age_s": 2.0})
        if isinstance(peek, dict) and peek.get("ok") and isinstance(peek.get("jpeg_b64"), str):
            try:
                return self._send(200, base64.b64decode(peek["jpeg_b64"], validate=True), "image/jpeg")
            except ValueError:
                pass
        if peek is not None or self._ducklife_required():
            reason = (peek.get("reason") if isinstance(peek, dict) else None) or "ducklife FrameHub 暂无可用画面"
            return self._json(dict(ok=False, reason=reason), 503)
        result = duckweb.rpc(
            self.server.args.vision,
            "vision.console_frame",
            {"photo": photo},
            timeout=10 if photo else 7,
        )
        if not result or not result.get("ok"):
            reason = (result or {}).get("reason") or "摄像头服务未就绪"
            return self._json(dict(ok=False, reason=reason), 503)
        try:
            image = base64.b64decode(result["jpeg_b64"], validate=True)
        except (KeyError, ValueError):
            return self._json(dict(ok=False, reason="摄像头没有返回有效照片"), 502)
        return self._send(200, image, "image/jpeg")

    def save_persona(self, data):
        with PERSONA_LOCK:
            try:
                name = persona_settings.save(data)
                updated = persona_settings.read()
            except ValueError as error:
                return self._json(dict(ok=False, reason=str(error)), 400)
            except OSError:
                return self._json(dict(ok=False, reason="无法写入名字与性格设置"), 500)
            if DEMO is not None:
                applied = True
            else:
                try:
                    result = subprocess.run(
                        [
                            "systemctl", "--user", "try-restart",
                            "ducklife.service", "lifed-dev.service", "voiced-dev.service",
                            "duckbrain-openrouter.service", "duck-wifi-setup.service",
                        ],
                        capture_output=True,
                        timeout=15,
                    )
                    applied = result.returncode == 0
                except (OSError, subprocess.TimeoutExpired):
                    applied = False
        reply = dict(ok=True, name=name, persona=updated, applied=applied)
        if not applied:
            reply["reason"] = "配置已保存，语音或对话服务暂未重新加载。请点重试，或重启鸭子后生效。"
        return self._json(reply)

    def _life_rpc(self, method, params, timeout=None):
        if timeout is None:
            timeout = 35.0 if (method == "life.event" and isinstance(params, dict) and params.get("type") == "say") else 2.5
        dl = self._ducklife_rpc(method, params, timeout=timeout)
        if dl is not None:
            return dl
        # P1-21: When ducklife is required/enabled, NEVER fall through to legacy lifed behind ducklife!
        if self._ducklife_required():
            return None
        args = getattr(self.server, "args", None)
        lifed_sock = getattr(args, "lifed", "/tmp/lifed.sock")
        return duckweb.rpc(lifed_sock, method, params, timeout=timeout)

    def _ducklife_rpc(self, method, params=None, timeout=1.5):
        """Call unified ducklife RPC; returns None ONLY when ducklife is absent (ENOENT / ECONNREFUSED).

        Transient connect errors (e.g. EAGAIN) or post-send timeouts NEVER fall through to r15
        CONTROL.act — eliminating any chance of bypassing MotionOwner while ducklife is live!
        """
        if DEMO is not None:
            return None
        args = getattr(self.server, "args", None)
        target = getattr(args, "ducklife", None) or DUCKLIFE_SOCKET
        if not target:
            return None
        import errno as _errno
        absent_errnos = {_errno.ENOENT, _errno.ECONNREFUSED}
        sent = False
        for attempt in range(2):
            try:
                if isinstance(target, tuple):
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                else:
                    if not hasattr(socket, "AF_UNIX") or not os.path.exists(str(target)):
                        return None
                    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                with sock:
                    sock.settimeout(timeout)
                    sock.connect(target)
                    req = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}
                    sock.sendall((json.dumps(req, ensure_ascii=False) + "\n").encode("utf-8"))
                    sent = True
                    line = sock.makefile("rb").readline(4 * 1024 * 1024)
                    if not line:
                        return {"ok": False, "outcome_unknown": True, "reason": "动作已发送至 ducklife，但连接中断（结果未知）"}
                    resp = json.loads(line.decode("utf-8"))
                    if "result" in resp:
                        global _DUCKLIFE_SEEN_ONLINE
                        _DUCKLIFE_SEEN_ONLINE = True
                        return resp["result"]
                    if "error" in resp:
                        return {"ok": False, "reason": resp["error"].get("message", "控制接口拒绝了请求")}
                    return {"ok": False, "outcome_unknown": True, "reason": "ducklife 返回了未知响应"}
            except (FileNotFoundError, ConnectionRefusedError):
                return None
            except OSError as exc:
                if sent:
                    return {"ok": False, "outcome_unknown": True, "reason": "动作已发送至 ducklife，等待回执超时（结果未知），已禁止旁路重发"}
                if getattr(exc, "errno", None) in absent_errnos:
                    return None
                if attempt == 0 and getattr(exc, "errno", None) in (_errno.EAGAIN, _errno.EWOULDBLOCK, _errno.EINTR):
                    time.sleep(0.03)
                    continue
                return {"ok": False, "busy": True, "reason": "ducklife 暂时繁忙，已禁止旁路直写 robotd"}
            except ValueError:
                return {"ok": False, "outcome_unknown": True, "reason": "ducklife 响应解析失败"} if sent else None
        return None

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/ai-settings":
            data = self._read_json_body(max_bytes=8192)
            if data is None:
                return
            try:
                settings = _save_ai_settings_portable(data)
            except ValueError as error:
                return self._json(dict(ok=False, reason=str(error)), 400)
            except OSError:
                return self._json(dict(ok=False, reason="无法保存 API 配置"), 500)
            return self._json(dict(ok=True, settings=settings))

        if not path.startswith("/api/console/"):
            return super().do_POST()

        data = self._read_json_body(max_bytes=32768)
        if data is None:
            return

        if path == "/api/console/persona":
            return self.save_persona(data)

        if path == "/api/console/camera":
            if DEMO is not None:
                return self._json(dict(ok=True))
            try:
                result = subprocess.run(
                    ["systemctl", "--user", "start", "visiond-dev.service"],
                    capture_output=True,
                    text=True,
                    timeout=6,
                )
            except (OSError, subprocess.TimeoutExpired):
                return self._json(dict(ok=False, reason="摄像头服务启动失败"), 503)
            if result.returncode:
                return self._json(dict(ok=False, reason="摄像头服务启动失败"), 503)
            return self._json(dict(ok=True))

        if path == "/api/console/photo":
            return self.camera(True)

        if path == "/api/console/ai/say":
            text = str(data.get("text", "")).strip()[:2000]
            if not text:
                return self._json(dict(ok=False, reason="请输入要发送的内容"), 400)
            if DEMO is not None:
                return self._json(DEMO.say(text))
            # Release stale web_manual / emergency_stop atomically (guarded by observed owner + epoch!)
            if text.strip(" 。！!？?.,") not in ("停", "停下", "停止", "别动", "住手", "暂停", "stop", "STOP"):
                st_cur = self._ducklife_rpc("life.state", {}, timeout=1.5)
                if isinstance(st_cur, dict) and st_cur.get("owner_kind") in ("web_manual", "emergency_stop"):
                    rel_params = {"expected_owner": st_cur.get("owner_kind")}
                    if isinstance(st_cur.get("exec_epoch"), int) and not isinstance(st_cur.get("exec_epoch"), bool):
                        rel_params["expected_epoch"] = st_cur["exec_epoch"]
                    self._ducklife_rpc("console.release_manual", rel_params, timeout=1.5)
            res = self._life_rpc(
                "life.event",
                {"type": "say", "text": text, "addressed": True, "named": True, "via": "typed"},
            )
            if not res:
                return self._json(dict(ok=False, reason="生命服务 lifed 未运行，请先启用整机服务"), 503)
            if isinstance(res, dict) and res.get("outcome_unknown"):
                is_stop_err = "stop_acked" in res or res.get("kind") == "stop"
                reason_msg = (
                    "急停已发但底层刹停未确认"
                    if is_stop_err
                    else str(res.get("reason") or "指令已发送，但等待小鸭子回复超时")
                )
                out = dict(ok=False, outcome_unknown=True, reason=reason_msg)
                if "stop_acked" in res:
                    out["stop_acked"] = bool(res["stop_acked"])
                return self._json(out, 504)
            if isinstance(res, dict) and res.get("busy"):
                return self._json(res, 503)
            if isinstance(res, dict) and res.get("accepted") is False:
                return self._json(dict(ok=False, **{k: v for k, v in res.items() if k != "ok"}), 503)
            return self._json(dict(ok=True, **({k: v for k, v in res.items() if k in ("kind", "reply", "task_id")} if isinstance(res, dict) else {})))

        if path == "/api/console/ai/look":
            question = str(data.get("text", "")).strip()[:400] or "帮我看看眼前有什么"
            if DEMO is not None:
                return self._json(DEMO.say(question))
            st_cur = self._ducklife_rpc("life.state", {}, timeout=1.5)
            if isinstance(st_cur, dict) and st_cur.get("owner_kind") in ("web_manual", "emergency_stop"):
                rel_params = {"expected_owner": st_cur.get("owner_kind")}
                if isinstance(st_cur.get("exec_epoch"), int) and not isinstance(st_cur.get("exec_epoch"), bool):
                    rel_params["expected_epoch"] = st_cur["exec_epoch"]
                self._ducklife_rpc("console.release_manual", rel_params, timeout=1.5)
            res = self._life_rpc(
                "life.event",
                {"type": "say", "text": question, "addressed": True, "named": True, "via": "typed"},
            )
            if not res:
                return self._json(dict(ok=False, reason="生命服务 lifed 未运行，无法拍照识图"), 503)
            if isinstance(res, dict) and res.get("outcome_unknown"):
                is_stop_err = "stop_acked" in res or res.get("kind") == "stop"
                reason_msg = (
                    "急停已发但底层刹停未确认"
                    if is_stop_err
                    else str(res.get("reason") or "识图已发送，但等待小鸭子回复超时")
                )
                out = dict(ok=False, outcome_unknown=True, reason=reason_msg)
                if "stop_acked" in res:
                    out["stop_acked"] = bool(res["stop_acked"])
                return self._json(out, 504)
            if isinstance(res, dict) and res.get("busy"):
                return self._json(res, 503)
            if isinstance(res, dict) and res.get("accepted") is False:
                return self._json(dict(ok=False, **{k: v for k, v in res.items() if k != "ok"}), 503)
            return self._json(dict(ok=True, **({k: v for k, v in res.items() if k in ("kind", "reply", "task_id")} if isinstance(res, dict) else {})))

        if path == "/api/console/ai/stop":
            if DEMO is not None:
                return self._json(DEMO.say("停止"))
            # Route directly into ducklife MotionOwner when running (single stop authority!)
            stop_params = {"reason": "web_ai_stop"}
            if isinstance(data.get("client"), str) and data.get("client"):
                stop_params["client"] = data["client"]
            if isinstance(data.get("sequence"), int) and not isinstance(data.get("sequence"), bool):
                stop_params["sequence"] = data["sequence"]
            dl_stop = self._ducklife_rpc("console.stop", stop_params)
            if dl_stop is not None:
                if dl_stop.get("outcome_unknown"):
                    return self._json(dl_stop, 504)
                if dl_stop.get("busy"):
                    return self._json(dl_stop, 503)
                return self._json(dl_stop, 200 if dl_stop.get("ok") else 409)
            if self._ducklife_required():
                return self._json(dict(ok=False, reason="ducklife 未响应，急停未确认"), 503)
            # P0-05b: Never return HTTP 200 `ok=True` when direct H0 `CONTROL.act("stop")` failed!
            # Legacy `lifed` `accepted=True` only means event enqueued, NOT confirmed physical stop.
            direct_ok = False
            try:
                CONTROL.act("stop", {})
                direct_ok = True
            except CommandError:
                direct_ok = False
            res = self._life_rpc(
                "life.event",
                {"type": "say", "text": "停止", "addressed": True, "named": True, "via": "typed"},
            )
            lifed_ok = isinstance(res, dict) and res.get("accepted") is True
            if not direct_ok:
                reason_s = (
                    "底层急停未确认（仅 lifed 已入队，请检查机器人状态）"
                    if lifed_ok
                    else "急停失败：底层控制与 lifed 均未确认"
                )
                return self._json(
                    dict(ok=False, direct_stop_ok=False, lifed_accepted=lifed_ok, reason=reason_s),
                    503,
                )
            return self._json(
                dict(
                    ok=True,
                    direct_stop_ok=True,
                    lifed_accepted=lifed_ok,
                    reason=None if lifed_ok else "底层已停，但 lifed 未受理",
                )
            )

        if path == "/api/console/ai/volume":
            try:
                value = max(20, min(100, int(data.get("value"))))
            except (TypeError, ValueError):
                return self._json(dict(ok=False, reason="音量须为 20–100 之间的数字"), 400)
            if DEMO is not None:
                DEMO.volume = value
                return self._json(dict(ok=True, value=value))
            res = self._life_rpc("life.event", {"type": "volume", "set": value})
            if not res:
                return self._json(dict(ok=False, reason="生命服务未运行，暂无法调音量"), 503)
            if isinstance(res, dict) and res.get("outcome_unknown"):
                return self._json(
                    dict(ok=False, outcome_unknown=True, reason=str(res.get("reason") or "调节音量超时，结果未知")),
                    504,
                )
            if isinstance(res, dict) and (
                res.get("ok") is False
                or res.get("busy")
                or res.get("accepted") is False
                or res.get("applied") is False
            ):
                return self._json(
                    dict(
                        ok=False,
                        value=res.get("volume", value),
                        applied=bool(res.get("applied", False)),
                        reason=str(res.get("reason") or "调节音量失败"),
                    ),
                    503,
                )
            return self._json(dict(ok=True, value=res.get("volume", value) if isinstance(res, dict) else value))

        if path == "/api/console/ai/scan":
            if DEMO is not None:
                return self._json(DEMO.say("扫码连网"))
            res = self._life_rpc("life.event", {"type": "say", "text": "连网", "addressed": True, "named": True})
            if not res:
                return self._json(dict(ok=False, reason="生命服务未运行"), 503)
            if isinstance(res, dict) and res.get("outcome_unknown"):
                return self._json(
                    dict(ok=False, outcome_unknown=True, reason=str(res.get("reason") or "启动扫码超时，结果未知")),
                    504,
                )
            if isinstance(res, dict) and (
                res.get("ok") is False
                or res.get("busy")
                or res.get("accepted") is False
                or res.get("applied") is False
            ):
                return self._json(
                    dict(
                        ok=False,
                        reason=str(res.get("reason") or res.get("reply") or "启动扫码失败"),
                    ),
                    503,
                )
            return self._json(dict(ok=True, reply=res.get("reply") if isinstance(res, dict) else None))

        if path == "/api/console/ai/roam":
            if type(data.get("on")) is not bool:
                return self._json(dict(ok=False, reason="开关参数无效"), 400)
            if DEMO is not None:
                DEMO.roam = bool(data["on"])
                return self._json(dict(ok=True, enabled=DEMO.roam))
            res = self._life_rpc("life.event", {"type": "roam", "on": bool(data["on"])})
            if not res:
                return self._json(dict(ok=False, reason="当前 lifed 未响应或不支持自主闲逛"), 503)
            return self._json(dict(ok=bool(res.get("accepted")), enabled=res.get("enabled"), reason=res.get("why")))

        if path != "/api/console/action" or not isinstance(data.get("action"), str):
            return self._json(dict(ok=False, reason="未知操作"), 404)
        if "direction" in data and data["direction"] is not None and not isinstance(data["direction"], str):
            return self._json(dict(ok=False, reason="方向无效"), 400)
        # Phase 1/4 single motion authority: route console actions through ducklife MotionOwner!
        dl_res = self._ducklife_rpc("console.action", {"action": data["action"], "data": data}, timeout=5.0)
        if dl_res is not None:
            if dl_res.get("outcome_unknown"):
                return self._json(dl_res, 504)
            if dl_res.get("busy"):
                return self._json(dl_res, 503)
            return self._json(dl_res, 200 if dl_res.get("ok") else 409)
        if self._ducklife_required():
            # Restart-window sovereignty fence: NEVER bypass MotionOwner via legacy CONTROL.act when ducklife owns the robot!
            return self._json(
                dict(ok=False, busy=True, reason="ducklife 服务重启或暂不可用，已禁止旁路直写 robotd"),
                503,
            )
        try:
            return self._json(CONTROL.act(data["action"], data))
        except CommandError as error:
            return self._json(dict(ok=False, reason=str(error)), 409)


def run_demo_server(bind="127.0.0.1", port=18088):
    """Run an isolated local preview server with synthetic telemetry and temp config storage."""
    global CONTROL, DEMO
    from http.server import ThreadingHTTPServer

    temp_dir = Path(tempfile.mkdtemp(prefix="duckconsole-demo-"))
    demo_persona = temp_dir / "persona.json"
    os.environ["DUCK_PERSONA"] = str(demo_persona)
    persona_settings.PATH = demo_persona
    if ai_settings is not None:
        ai_settings.CONFIG = temp_dir / "config"
        ai_settings.CONFIG.mkdir(parents=True, exist_ok=True)
    DEMO = DemoBackend(temp_dir)
    CONTROL = RobotControl(DEMO.call_robot, temp_dir / "duck.toml")

    class _DemoArgs:
        lifed = "/tmp/lifed.sock"
        vision = "/tmp/visiond.sock"

    srv = ThreadingHTTPServer((bind, port), ConsoleHandler)
    srv.args = _DemoArgs()
    print(time.strftime("%H:%M:%S"), f"duckconsole --demo on http://{bind}:{port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    if "--demo" in sys.argv:
        parser = argparse.ArgumentParser(description="DuckBuddy console local preview")
        parser.add_argument("--demo", action="store_true")
        parser.add_argument("--bind", default="127.0.0.1")
        parser.add_argument("--port", type=int, default=18088)
        opts = parser.parse_args()
        run_demo_server(opts.bind, opts.port)
    else:
        duckweb.Handler = ConsoleHandler
        duckweb.main()
