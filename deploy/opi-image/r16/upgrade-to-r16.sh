#!/usr/bin/env bash
# DuckBuddy r13/r14/r15 -> r16 无损就地升级脚本
# 保留用户已标定的关节映射/方向/零位/IMU 偏置、Wi-Fi、API 配置与人设，
# 自动升级 ARM64 robotd、10 份最新双机型 ONNX 模型、对应机型舵机参数与新版 4 栏网页后台。
# 用法：bash upgrade-to-r16.sh [--model hd1910|hl2915] [--yes] [--no-restart] [--skip-duck-model-bin]
set -euo pipefail

usage() {
    cat >&2 <<'EOF'
用法：bash upgrade-to-r16.sh [--model hd1910|hl2915] [--yes] [--no-restart] [--skip-duck-model-bin]

说明：
  --model hd1910|hl2915   显式指定机型（默认从 ~/robot/duck.toml 自动识别）
  --yes                   跳过交互确认（请确保鸭子已托稳或处于卸力状态）
  --no-restart            只写入升级文件，不重启 systemd 服务
  --skip-duck-model-bin   不尝试 sudo 更新 /usr/local/bin/duck-model（仍会写入 ~/robot/duck-model）
EOF
    exit 2
}

target_model=""
assume_yes=0
no_restart=0
skip_sys_bin=0

while [[ $# -gt 0 ]]; do
    case "$1" in
        --model)
            [[ $# -ge 2 ]] || usage
            target_model="$2"
            shift 2
            ;;
        --yes|-y)
            assume_yes=1
            shift
            ;;
        --no-restart)
            no_restart=1
            shift
            ;;
        --skip-duck-model-bin)
            skip_sys_bin=1
            shift
            ;;
        -h|--help)
            usage
            ;;
        *)
            usage
            ;;
    esac
done

if [[ -n $target_model && $target_model != hd1910 && $target_model != hl2915 ]]; then
    echo "错误：--model 仅支持 hd1910 或 hl2915（收到：$target_model）" >&2
    exit 2
fi

bundle=$(cd -- "$(dirname -- "$0")" && pwd)
robot="$HOME/robot"
conf="$robot/duck.toml"
web="$HOME/duckweb"
vision="$HOME/visiond"
brain="$HOME/duckbrain"
units="$HOME/.config/systemd/user"

if [[ "$(id -u)" -eq 0 && ! -f "$conf" ]]; then
    echo "错误：请使用普通系统用户（如 orangepi）直接运行 bash upgrade-to-r16.sh，不要用 sudo 运行整个脚本。" >&2
    exit 1
fi

arch=$(uname -m)
if [[ "$arch" != "aarch64" && "${DUCK_UPGRADE_ALLOW_CROSS:-0}" != "1" ]]; then
    echo "错误：检测到当前主机架构为 $arch，本升级包仅适用于 DuckBuddy ARM64（aarch64）主板。" >&2
    echo "请将升级包上传到小鸭主板后再运行。" >&2
    exit 1
fi

if [[ ! -f "$conf" ]]; then
    echo "错误：未找到 $conf，当前目录不像标准 DuckBuddy r13/r14/r15 系统。" >&2
    exit 1
fi

echo "1/6 校验升级包文件完整性和 Python 语法"
(cd "$bundle" && sha256sum -c SHA256SUMS --quiet)
python3 -B - "$bundle" <<'PY'
import sys
from pathlib import Path

bundle = Path(sys.argv[1])
for rel in (
    "console/duckconsole.py",
    "console/robot_control.py",
    "console/persona_settings.py",
    "console/vision_console.py",
    "brain/openrouter_brain.py",
):
    path = bundle / rel
    compile(path.read_bytes(), str(path), "exec")
PY

echo "2/6 检查 ONNX Runtime 版本并识别当前机型"
ort_path=$(python3 -B - "$HOME" <<'PY'
import re
import sys
from pathlib import Path

home = Path(sys.argv[1])
candidates = []
unit = home / ".config/systemd/user/robotd-dev.service"
if unit.is_file():
    for line in unit.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("Environment=ORT_DYLIB_PATH="):
            raw = line.split("=", 2)[2].strip().replace("%h", str(home))
            candidates.append(Path(raw))
for p in sorted((home / "robot").glob("onnxruntime-*/lib/libonnxruntime.so")):
    candidates.append(p)
candidates.extend([
    home / "robot/lib/libonnxruntime.so",
    home / "robot/libonnxruntime.so",
])

found = next((p for p in candidates if p.exists()), None)
if found is None:
    print("MISSING")
    sys.exit(0)

resolved = found.resolve()
m = re.search(r"1\.(\d+)(?:\.(\d+))?", resolved.name) or re.search(r"onnxruntime-[^/]*-1\.(\d+)", str(resolved))
if m:
    minor = int(m.group(1))
    if minor < 23:
        print(f"TOO_OLD:{resolved}:1.{minor}")
        sys.exit(0)
print(str(found))
PY
)

if [[ "$ort_path" == "MISSING" ]]; then
    echo "错误：未在主板找到 libonnxruntime.so，建议直接烧录完整 r16 镜像。" >&2
    exit 1
elif [[ "$ort_path" == TOO_OLD:* ]]; then
    echo "错误：主板 ONNX Runtime 版本过旧（${ort_path#TOO_OLD:}，r16 需要 >= 1.23），请直接烧录完整 r16 镜像。" >&2
    exit 1
fi

detected_info=$(python3 -B - "$conf" "$target_model" <<'PY'
import json
import sys
import tomllib
from pathlib import Path

conf = Path(sys.argv[1])
explicit = sys.argv[2]
text = conf.read_text(encoding="utf-8")
cfg = tomllib.loads(text)
bus = cfg.get("bus") or {}
bat = cfg.get("battery") or {}
cells = bat.get("cells")
ma = bus.get("current_ma_per_count")

if explicit:
    model = explicit
elif cells == [2] or ma == 0.65:
    model = "hd1910"
elif cells == [3] or ma == 6.5:
    model = "hl2915"
else:
    print(json.dumps({"error": f"无法从 duck.toml 自动判定机型（cells={cells!r}, current_ma_per_count={ma!r}），请使用 --model hd1910 或 --model hl2915 指定。"}))
    sys.exit(0)

offsets = bus.get("joint_offsets") or []
has_cal_marker = "# joint_align: zero calibration saved" in text.splitlines()
calibrated = has_cal_marker or (len(offsets) == 15 and any(v != 0 for v in offsets))
had_policy = "policy" in cfg
print(json.dumps({
    "model": model,
    "calibrated": calibrated,
    "had_policy": had_policy,
    "joint_ids": bus.get("joint_ids"),
    "joint_signs": bus.get("joint_signs"),
    "joint_offsets": offsets,
    "imu_axes": bus.get("imu_axes"),
    "imu_pitch_trim_deg": bus.get("imu_pitch_trim_deg"),
    "imu_roll_trim_deg": bus.get("imu_roll_trim_deg"),
}))
PY
)

detect_err=$(python3 -B -c 'import json,sys; print(json.loads(sys.argv[1]).get("error",""))' "$detected_info")
if [[ -n $detect_err ]]; then
    echo "错误：$detect_err" >&2
    exit 1
fi

model=$(python3 -B -c 'import json,sys; print(json.loads(sys.argv[1])["model"])' "$detected_info")
calibrated=$(python3 -B -c 'import json,sys; print("1" if json.loads(sys.argv[1])["calibrated"] else "0")' "$detected_info")
had_policy=$(python3 -B -c 'import json,sys; print("1" if json.loads(sys.argv[1])["had_policy"] else "0")' "$detected_info")

if [[ "$model" == "hd1910" ]]; then
    model_label="HD-1910（2S，8.4V / 1300mA / P8/P5/D0）"
else
    model_label="HL-2915（3S，14.0V / 2000mA / P10/P6/D0）"
fi

echo "  检测到机型：$model_label"
echo "  标定状态：$( [[ "$calibrated" == "1" ]] && echo "已标定（将完整保留关节映射/方向/零位/IMU 偏置）" || echo "未标定（保持出厂未标定状态，不自动开启运动服务）" )"
echo "  ONNX Runtime：$ort_path"

if [[ -L "$robot/active.toml" ]]; then
    active_target=$(readlink "$robot/active.toml")
    if [[ "$active_target" != "duck.toml" && "$active_target" != "$conf" ]]; then
        echo "  提示：~/robot/active.toml 当前指向 $active_target（非 duck.toml），本次仅更新 duck.toml，请升级后自行确认活动配置。"
    fi
fi

has_systemd=0
was_active_robotd=0
was_active_duckweb=0
was_active_duckbrain=0
was_active_visiond=0
if [[ "$no_restart" -eq 0 ]] && command -v systemctl >/dev/null 2>&1; then
    if systemctl --user show-environment >/dev/null 2>&1; then
        has_systemd=1
        systemctl --user -q is-active robotd-dev.service 2>/dev/null && was_active_robotd=1 || true
        systemctl --user -q is-active duckweb-dev.service 2>/dev/null && was_active_duckweb=1 || true
        systemctl --user -q is-active duckbrain-openrouter.service 2>/dev/null && was_active_duckbrain=1 || true
        systemctl --user -q is-active visiond-dev.service 2>/dev/null && was_active_visiond=1 || true
    fi
fi

if [[ "$assume_yes" -eq 0 ]]; then
    if [[ ! -t 0 ]]; then
        if [[ "$was_active_robotd" -eq 1 ]]; then
            echo "错误：robotd-dev 正在运行且当前非交互终端。请先托稳鸭子并加 --yes 确认升级。" >&2
            exit 1
        fi
    else
        if [[ "$was_active_robotd" -eq 1 ]]; then
            printf '升级期间将暂停 robotd-dev（会卸力）。鸭子已经托稳或躺下了吗？确认升级到 r16 (%s)？[y/N] ' "$model"
        else
            printf '确认将当前机器升级到 r16 (%s)？[y/N] ' "$model"
        fi
        read -r ans
        if [[ "$ans" != "y" && "$ans" != "Y" ]]; then
            echo "已取消升级。"
            exit 0
        fi
    fi
fi

echo "3/6 备份原配置、程序与网页后台（失败自动回滚）"
state_dir="$HOME/.local/state/duck-r16-upgrade"
mkdir -p "$state_dir"
backup=$(mktemp -d "$state_dir/backup-$(date +%Y%m%d-%H%M%S)-XXXXXX")
mkdir -p "$backup/robot" "$backup/duckweb" "$backup/duckbrain" "$backup/visiond"

for f in duck.toml walk-hd1910.toml walk-hl2915.toml duck-model; do
    if [[ -f "$robot/$f" ]]; then
        cp -p "$robot/$f" "$backup/robot/$f"
    fi
done
for link in walk.toml robotd active.toml; do
    if [[ -L "$robot/$link" ]]; then
        readlink "$robot/$link" > "$backup/robot/$link.symlink"
    elif [[ -f "$robot/$link" ]]; then
        cp -p "$robot/$link" "$backup/robot/$link.file"
    fi
done
if [[ -d "$robot/robotd-runtime" ]]; then
    cp -a "$robot/robotd-runtime" "$backup/robot/robotd-runtime"
fi
for f in duckconsole.py robot_control.py persona_settings.py console.html console.css console.js persona.html persona.js; do
    if [[ -f "$web/$f" ]]; then
        cp -p "$web/$f" "$backup/duckweb/$f"
    fi
done
if [[ -f "$units/duckweb-dev.service" ]]; then
    cp -p "$units/duckweb-dev.service" "$backup/duckweb/duckweb-dev.service"
fi
if [[ -f "$vision/vision_console.py" ]]; then
    cp -p "$vision/vision_console.py" "$backup/visiond/vision_console.py"
fi
if [[ -f "$units/visiond-dev.service" ]]; then
    cp -p "$units/visiond-dev.service" "$backup/visiond/visiond-dev.service"
fi
if [[ -f "$brain/openrouter_brain.py" ]]; then
    cp -p "$brain/openrouter_brain.py" "$backup/duckbrain/openrouter_brain.py"
fi

upgrade_committed=0
rollback() {
    if [[ "$upgrade_committed" -eq 1 ]]; then
        return 0
    fi
    echo "升级中途失败，正在自动回滚到 $backup ..." >&2
    for f in duck.toml walk-hd1910.toml walk-hl2915.toml duck-model; do
        if [[ -f "$backup/robot/$f" ]]; then
            cp -p "$backup/robot/$f" "$robot/$f" || true
        fi
    done
    if [[ -d "$backup/robot/robotd-runtime" ]]; then
        rm -rf "$robot/robotd-runtime" || true
        cp -a "$backup/robot/robotd-runtime" "$robot/robotd-runtime" || true
    fi
    for link in walk.toml robotd active.toml; do
        if [[ -f "$backup/robot/$link.symlink" ]]; then
            ln -sfn "$(cat "$backup/robot/$link.symlink")" "$robot/$link" || true
        elif [[ -f "$backup/robot/$link.file" ]]; then
            rm -f "$robot/$link" || true
            cp -p "$backup/robot/$link.file" "$robot/$link" || true
        fi
    done
    for f in duckconsole.py robot_control.py persona_settings.py console.html console.css console.js persona.html persona.js; do
        if [[ -f "$backup/duckweb/$f" ]]; then
            cp -p "$backup/duckweb/$f" "$web/$f" || true
        else
            rm -f "$web/$f" || true
        fi
    done
    if [[ -f "$backup/duckweb/duckweb-dev.service" ]]; then
        cp -p "$backup/duckweb/duckweb-dev.service" "$units/duckweb-dev.service" || true
    fi
    if [[ -f "$backup/visiond/vision_console.py" ]]; then
        cp -p "$backup/visiond/vision_console.py" "$vision/vision_console.py" || true
    else
        rm -f "$vision/vision_console.py" || true
    fi
    if [[ -f "$backup/visiond/visiond-dev.service" ]]; then
        cp -p "$backup/visiond/visiond-dev.service" "$units/visiond-dev.service" || true
    fi
    if [[ -f "$backup/duckbrain/openrouter_brain.py" ]]; then
        cp -p "$backup/duckbrain/openrouter_brain.py" "$brain/openrouter_brain.py" || true
    fi
    if [[ "$has_systemd" -eq 1 ]]; then
        systemctl --user daemon-reload 2>/dev/null || true
        [[ "$was_active_duckweb" -eq 1 ]] && systemctl --user restart duckweb-dev.service 2>/dev/null || true
        [[ "$was_active_visiond" -eq 1 ]] && systemctl --user restart visiond-dev.service 2>/dev/null || true
        [[ "$was_active_duckbrain" -eq 1 ]] && systemctl --user restart duckbrain-openrouter.service 2>/dev/null || true
        [[ "$was_active_robotd" -eq 1 ]] && systemctl --user start robotd-dev.service 2>/dev/null || true
    fi
    sync || true
    echo "已回滚完成。原备份保留在：$backup" >&2
}
trap rollback EXIT

if [[ "$has_systemd" -eq 1 && "$was_active_robotd" -eq 1 ]]; then
    systemctl --user stop robotd-dev.service
fi

echo "4/6 写入新版 robotd、双机型 10 份 ONNX 模型、网页后台与切换工具"
duckweb_unit_updated=0
visiond_unit_updated=0
if [[ -f "$web/duckconsole.py" || -f "$web/duckweb.py" ]]; then
    for f in duckconsole.py robot_control.py persona_settings.py console.html console.css console.js persona.html persona.js; do
        install -m 644 "$bundle/console/$f" "$web/$f"
    done
    if [[ -f "$units/duckweb-dev.service" ]] && grep -q '/duckweb/duckweb\.py' "$units/duckweb-dev.service"; then
        sed -i 's|/duckweb/duckweb\.py|/duckweb/duckconsole.py|g' "$units/duckweb-dev.service"
        duckweb_unit_updated=1
    fi
fi
if [[ -f "$vision/visiond.py" ]]; then
    install -m 644 "$bundle/console/vision_console.py" "$vision/vision_console.py"
    if [[ -f "$units/visiond-dev.service" ]] && grep -q '/visiond/visiond\.py' "$units/visiond-dev.service"; then
        sed -i 's|/visiond/visiond\.py|/visiond/vision_console.py|g' "$units/visiond-dev.service"
        visiond_unit_updated=1
    fi
fi
if [[ -f "$brain/openrouter_brain.py" ]]; then
    install -m 644 "$bundle/brain/openrouter_brain.py" "$brain/openrouter_brain.py"
fi

for m in hd1910 hl2915; do
    mkdir -p "$robot/robotd-runtime/$m"
    install -m 755 "$bundle/bin/robotd" "$robot/robotd-runtime/$m/robotd"
done

mkdir -p "$robot/policies"
for onnx in "$bundle"/policies/*.onnx; do
    install -m 644 "$onnx" "$robot/policies/$(basename -- "$onnx")"
done
rm -f -- "$robot/policies"/hd1910_walk_*_m6_p5_8498.onnx

install -m 644 "$bundle/config/walk-hd1910.toml" "$robot/walk-hd1910.toml"
install -m 644 "$bundle/config/walk-hl2915.toml" "$robot/walk-hl2915.toml"
install -m 755 "$bundle/bin/duck-model" "$robot/duck-model"

sys_duck_model_updated=0
if [[ "$skip_sys_bin" -eq 0 ]]; then
    if [[ -w /usr/local/bin/duck-model || ( ! -e /usr/local/bin/duck-model && -w /usr/local/bin ) ]]; then
        install -m 755 "$bundle/bin/duck-model" /usr/local/bin/duck-model
        sys_duck_model_updated=1
    elif command -v sudo >/dev/null 2>&1; then
        if sudo -n true 2>/dev/null; then
            sudo install -m 755 "$bundle/bin/duck-model" /usr/local/bin/duck-model
            sys_duck_model_updated=1
        elif [[ -t 0 ]]; then
            echo "  需要 sudo 权限同步更新 /usr/local/bin/duck-model（输入密码或 Ctrl+C 跳过）"
            if sudo install -m 755 "$bundle/bin/duck-model" /usr/local/bin/duck-model; then
                sys_duck_model_updated=1
            fi
        fi
    fi
fi

# 兼容 r13/r14/r15 老 duck.toml：补齐可能缺失的 [bus] 可调键并确保 [policy] 前有标准切换标记，绝不修改任何标定字段
python3 -B - "$conf" <<'PY'
import re
import sys
from pathlib import Path

conf = Path(sys.argv[1])
lines = conf.read_text(encoding="utf-8").splitlines()
mark_line = "# ---- appended by `duck-services on`: r16 upgrade ----"

# 1. Ensure editable [bus] keys exist so duck-model sed substitutions always land cleanly
bus_start = next((i for i, l in enumerate(lines) if l.strip() == "[bus]"), None)
if bus_start is None:
    raise RuntimeError("duck.toml 缺少 [bus] 段")
bus_end = next((i for i in range(bus_start + 1, len(lines)) if lines[i].strip().startswith("[")), len(lines))
bus_block = lines[bus_start:bus_end]

defaults = [
    ("position_kp", "position_kp = 8"),
    ("position_kp_head", "position_kp_head = 5"),
    ("position_kd", "position_kd = 0"),
    ("current_limit_ma", "current_limit_ma = 1300.0"),
    ("current_ma_per_count", "current_ma_per_count = 0.65"),
]
missing = []
for key, stmt in defaults:
    pat = re.compile(rf"^{re.escape(key)}[ \t]*=")
    if not any(pat.match(l) for l in bus_block):
        missing.append(stmt)
if missing:
    lines = lines[:bus_end] + missing + lines[bus_end:]

# 2. If [policy] already exists without the standard duck-services marker, insert marker right before [policy]
has_mark = any(l.startswith("# ---- appended by `duck-services on`") for l in lines)
policy_idx = next((i for i, l in enumerate(lines) if l.strip() == "[policy]"), None)
if policy_idx is not None and not has_mark:
    lines = lines[:policy_idx] + [mark_line] + lines[policy_idx:]

conf.write_text("\n".join(lines) + "\n", encoding="utf-8")
PY

before_baks=$(mktemp)
find "$robot" -maxdepth 1 -name 'duck.toml.bak-*' | sort > "$before_baks"
sh "$robot/duck-model" "$model"
after_baks=$(mktemp)
find "$robot" -maxdepth 1 -name 'duck.toml.bak-*' | sort > "$after_baks"
comm -13 "$before_baks" "$after_baks" | while IFS= read -r extra_bak; do
    [[ -n "$extra_bak" ]] && rm -f -- "$extra_bak"
done
rm -f -- "$before_baks" "$after_baks"

if [[ ! -e "$robot/active.toml" ]]; then
    ln -sfn "duck.toml" "$robot/active.toml"
fi

echo "5/6 核对标定零位完整性并执行 robotd --fake 实载预检"
python3 -B - "$conf" "$robot" "$model" "$detected_info" "$ort_path" <<'PY'
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

conf = Path(sys.argv[1])
robot = Path(sys.argv[2])
model = sys.argv[3]
before = json.loads(sys.argv[4])
ort_path = sys.argv[5]
banned = bytes.fromhex("6b6973737179").decode("ascii")

raw = conf.read_text(encoding="utf-8")
assert banned not in raw.lower(), "upgraded duck.toml contains forbidden legacy token"
cfg = tomllib.loads(raw)
bus = cfg["bus"]
bat = cfg["battery"]

# Hard invariant: calibration fields MUST NOT be lost!
assert bus.get("joint_ids") == before["joint_ids"], "joint_ids changed unexpectedly!"
assert bus.get("joint_offsets") == before["joint_offsets"], "joint_offsets changed unexpectedly!"
assert bus.get("imu_axes") == before["imu_axes"], "imu_axes changed unexpectedly!"
assert bus.get("imu_pitch_trim_deg") == before["imu_pitch_trim_deg"], "imu_pitch_trim_deg changed unexpectedly!"
assert bus.get("imu_roll_trim_deg") == before["imu_roll_trim_deg"], "imu_roll_trim_deg changed unexpectedly!"
if before["calibrated"]:
    assert bus.get("joint_signs") == before["joint_signs"], "calibrated joint_signs changed unexpectedly!"

if model == "hd1910":
    assert bat == {"cells": [2], "max_volts": 8.4}, bat
    assert bus["position_kp"] == 8 and bus["position_kp_head"] == 5 and bus["position_kd"] == 0
    assert bus["position_kp_neck_pitch"] == 10 and bus["position_kp_knees"] == 10
    assert bus["joint_kp_overrides"] == {"head_pitch": 8}
    assert bus["hd1910_servo_profile"] is True and bus["hd1910_local_goal"] is True
    assert bus["current_limit_ma"] == 1300.0 and bus["current_ma_per_count"] == 0.65
    expected = {
        "walk": "hd1910_walk_m6_lateral_9497.onnx",
        "stand": "hd1910_standup_clearance_13995.onnx",
        "sitstand": "hd1910_m6_sitstand_8997.onnx",
        "ground_pick": "hd1910_m6_ground-pick_8497.onnx",
        "roulade": "hd1910_m6_roulade_11497.onnx",
    }
else:
    assert bat == {"cells": [3], "max_volts": 14.0}, bat
    assert bus["position_kp"] == 10 and bus["position_kp_head"] == 6 and bus["position_kd"] == 0
    assert bus["current_limit_ma"] == 2000.0 and bus["current_ma_per_count"] == 6.5
    assert "hd1910_servo_profile" not in bus and bus.get("joint_kp_overrides") == {"head_pitch": 12}
    expected = {
        "walk": "hl2915_walk_stride_style_6149.onnx",
        "stand": "hl2915_standup_limited_10250.onnx",
        "sitstand": "hl2915_sitstand_v4bl_3999.onnx",
        "ground_pick": "hl2915_tissue_contact_8200.onnx",
        "roulade": "hl2915_leg_drive_v2_13200.onnx",
    }

if before["had_policy"]:
    pol = cfg.get("policy") or {}
    for slot, fname in expected.items():
        got = pol.get(slot, "")
        assert got.endswith(fname), f"{slot} expected {fname}, got {got}"
        assert (robot / "policies" / fname).is_file(), f"missing policy file in {robot / 'policies'}: {fname}"
        if robot == Path("/home/orangepi/robot"):
            assert Path(got).is_file(), f"missing policy file: {got}"
else:
    assert "policy" not in cfg, "uncalibrated duck.toml must remain without [policy]"

if os.environ.get("DUCK_UPGRADE_SKIP_PREFLIGHT") == "1":
    print("  配置与标定核对通过（已按环境变量跳过本机 robotd --fake 预检）")
    sys.exit(0)

# Preflight with real robotd --fake (disabling audio in temporary copy)
with tempfile.TemporaryDirectory(prefix="duck-r16-preflight-") as td:
    td_path = Path(td)
    test_text = raw
    if not before["had_policy"]:
        test_text += "\n" + (robot / f"walk-{model}.toml").read_text(encoding="utf-8")
    if "[audio]" in test_text:
        test_text = test_text.replace("[audio]\n", "[audio]\nenabled = false\n", 1)
    else:
        test_text += "\n[audio]\nenabled = false\n"
    test_conf = td_path / "test.toml"
    test_conf.write_text(test_text, encoding="utf-8")
    sock_path = str(td_path / "robotd.sock")

    env = {
        **os.environ,
        "LD_LIBRARY_PATH": f"{Path(ort_path).parent}:{robot}:{robot / 'lib'}",
        "ORT_DYLIB_PATH": ort_path,
        "RUST_LOG": "info",
    }
    proc = subprocess.Popen(
        [str(robot / "robotd"), "--fake", "--params", str(test_conf), "--socket", sock_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )
    try:
        deadline = time.monotonic() + 25.0
        reply = None
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise RuntimeError(f"robotd 预检提前退出 ({proc.returncode}):\n{out}")
            if os.path.exists(sock_path):
                try:
                    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                        s.settimeout(2.0)
                        s.connect(sock_path)
                        s.sendall(b'{"jsonrpc":"2.0","id":1,"method":"robot.subscribe","params":{"hz":2}}\n')
                        line = s.makefile("rb").readline(65536)
                        if line:
                            reply = json.loads(line).get("result")
                            break
                except OSError:
                    pass
            time.sleep(0.2)
        assert reply and reply.get("accepted"), f"robotd 预检 subscribe 失败: {reply}"
        assert not reply.get("unavailable"), f"robotd 策略加载失败: {reply}"
        for slot, fname in expected.items():
            got = reply.get(slot) or ""
            assert got.endswith(fname), f"预检 {slot} 不匹配: {got!r} != {fname!r}"
    finally:
        proc.terminate()
        try:
            out, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
        assert "unknown field" not in out.lower() and "ignored" not in out.lower(), f"TOML 存在未知键告警:\n{out}"
print(f"  标定完整性核对 + robotd --fake [{model}] 5/5 策略预检通过")
PY

echo "6/6 提交升级并恢复运行服务"
upgrade_committed=1
trap - EXIT

if [[ "$has_systemd" -eq 1 && "$no_restart" -eq 0 ]]; then
    [[ "$duckweb_unit_updated" -eq 1 || "$visiond_unit_updated" -eq 1 ]] && systemctl --user daemon-reload || true
    [[ "$was_active_duckweb" -eq 1 ]] && systemctl --user restart duckweb-dev.service || true
    [[ "$was_active_visiond" -eq 1 ]] && systemctl --user restart visiond-dev.service || true
    [[ "$was_active_duckbrain" -eq 1 ]] && systemctl --user restart duckbrain-openrouter.service || true
    [[ "$was_active_robotd" -eq 1 ]] && systemctl --user start robotd-dev.service || true
fi

if [[ "$skip_sys_bin" -eq 0 ]]; then
    if [[ -w /etc/duckbuddy-image-release ]]; then
        printf 'DUCKBUDDY_IMAGE_REVISION=r16\nDUCKBUDDY_IMAGE_VARIANT=console-upgraded\n' > /etc/duckbuddy-image-release
    elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
        printf 'DUCKBUDDY_IMAGE_REVISION=r16\nDUCKBUDDY_IMAGE_VARIANT=console-upgraded\n' | sudo tee /etc/duckbuddy-image-release >/dev/null
    fi
fi

sync
echo ""
echo "升级完成！当前已升级到 r16（$model_label）。"
echo "  原文件备份目录：$backup"
if [[ "$sys_duck_model_updated" -eq 0 ]]; then
    echo "  注意：未更新 /usr/local/bin/duck-model；如需以后用全局 duck-model 命令切换机型，请运行："
    echo "        sudo install -m 755 $robot/duck-model /usr/local/bin/duck-model"
fi
if [[ "$was_active_robotd" -eq 1 && "$no_restart" -eq 0 ]]; then
    echo "  服务已恢复：请刷新网页后台（http://<小鸭IP>:8088/），并用手柄或网页测试站立、头部摇杆与各项动作。"
elif [[ "$had_policy" == "0" ]]; then
    echo "  当前为未标定状态：请在装机工作台完成关节映射与零位标定后，再执行 duck-services on。"
fi
