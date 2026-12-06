"""Read robotd's policy catalog, mode & servo telemetry, and submit bounded operator inputs."""

import math
import re
import threading
import time
import tomllib
from pathlib import Path

JOINTS = (
    ("left_hip_yaw", "左髋偏航", "left_leg"),
    ("left_hip_roll", "左髋翻滚", "left_leg"),
    ("left_hip_pitch", "左髋俯仰", "left_leg"),
    ("left_knee", "左膝", "left_leg"),
    ("left_ankle", "左踝", "left_leg"),
    ("neck_pitch", "颈部俯仰", "head"),
    ("head_pitch", "头部俯仰", "head"),
    ("head_yaw", "头部偏航", "head"),
    ("head_roll", "头部翻滚", "head"),
    ("mouth", "嘴巴", "head"),
    ("right_hip_yaw", "右髋偏航", "right_leg"),
    ("right_hip_roll", "右髋翻滚", "right_leg"),
    ("right_hip_pitch", "右髋俯仰", "right_leg"),
    ("right_knee", "右膝", "right_leg"),
    ("right_ankle", "右踝", "right_leg"),
)
JOINT_LABELS = {key: label for key, label, _ in JOINTS}

POLICIES = {
    "stand": "起身／站立",
    "walk": "行走 / 主步态",
    "sitstand": "坐站",
    "ground_pick": "地面叼取",
    "lie": "趴下",
    "roulade": "前滚翻",
    "kick_left": "左脚踢",
    "kick_right": "右脚踢",
}
REQUIRES = {
    "wake": ("stand", "sitstand", "lie", "walk"),
    "stand": ("stand", "sitstand"),
    "sleep": ("sitstand", "lie"),
    "sit": ("sitstand",),
    "lie": ("lie",),
    "pick": ("ground_pick",),
    "roulade": ("roulade",),
    "kick_left": ("kick_left",),
    "kick_right": ("kick_right",),
    "walk": ("walk",),
    "walk_off": ("walk",),
}
ACTION_DEFS = (
    ("wake", "唤醒", "解除休眠"),
    ("stand", "站立", "HOME 姿态"),
    ("sit", "坐下 / 站起", "坐站切换"),
    ("pick", "低头叼取", "地面拾取"),
    ("lie", "趴下 / 起身", "卧姿切换"),
    ("roulade", "前滚翻", "特技动作"),
    ("kick_left", "左脚踢球", "左侧踢腿"),
    ("kick_right", "右脚踢球", "右侧踢腿"),
    ("sleep", "深睡休息", "安全卸力"),
)
COMMANDS = {
    "stand": ("robot.init", {}),
    "sleep": ("robot.rest", {"on": True, "deep": True}),
    "sit": ("robot.do", {"skill": "sit_toggle"}),
    "lie": ("robot.do", {"skill": "lie_toggle"}),
    "pick": ("robot.do", {"skill": "ground_pick"}),
    "roulade": ("robot.do", {"skill": "roulade"}),
    "kick_left": ("robot.do", {"skill": "kick_left"}),
    "kick_right": ("robot.do", {"skill": "kick_right"}),
    "walk": ("robot.enable", {"on": True}),
    "walk_off": ("robot.enable", {"on": False}),
}
# Keep browser driving within the standard image's gamepad speed range.
DIRECTIONS = {
    "forward": (0.18, 0.0, 0.0),
    "back": (-0.15, 0.0, 0.0),
    "left": (0.0, 0.15, 0.0),
    "right": (0.0, -0.15, 0.0),
    "turn-left": (0.0, 0.0, 0.65),
    "turn-right": (0.0, 0.0, -0.65),
}
LIMITS = {
    "vx": (-0.18, 0.22),
    "vy": (-0.16, 0.16),
    "vyaw": (-0.75, 0.75),
}

# Head animation keyframes: (t_s, neck_pitch, head_pitch, head_yaw, head_roll) in radians.
HEAD_KEYFRAMES = {
    "nod": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.22, 0.0, 0.30, 0.0, 0.0),
        (0.46, 0.0, -0.04, 0.0, 0.0),
        (0.72, 0.0, 0.28, 0.0, 0.0),
        (1.05, 0.0, 0.0, 0.0, 0.0),
    ],
    "shake": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.22, 0.0, 0.0, 0.44, 0.0),
        (0.50, 0.0, 0.0, -0.44, 0.0),
        (0.78, 0.0, 0.0, 0.36, 0.0),
        (1.05, 0.0, 0.0, -0.28, 0.0),
        (1.30, 0.0, 0.0, 0.0, 0.0),
    ],
    "tilt": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.38, 0.0, -0.05, 0.0, 0.28),
        (1.40, 0.0, -0.05, 0.0, 0.28),
        (1.85, 0.0, 0.0, 0.0, 0.0),
    ],
    "bob": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.14, 0.0, 0.18, 0.0, 0.0),
        (0.28, 0.0, -0.06, 0.0, 0.0),
        (0.42, 0.0, 0.18, 0.0, 0.0),
        (0.56, 0.0, -0.06, 0.0, 0.0),
        (0.70, 0.0, 0.16, 0.0, 0.0),
        (0.90, 0.0, 0.0, 0.0, 0.0),
    ],
    "nuzzle": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.50, 0.0, 0.06, 0.14, 0.24),
        (1.10, 0.0, 0.06, -0.10, -0.20),
        (1.70, 0.0, 0.06, 0.10, 0.18),
        (2.25, 0.0, 0.0, 0.0, 0.0),
    ],
    "look_up": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.18, 0.05, -0.36, 0.0, 0.0),
        (0.85, 0.05, -0.36, 0.0, 0.0),
        (1.35, 0.0, 0.0, 0.0, 0.0),
    ],
    "lean_in": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.45, -0.22, -0.16, 0.0, 0.0),
        (1.55, -0.22, -0.16, 0.0, 0.0),
        (2.05, 0.0, 0.0, 0.0, 0.0),
    ],
    "droop": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.70, 0.0, 0.34, 0.0, 0.0),
        (1.85, 0.0, 0.34, 0.0, 0.0),
        (2.55, 0.0, 0.0, 0.0, 0.0),
    ],
    "shrink": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.30, 0.15, 0.12, 0.0, 0.0),
        (1.30, 0.15, 0.12, 0.0, 0.0),
        (1.85, 0.0, 0.0, 0.0, 0.0),
    ],
    "wake_up": [
        (0.0, 0.0, 0.0, 0.0, 0.0),
        (0.65, 0.0, -0.28, 0.0, 0.0),
        (1.25, 0.0, -0.12, 0.58, 0.0),
        (2.05, 0.0, -0.12, -0.58, 0.0),
        (2.70, 0.0, 0.0, 0.0, 0.0),
    ],
}

EXPRESSIONS = (
    {"id": "nod", "label": "开心点头", "kind": "gesture", "gesture": "nod", "sound": "greet"},
    {"id": "tilt", "label": "歪头好奇", "kind": "gesture", "gesture": "tilt", "sound": "inquire"},
    {"id": "bob", "label": "欢呼雀跃", "kind": "gesture", "gesture": "bob", "sound": "chirp"},
    {"id": "nuzzle", "label": "撒娇蹭蹭", "kind": "gesture", "gesture": "nuzzle", "sound": "coo"},
    {"id": "look_up", "label": "惊讶抬头", "kind": "gesture", "gesture": "look_up", "sound": "alarm"},
    {"id": "lean_in", "label": "凑近看看", "kind": "gesture", "gesture": "lean_in", "sound": "chirp"},
    {"id": "shake", "label": "摇摇头", "kind": "gesture", "gesture": "shake", "sound": "inquire"},
    {"id": "droop", "label": "委屈低头", "kind": "gesture", "gesture": "droop", "sound": "coo"},
    {"id": "shrink", "label": "害羞缩脖", "kind": "gesture", "gesture": "shrink", "sound": "coo"},
    {"id": "wake_up", "label": "东张西望", "kind": "gesture", "gesture": "wake_up", "sound": "greet"},
    {"id": "mouth_chomp", "label": "张嘴吧唧", "kind": "mouth", "sound": "chirp"},
    {"id": "greet", "label": "嘎嘎问好", "kind": "sound", "sound": "greet"},
    {"id": "chirp", "label": "啾啾欢叫", "kind": "sound", "sound": "chirp"},
    {"id": "coo", "label": "软萌呼噜", "kind": "sound", "sound": "coo"},
    {"id": "inquire", "label": "疑惑嗯？", "kind": "sound", "sound": "inquire"},
    {"id": "alarm", "label": "警觉大叫", "kind": "sound", "sound": "alarm"},
)
EXPRESSION_MAP = {item["id"]: item for item in EXPRESSIONS}


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 0.5 - 0.5 * math.cos(math.pi * x)


def _clamp(value, bounds):
    lo, hi = bounds
    return max(lo, min(hi, float(value)))


def _finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _round_or_none(value, digits=1):
    return round(float(value), digits) if _finite(value) else None


def _derive_phase(online, state, ready, mode="walk"):
    if not online:
        return "离线"
    if not isinstance(state, dict):
        return "已连接" if ready else "等待状态"
    safety = state.get("safety") or {}
    if safety.get("fallen"):
        return "已跌倒"
    rest = state.get("rest")
    if isinstance(rest, dict) and rest.get("phase"):
        phases = {
            "pending": "准备休息",
            "sitting": "正在坐下",
            "resting": "深睡休息" if rest.get("deep") else "坐姿休息",
            "bracing": "准备起身",
        }
        return phases.get(rest["phase"], "休息中")
    if safety.get("limp"):
        return "已卸力"
    policy = state.get("policy") or ""
    if policy == "walk":
        return "轮滑控制中" if mode == "roller" else "行走控制中"
    if policy == "stand":
        return "站立控制中"
    if policy == "held":
        return "姿态保持中"
    return policy or ("就绪" if ready else "待机")


class CommandError(RuntimeError):
    pass


class RobotControl:
    def __init__(self, call, config):
        self.call = call
        self.config = Path(config)
        self.lock = threading.Lock()
        self.driver = None
        self.sequence = -1
        self.last_status = None
        self.status_at = 0.0
        self._expr_lock = threading.Lock()
        self._expr_seq = 0

    def _read_config(self):
        try:
            return tomllib.loads(self.config.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _detect_roller(self, received, configured, current_mode, ready):
        """Determine honestly whether roller mode has a usable model and can be hot-switched."""
        walk_loaded = received.get("walk")
        if current_mode == "roller" and isinstance(walk_loaded, str) and walk_loaded:
            return {
                "available": bool(ready),
                "state": "loaded",
                "file": Path(walk_loaded).name,
                "reason": None,
            }

        candidates = [
            self.config.parent / "policies" / "roller.onnx",
            Path("/opt/duckbuddy/current/policies/roller.onnx"),
        ]
        walk_cfg = configured.get("walk")
        if isinstance(walk_cfg, str) and walk_cfg not in ("", "none"):
            p = Path(walk_cfg).expanduser()
            if not p.is_absolute():
                p = self.config.parent / p
            candidates.insert(0, p.parent / "roller.onnx")

        found = next((p for p in candidates if p.is_file()), None)
        pinned_non_roller = (
            isinstance(walk_cfg, str)
            and walk_cfg not in ("", "none")
            and "roller" not in Path(walk_cfg).name.lower()
        )
        if found is None:
            return {
                "available": False,
                "state": "missing",
                "file": "roller.onnx",
                "reason": "未安装轮滑模型 (roller.onnx)，装上轮滑鞋并部署模型后自动解锁",
            }
        if pinned_non_roller:
            return {
                "available": False,
                "state": "needs_config",
                "file": found.name,
                "reason": "检测到 roller.onnx，但当前 duck.toml 固定了步行策略路径，取消固定后即可热切换",
            }
        return {
            "available": bool(ready),
            "state": "ready",
            "file": found.name,
            "reason": None if ready else "控制服务未就绪",
        }

    def _build_servos(self, cfg, state, online):
        bus = cfg.get("bus") or {}
        raw_ids = bus.get("joint_ids")
        joint_ids = raw_ids if isinstance(raw_ids, list) and len(raw_ids) == len(JOINTS) else list(range(1, len(JOINTS) + 1))
        joints = (state or {}).get("joints") or []
        targets = (state or {}).get("targets") or []
        temps = (state or {}).get("temps_c") or []
        currents = (state or {}).get("currents_ma") or []
        servos = []
        online_count = 0
        for idx, (key, label, group) in enumerate(JOINTS):
            pos = math.degrees(joints[idx]) if idx < len(joints) and _finite(joints[idx]) else None
            tgt = math.degrees(targets[idx]) if idx < len(targets) and _finite(targets[idx]) else None
            err = (pos - tgt) if pos is not None and tgt is not None else None
            temp = float(temps[idx]) if idx < len(temps) and _finite(temps[idx]) else None
            curr = float(currents[idx]) if idx < len(currents) and _finite(currents[idx]) else None
            servo_online = bool(online and (pos is not None or temp is not None))
            if servo_online:
                online_count += 1
            servos.append({
                "index": idx,
                "id": int(joint_ids[idx]),
                "key": key,
                "label": label,
                "group": group,
                "angle_deg": _round_or_none(pos, 1),
                "target_deg": _round_or_none(tgt, 1),
                "error_deg": _round_or_none(err, 1),
                "temp_c": _round_or_none(temp, 1),
                "current_ma": _round_or_none(curr, 0),
                "online": servo_online,
            })
        return servos, online_count

    def _build_action_catalog(self, active, model_states, online, ready, current_mode):
        catalog = []
        for action_id, default_label, default_sub in ACTION_DEFS:
            keys = REQUIRES[action_id]
            label, sub = default_label, default_sub
            if action_id == "pick" and current_mode == "roller":
                label, sub = "轮滑下蹲", "压低重心"
            has_active = bool(active.intersection(keys))
            available = bool(ready and has_active)
            if has_active:
                m_state = "loaded"
                reason = None if ready else "控制服务未就绪或电池告警"
            elif action_id == "stand" and current_mode == "roller":
                m_state = "mode_unavailable"
                reason = "轮滑模式不使用独立站立策略"
            elif any(model_states.get(k) == "missing" for k in keys):
                m_state = "missing"
                reason = "策略文件缺失，请检查 ~/robot/policies/"
            elif any(model_states.get(k) == "configured" for k in keys):
                m_state = "configured"
                reason = "模型已配置，等待 robotd 加载"
            else:
                m_state = "unconfigured"
                reason = "当前机型未安装或未启用该动作模型"
            catalog.append({
                "id": action_id,
                "label": label,
                "sub": sub,
                "available": available,
                "model_state": m_state,
                "reason": reason if not available else None,
                "policies": list(keys),
            })
        return catalog

    def status(self):
        received = self.call("robot.subscribe", {"hz": 2}) or {}
        health = self.call("robot.health") or {}
        online = bool(received.get("accepted"))
        state = self.call("robot.state") if online else None
        mode_res = self.call("robot.mode") if online else None
        cfg = self._read_config()
        configured = cfg.get("policy") or {}
        bus_cfg = cfg.get("bus") or {}
        bat_cfg = cfg.get("battery") or {}

        raw_mode = (mode_res or {}).get("mode") if isinstance(mode_res, dict) else None
        current_mode = raw_mode if raw_mode in ("walk", "roller") else (
            configured.get("mode") if configured.get("mode") in ("walk", "roller") else "walk"
        )

        loaded = online and not received.get("unavailable")
        models = []
        active = set()
        model_states = {}
        for key, name in POLICIES.items():
            label = "轮滑下蹲" if (key == "ground_pick" and current_mode == "roller") else (
                "轮滑步态" if (key == "walk" and current_mode == "roller") else name
            )
            file = received.get(key) or configured.get(key)
            if not isinstance(file, str) or file in ("", "none"):
                continue
            if loaded and received.get(key):
                state_name = "loaded"
                active.add(key)
            else:
                path = Path(file).expanduser()
                if not path.is_absolute():
                    path = self.config.parent / path
                state_name = "configured" if path.is_file() else "missing"
            model_states[key] = state_name
            models.append(dict(id=key, label=label, file=Path(file).name, state=state_name))

        battery = health.get("battery") or {}
        reason = battery.get("problem") or health.get("reason") or received.get("unavailable")
        ready = bool(active and health.get("healthy") and not battery.get("problem"))

        roller = self._detect_roller(received, configured, current_mode, ready)
        if roller["state"] in ("ready", "needs_config") and not any(m["id"] == "roller" for m in models):
            models.append(dict(id="roller", label="轮滑模式", file=roller["file"], state="configured"))

        servos, online_count = self._build_servos(cfg, state, online)

        motors_raw = health.get("motors") or {}
        hottest_key = motors_raw.get("hottest")
        motors = {
            "hottest": hottest_key,
            "hottest_label": JOINT_LABELS.get(hottest_key, hottest_key) if hottest_key else None,
            "max_c": _round_or_none(motors_raw.get("max_c"), 1),
            "mean_c": _round_or_none(motors_raw.get("mean_c"), 1),
            "online_count": online_count,
            "total_count": len(JOINTS),
            "current_limit_ma": bus_cfg.get("current_limit_ma"),
        }
        loop_h = health.get("control_loop") or {}
        loop_s = (state or {}).get("loop") or {}
        loop_info = {
            "hz": _round_or_none(loop_h.get("achieved_hz") if loop_h.get("achieved_hz") is not None else loop_s.get("hz"), 1),
            "target_hz": _round_or_none(loop_h.get("target_hz"), 0),
            "missed": loop_h.get("missed") if "missed" in loop_h else loop_s.get("missed"),
            "busy_ms": _round_or_none(loop_s.get("busy_ms"), 2),
            "read_ms": _round_or_none(loop_s.get("read_ms"), 2),
            "step_ms": _round_or_none(loop_s.get("step_ms"), 2),
            "write_ms": _round_or_none(loop_s.get("write_ms"), 2),
        }
        imu_raw = health.get("imu") or {}
        imu_info = {
            "ready": bool(imu_raw.get("ready")) if imu_raw else None,
            "stale_blocks": imu_raw.get("stale_blocks"),
            "frozen": (imu_raw.get("consecutive_stale_blocks", 0) >= 25) if imu_raw else False,
        }
        safety = (state or {}).get("safety") or {}
        robot_info = {
            "mode": current_mode,
            "policy": (state or {}).get("policy"),
            "phase": _derive_phase(online, state, ready, current_mode),
            "healthy": bool(health.get("healthy")),
            "degraded": bool(health.get("degraded")),
            "fallen": bool(safety.get("fallen")) if safety else False,
            "limp": bool(safety.get("limp")) if safety else None,
            "gain": safety.get("gain"),
            "rest": (state or {}).get("rest"),
            "loop": loop_info,
            "imu": imu_info,
            "bus": health.get("bus") or {},
            "motors": motors,
            "cpu_temp_c": _round_or_none(health.get("cpu_temp_c"), 1),
            "battery_cells": bat_cfg.get("cells"),
            "odom": (state or {}).get("odom"),
        }

        action_catalog = self._build_action_catalog(active, model_states, online, ready, current_mode)
        actions_map = {name: ready and bool(active.intersection(keys)) for name, keys in REQUIRES.items()}
        actions_map["relax"] = online
        actions_map["express"] = online
        actions_map["set_mode"] = bool(ready and (roller["available"] or current_mode == "roller"))

        modes = {
            "current": current_mode,
            "walk": {"available": bool(ready and ("walk" in active or current_mode == "roller")), "label": "步行模式"},
            "roller": {
                "available": bool(roller["available"]),
                "state": roller["state"],
                "label": "轮滑模式",
                "file": roller["file"],
                "reason": roller["reason"],
            },
        }

        return dict(
            online=online,
            ready=ready,
            reason=reason,
            mode=current_mode,
            modes=modes,
            models=models,
            actions=actions_map,
            action_catalog=action_catalog,
            expressions=[{"id": e["id"], "label": e["label"], "kind": e["kind"]} for e in EXPRESSIONS],
            battery=battery,
            temperature=motors["max_c"],
            controls=bool(self.driver and ready),
            robot=robot_info,
            servos=servos,
        )

    def snapshot(self, fresh=False):
        with self.lock:
            return self._status_locked(fresh)

    def _status_locked(self, fresh=False):
        if fresh or self.last_status is None or time.monotonic() - self.status_at > 0.8:
            self.last_status = self.status()
            self.status_at = time.monotonic()
        return self.last_status

    def _cancel_expression(self):
        with self._expr_lock:
            self._expr_seq += 1
            return self._expr_seq

    def _play_head_keyframes(self, seq, keyframes):
        t0 = time.monotonic()
        total = keyframes[-1][0]
        period = 0.04
        while True:
            with self._expr_lock:
                if seq != self._expr_seq:
                    return
            elapsed = time.monotonic() - t0
            if elapsed >= total:
                break
            pose = (0.0, 0.0, 0.0, 0.0)
            for k0, k1 in zip(keyframes, keyframes[1:]):
                if elapsed <= k1[0]:
                    span = max(1e-6, k1[0] - k0[0])
                    ratio = _ease((elapsed - k0[0]) / span)
                    pose = tuple(a + ratio * (b - a) for a, b in zip(k0[1:], k1[1:]))
                    break
            self.call("robot.head", {
                "neck_pitch": round(pose[0], 4),
                "head_pitch": round(pose[1], 4),
                "head_yaw": round(pose[2], 4),
                "head_roll": round(pose[3], 4),
            })
            time.sleep(period)
        with self._expr_lock:
            if seq == self._expr_seq:
                self.call("robot.head", {"neck_pitch": 0.0, "head_pitch": 0.0, "head_yaw": 0.0, "head_roll": 0.0})

    def _play_mouth_chomp(self, seq):
        for level, delay in ((0.85, 0.16), (0.1, 0.14), (0.9, 0.18), (0.0, 0.0)):
            with self._expr_lock:
                if seq != self._expr_seq:
                    return
            self.call("robot.mouth", {"open": level})
            if delay:
                time.sleep(delay)

    def _express(self, expression_id):
        spec = EXPRESSION_MAP.get(expression_id)
        if spec is None:
            raise CommandError("未知的表情或声音")
        snap = self._status_locked()
        if not snap["online"]:
            raise CommandError("控制服务未运行")
        seq = self._cancel_expression()
        sound = spec.get("sound")
        sound_ok = False
        if sound:
            reply = self.call("robot.sound", {"tag": sound})
            sound_ok = bool(reply and reply.get("accepted"))
        kind = spec["kind"]
        if kind == "gesture":
            robot = snap.get("robot") or {}
            if not robot.get("fallen") and not robot.get("limp"):
                keyframes = HEAD_KEYFRAMES.get(spec["gesture"])
                if keyframes:
                    threading.Thread(
                        target=self._play_head_keyframes, args=(seq, keyframes), daemon=True
                    ).start()
                    return dict(ok=True, expression=expression_id, label=spec["label"], sound=sound_ok)
            if not sound_ok:
                raise CommandError("当前机身已卸力或未站稳，仅在站立/保持态下可播放头部表情")
            return dict(ok=True, expression=expression_id, label=spec["label"], sound=sound_ok)
        if kind == "mouth":
            threading.Thread(target=self._play_mouth_chomp, args=(seq,), daemon=True).start()
            return dict(ok=True, expression=expression_id, label=spec["label"], sound=sound_ok)
        if not sound_ok:
            raise CommandError("语音库未就绪或控制服务拒绝了播放")
        return dict(ok=True, expression=expression_id, label=spec["label"], sound=True)

    def _send(self, method, params):
        reply = self.call(method, params)
        if reply is None:
            raise CommandError("控制服务未响应")
        if not reply.get("accepted"):
            raise CommandError(reply.get("reason") or "控制服务拒绝了这项操作")
        return dict(ok=True)

    def act(self, action, data):
        with self.lock:
            if action in ("move", "stop"):
                return self._motion(action, data)
            if action == "express":
                return self._express(data.get("expression"))
            if action == "set_mode":
                mode = data.get("mode")
                if mode not in ("walk", "roller"):
                    raise CommandError("模式只支持 walk（步行）或 roller（轮滑）")
                snap = self._status_locked(fresh=True)
                if not snap["ready"]:
                    raise CommandError("控制服务尚未就绪，暂不能切换模式")
                if mode == "roller" and not snap["modes"]["roller"]["available"]:
                    raise CommandError(snap["modes"]["roller"]["reason"] or "当前设备未安装轮滑模型")
                self._cancel_expression()
                self.driver = None
                self._send("robot.stop", {})
                result = self._send("robot.setMode", {"mode": mode})
                self.last_status = None
                return {**result, "mode": mode}
            if action == "head":
                if not self._status_locked()["online"]:
                    raise CommandError("控制服务未运行")
                self._cancel_expression()
                params = {
                    "neck_pitch": _clamp(data.get("neck_pitch", 0.0), (-0.45, 0.35)),
                    "head_pitch": _clamp(data.get("head_pitch", 0.0), (-0.75, 0.65)),
                    "head_yaw": _clamp(data.get("head_yaw", 0.0), (-1.25, 1.25)),
                    "head_roll": _clamp(data.get("head_roll", 0.0), (-0.40, 0.40)),
                }
                return self._send("robot.head", params)
            if action == "mouth":
                if not self._status_locked()["online"]:
                    raise CommandError("控制服务未运行")
                self._cancel_expression()
                return self._send("robot.mouth", {"open": _clamp(data.get("open", 0.0), (0.0, 1.0))})
            if action not in REQUIRES and action != "relax":
                raise CommandError("没有这个动作")
            self._cancel_expression()
            if action == "relax":
                self.driver = None
                self.last_status = None
                return self._send("robot.relax", {})
            if not self._status_locked(fresh=True)["actions"].get(action):
                raise CommandError("当前没有加载可用的动作模型，请检查动作列表和控制服务")
            client = data.get("client", "")
            if action == "walk" and (not isinstance(client, str) or not re.fullmatch("[a-f0-9]{32}", client)):
                raise CommandError("无效驾驶会话")
            self.driver = None
            self._send("robot.stop", {})
            if action == "wake":
                state = self.call("robot.state")
                if state is None:
                    raise CommandError("还没有收到机身状态，请稍后再唤醒")
                result = self._send("robot.rest", {"on": False}) if state.get("rest") else self._send("robot.init", {})
            else:
                result = self._send(*COMMANDS[action])
            if action == "walk":
                self.driver, self.sequence = client, -1
            self.last_status = None
            return result

    def _motion(self, action, data):
        client, sequence = data.get("client"), data.get("sequence")
        if client == self.driver and self.driver is not None:
            if type(sequence) is not int or sequence <= self.sequence:
                return dict(ok=True, stale=True)
            self.sequence = sequence
        if action == "stop":
            self._cancel_expression()
            return self._send("robot.stop", {})
        if not self.driver or client != self.driver:
            raise CommandError("请先开启行走遥控")
        if "direction" in data and data["direction"] is not None:
            direction = DIRECTIONS.get(data.get("direction"))
            if direction is None:
                raise CommandError("方向无效")
            vx, vy, vyaw = direction
        elif any(k in data for k in ("vx", "vy", "vyaw")):
            raw_vx, raw_vy, raw_vyaw = data.get("vx", 0.0), data.get("vy", 0.0), data.get("vyaw", 0.0)
            if not (_finite(raw_vx) and _finite(raw_vy) and _finite(raw_vyaw)):
                raise CommandError("摇杆速度参数无效")
            vx = round(_clamp(raw_vx, LIMITS["vx"]), 4)
            vy = round(_clamp(raw_vy, LIMITS["vy"]), 4)
            vyaw = round(_clamp(raw_vyaw, LIMITS["vyaw"]), 4)
        else:
            raise CommandError("缺少移动方向或摇杆速度")
        if not self._status_locked()["actions"]["walk"]:
            self.driver = None
            self.call("robot.stop", {})
            raise CommandError("行走模型当前不可用")
        return self._send("robot.move", {"vx": vx, "vy": vy, "vyaw": vyaw})
