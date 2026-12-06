#!/usr/bin/env bash
# Usage: sudo bash build-r16-from-r15.sh r15.img output.img [--robotd /path/to/robotd] [--console-dir /path/to/console] [--prepared-copy]
set -euo pipefail

usage() {
    echo '用法：build-r16-from-r15.sh r15.img output.img [--robotd /path/to/robotd] [--console-dir /path/to/console] [--prepared-copy]' >&2
    exit 2
}

if [[ $# -lt 2 ]]; then
    usage
fi

base_arg="$1"
output_arg="$2"
shift 2

robotd_arg=
console_arg=
prepared_copy=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --robotd)
            [[ $# -ge 2 ]] || usage
            robotd_arg="$2"
            shift 2
            ;;
        --console-dir)
            [[ $# -ge 2 ]] || usage
            console_arg="$2"
            shift 2
            ;;
        --prepared-copy)
            prepared_copy=1
            shift
            ;;
        *)
            usage
            ;;
    esac
done

here=$(cd -- "$(dirname -- "$0")" && pwd)
opi_dir=$(cd -- "$here/.." && pwd)
repo_root=$(cd -- "$opi_dir/../.." && pwd)
console="${console_arg:-$opi_dir/console}"

if [[ -z $robotd_arg ]]; then
    if [[ -f "$repo_root/target/aarch64-unknown-linux-gnu/release/robotd" ]]; then
        robotd_arg="$repo_root/target/aarch64-unknown-linux-gnu/release/robotd"
    else
        robotd_arg="$repo_root/target/r16-board/aarch64-unknown-linux-gnu/release/robotd"
    fi
fi

base=$(realpath -- "$base_arg")
output=$(realpath -m -- "$output_arg")
robotd_bin=$(realpath -- "$robotd_arg")
pending="$output.partial"
test "$base" != "$output"
test ! -e "$output"
test ! -e "$output.sha256"
test -f "$robotd_bin"

echo "1/5 校验源镜像、ARM64 robotd 与双机型最新 ONNX 模型哈希"
python3 -B - "$robotd_bin" "$repo_root" <<'PY'
import hashlib
import struct
import sys
from pathlib import Path

robotd = Path(sys.argv[1])
repo = Path(sys.argv[2])
data = robotd.read_bytes()
assert data[:5] == b"\x7fELF\x02", "robotd is not 64-bit ELF"
e_machine = struct.unpack_from("<H", data, 18)[0]
assert e_machine == 183, f"robotd is not AArch64 (e_machine={e_machine})"
for required in (
    b"hd1910_servo_profile",
    b"hd1910_local_goal",
    b"joint_kp_overrides",
    b"position_kp_neck_pitch",
    b"position_kp_knees",
    b"ground_pick_feedback_recovery",
    b"ground_pick_mouth_enabled",
    b"ground_pick_use_closed_stop",
    b"roulade_contract",
    b"stateless",
    b"latch_v1",
):
    assert required in data, f"robotd missing symbol/key: {required!r}"
banned = bytes.fromhex("6b6973737179")
assert banned not in data.lower(), "robotd contains forbidden legacy identifier"

models = [
    ("training/policies/sweep/hd1910/20261126-m6-lateral/hd1910_walk_m6_lateral_9497.onnx", "f19533385dd5f9afb39e61ebca83e60a190af28bb1bb2b025ada6066e0e2a72e"),
    ("training/policies/sweep/hd1910/20261202-recovery-clearance/hd1910_standup_clearance_13995.onnx", "973dcb3280c41ceeaf48d509b0b8346e8741a48c2189e72f729daf444ca2860c"),
    ("training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_sitstand_8997.onnx", "d0ccad1da404953bd13d159855728dc963e3e63ad871b7858c43b4db4545e88e"),
    ("training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_ground-pick_8497.onnx", "da26951cb23b01c3af38d100f16c69df8b82fd6179625c73606602158904e948"),
    ("training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_roulade_11497.onnx", "cc88e35d50db622d90b962791de5fa34d6310542e401e7354704d84d200e1eec"),
    ("training/policies/sweep/hl2915/20261127-stride-style/hl2915_walk_stride_style_6149.onnx", "8c0cf2789eb6d4c07e7dc7b25fef10e9c3b42304b318e51b6413bd2d7c72765a"),
    ("training/policies/sweep/hl2915/20261205-v2-skills/hl2915_standup_limited_10250.onnx", "dd66167075d9705ed20a0e4daf4acda243e6e040d2ecb8b2405cf7f8ac6eead3"),
    ("reports/xiaobai-tissue-20261205/hl2915_tissue_contact_8200.onnx", "2496677caa8b9669b2624bff264e4b9c0590a9e756dedd9a8baf3bc757d31500"),
    ("training/policies/sweep/hl2915/20261205-v2-skills/hl2915_leg_drive_v2_13200.onnx", "befa2882d5450743259e5417e0574b4b97e037e8e99cde48fa45dabb64a564df"),
]
for rel, expected in models:
    p = repo / rel
    assert p.is_file(), f"missing model: {p}"
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    assert got == expected, f"hash mismatch for {p.name}: {got} != {expected}"
print(f"robotd SHA-256: {hashlib.sha256(data).hexdigest()} (AArch64 OK, 9 ONNX models OK)")
PY

input_hash=$(awk 'NR == 1 {print $1}' "$base.sha256")
[[ "$input_hash" =~ ^[a-f0-9]{64}$ ]]
if [[ $prepared_copy -eq 0 ]]; then
    test ! -e "$pending"
    cp --sparse=always -- "$base" "$pending"
fi
printf '%s  %s\n' "$input_hash" "$pending" | sha256sum -c -

root=$(mktemp -d)
loop=
qemu_guest=
cleanup() {
    if [[ -n $qemu_guest && -d $(dirname -- "$root$qemu_guest") ]]; then
        rm -rf -- "$(dirname -- "$root$qemu_guest")" 2>/dev/null || true
    fi
    if mountpoint -q "$root"; then umount "$root"; fi
    if [[ -n $loop ]]; then losetup -d "$loop"; fi
    rmdir "$root"
}
trap cleanup EXIT

offset=$(sfdisk --json "$pending" | python3 -c '
import json, sys
table = json.load(sys.stdin)["partitiontable"]
assert len(table["partitions"]) == 1
print(table["sectorsize"] * table["partitions"][0]["start"])
')
loop=$(losetup --find --show --offset "$offset" "$pending")
mount "$loop" "$root"

release_file="$root/etc/duckbuddy-image-release"
grep -qx 'DUCKBUDDY_IMAGE_REVISION=r15' "$release_file"

home="$root/home/orangepi"
web="$home/duckweb"
brain="$home/duckbrain"
robot="$home/robot"
policies="$robot/policies"
units="$home/.config/systemd/user"
owner=$(stat -c %u "$web/duckconsole.py")
group=$(stat -c %g "$web/duckconsole.py")

install_lf() {
    local mode="$1" uid="$2" gid="$3" src="$4" dst="$5"
    local tmp
    tmp=$(mktemp)
    sed 's/\r$//' "$src" > "$tmp"
    install -m "$mode" -o "$uid" -g "$gid" "$tmp" "$dst"
    rm -f -- "$tmp"
}

echo "2/5 写入新版 4 栏网页后台、摄像头控制台适配、动态人设大脑、统一 robotd、双机型参数与最新模型"
for name in duckconsole.py robot_control.py persona_settings.py console.html console.css console.js persona.html persona.js; do
    install_lf 644 "$owner" "$group" "$console/$name" "$web/$name"
done
if [[ -f "$console/vision_console.py" ]]; then
    install_lf 644 "$owner" "$group" "$console/vision_console.py" "$home/visiond/vision_console.py"
elif [[ -f "$opi_dir/console/vision_console.py" ]]; then
    install_lf 644 "$owner" "$group" "$opi_dir/console/vision_console.py" "$home/visiond/vision_console.py"
fi
if [[ -f "$units/visiond-dev.service" ]] && grep -q '/visiond/visiond\.py' "$units/visiond-dev.service"; then
    sed -i 's|/visiond/visiond\.py|/visiond/vision_console.py|g' "$units/visiond-dev.service"
fi
install_lf 644 "$owner" "$group" "$opi_dir/openrouter_brain.py" "$brain/openrouter_brain.py"

for model in hd1910 hl2915; do
    install -d -m 755 -o "$owner" -g "$group" "$robot/robotd-runtime/$model"
    install -m 755 -o "$owner" -g "$group" "$robotd_bin" "$robot/robotd-runtime/$model/robotd"
done

for rel in \
    training/policies/sweep/hd1910/20261126-m6-lateral/hd1910_walk_m6_lateral_9497.onnx \
    training/policies/sweep/hd1910/20261202-recovery-clearance/hd1910_standup_clearance_13995.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_sitstand_8997.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_ground-pick_8497.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_roulade_11497.onnx \
    training/policies/sweep/hl2915/20261127-stride-style/hl2915_walk_stride_style_6149.onnx \
    training/policies/sweep/hl2915/20261205-v2-skills/hl2915_standup_limited_10250.onnx \
    reports/xiaobai-tissue-20261205/hl2915_tissue_contact_8200.onnx \
    training/policies/sweep/hl2915/20261205-v2-skills/hl2915_leg_drive_v2_13200.onnx; do
    install -m 644 -o "$owner" -g "$group" "$repo_root/$rel" "$policies/$(basename -- "$rel")"
done

# Remove superseded legacy policy files.
rm -f -- "$policies"/hd1910_walk_*_m6_p5_8498.onnx \
         "$policies"/hl2915_d0_2a_standup_9497.onnx \
         "$policies"/hl2915_d0_2a_roulade_10997.onnx

install_lf 644 "$owner" "$group" "$opi_dir/duck.toml" "$robot/duck.toml"
install_lf 644 "$owner" "$group" "$opi_dir/walk-hd1910.toml" "$robot/walk-hd1910.toml"
install_lf 644 "$owner" "$group" "$opi_dir/walk-hl2915.toml" "$robot/walk-hl2915.toml"
install_lf 755 0 0 "$opi_dir/duck-model" "$root/usr/local/bin/duck-model"
sh -n "$root/usr/local/bin/duck-model"

ln -sfn "walk-hd1910.toml" "$robot/walk.toml"
ln -sfn "robotd-runtime/hd1910/robotd" "$robot/robotd"
ln -sfn "duck.toml" "$robot/active.toml"
chown -h "$owner:$group" "$robot/walk.toml" "$robot/robotd" "$robot/active.toml"
rm -f -- "$robot"/duck.toml.bak-*

printf 'DUCKBUDDY_IMAGE_REVISION=r16\nDUCKBUDDY_IMAGE_VARIANT=console\n' > "$release_file"

echo "3/5 静态校验 r16 配置、双机型切换往返、中性命名与出厂干净状态"
python3 -B - "$root" <<'PY'
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

root = Path(sys.argv[1])
home = root / "home/orangepi"
web = home / "duckweb"
brain = home / "duckbrain"
units = home / ".config/systemd/user"
robot = home / "robot"
switch = root / "usr/local/bin/duck-model"
banned = bytes.fromhex("6b6973737179").decode("ascii")

for source in (
    web / "duckconsole.py",
    web / "robot_control.py",
    web / "persona_settings.py",
    web / "duckweb.py",
    brain / "openrouter_brain.py",
    brain / "ai_settings.py",
):
    compile(source.read_bytes(), str(source), "exec")

html_text = (web / "console.html").read_text(encoding="utf-8")
for marker in ('id="tab-control"', 'id="tab-ai"', 'id="tab-monitor"', 'id="tab-settings"', 'id="head-joystick-zone"', 'data-mode="roller"', 'href="/name"'):
    assert marker in html_text, f"missing marker in console.html: {marker}"
tab_ids = set(re.findall(r'data-tab="([^"]+)"', html_text))
assert tab_ids == {"control", "ai", "monitor", "settings"}, f"r16 console must contain only the 4 standard tabs, got: {sorted(tab_ids)}"
assert 'id="name-form"' in (web / "persona.html").read_text(encoding="utf-8")
assert "ExecStart=/usr/bin/python3 %h/duckweb/duckconsole.py" in (units / "duckweb-dev.service").read_text()
assert "ExecStart=/usr/bin/python3 %h/duckbrain/openrouter_brain.py" in (units / "duckbrain-openrouter.service").read_text()
assert "vision_console.py" in (units / "visiond-dev.service").read_text()
assert (home / "visiond/vision_console.py").is_file()
assert json.loads((home / "persona/example.json").read_text(encoding="utf-8"))["name"] == "豆豆"

# Neutral naming gate across configs, scripts, and policy filenames
for path in (robot / "duck.toml", robot / "walk-hd1910.toml", robot / "walk-hl2915.toml", switch):
    assert banned not in path.read_text(encoding="utf-8").lower(), f"forbidden token in {path}"
for p in (robot / "policies").iterdir():
    assert banned not in p.name.lower(), f"forbidden token in policy filename {p.name}"

# Factory hygiene and calibration gate checks
assert not (home / ".config/duck/persona.json").exists()
assert not list((home / ".config/duck").glob("*.key"))
assert not list(robot.glob("duck.toml.bak-*"))
ai_raw = json.loads((home / ".config/duck/ai-settings.json").read_text(encoding="utf-8"))
assert "credentials" not in ai_raw
assert all("api_key" not in ai_raw.get(k, {}) for k in ("model", "tts"))
assert (units / "default.target.wants/duckweb-dev.service").is_symlink()
assert (units / "default.target.wants/duckbrain-openrouter.service").is_symlink()
assert (units / "default.target.wants/duck-wifi-setup.service").is_symlink()
for service in ("robotd-dev", "padd-dev", "lifed-dev", "voiced-dev", "tofd-dev", "visiond-dev"):
    assert not (units / f"default.target.wants/{service}.service").is_symlink(), service
assert (root / "etc/systemd/system/multi-user.target.wants/duck-hotspot-setup.service").is_symlink()
assert not any((root / "etc/NetworkManager/system-connections").iterdir())
assert not (home / ".ssh/authorized_keys").exists()
assert not (root / "root/.ssh/authorized_keys").exists()
assert not (root / "var/lib/duck/firstboot.done").exists()
assert not (root / "etc/machine-id").read_bytes().strip()

# Fresh HD-1910 default config & policy slots
cfg = tomllib.loads((robot / "duck.toml").read_text(encoding="utf-8"))
assert cfg["battery"]["cells"] == [2] and cfg["battery"]["max_volts"] == 8.4
assert cfg["bus"]["position_kp"] == 8 and cfg["bus"]["position_kp_head"] == 5 and cfg["bus"]["position_kd"] == 0
assert cfg["bus"]["position_kp_neck_pitch"] == 10 and cfg["bus"]["position_kp_knees"] == 10
assert cfg["bus"]["joint_kp_overrides"] == {"head_pitch": 8}
assert cfg["bus"]["hd1910_servo_profile"] is True and cfg["bus"]["hd1910_local_goal"] is True
assert cfg["bus"]["current_limit_ma"] == 1300.0 and cfg["bus"]["current_ma_per_count"] == 0.65
assert cfg["bus"]["joint_offsets"] == [0] * 15 and "policy" not in cfg
assert (robot / "walk.toml").readlink() == Path("walk-hd1910.toml")
assert (robot / "robotd").readlink() == Path("robotd-runtime/hd1910/robotd")
for model in ("hd1910", "hl2915"):
    policy = tomllib.loads((robot / f"walk-{model}.toml").read_text(encoding="utf-8"))["policy"]
    for slot in ("walk", "stand", "sitstand", "ground_pick", "roulade"):
        assert (root / policy[slot].lstrip("/")).is_file(), (model, slot, policy[slot])

# Test duck-model switching hd1910 -> hl2915 -> hd1910 in an isolated sandbox copy
with tempfile.TemporaryDirectory(prefix="duck-model-test-") as td:
    fake_home = Path(td)
    fake_robot = fake_home / "robot"
    fake_robot.mkdir()
    for fname in ("duck.toml", "walk-hd1910.toml", "walk-hl2915.toml"):
        shutil.copy2(robot / fname, fake_robot / fname)
    for model in ("hd1910", "hl2915"):
        rt = fake_robot / "robotd-runtime" / model
        rt.mkdir(parents=True)
        stub = rt / "robotd"
        stub.write_text("#!/bin/sh\n", encoding="utf-8")
        stub.chmod(0o755)
    env = {**os.environ, "HOME": str(fake_home)}

    # Switch uncalibrated to hl2915
    subprocess.run(["sh", str(switch), "hl2915"], env=env, check=True)
    hl_cfg = tomllib.loads((fake_robot / "duck.toml").read_text(encoding="utf-8"))
    assert hl_cfg["battery"] == {"cells": [3], "max_volts": 14.0}
    assert hl_cfg["bus"]["position_kp"] == 10 and hl_cfg["bus"]["position_kp_head"] == 6 and hl_cfg["bus"]["position_kd"] == 0
    assert hl_cfg["bus"]["current_limit_ma"] == 2000.0 and hl_cfg["bus"]["current_ma_per_count"] == 6.5
    assert hl_cfg["bus"]["joint_signs"] == [-1] * 15
    assert "hd1910_servo_profile" not in hl_cfg["bus"] and hl_cfg["bus"].get("joint_kp_overrides") == {"head_pitch": 12}
    assert "policy" not in hl_cfg

    # Append walk-hl2915.toml (simulating duck-services on) then switch back to hd1910 and again to hl2915
    with (fake_robot / "duck.toml").open("a", encoding="utf-8") as fh:
        fh.write((fake_robot / "walk-hl2915.toml").read_text(encoding="utf-8"))
    subprocess.run(["sh", str(switch), "hd1910"], env=env, check=True)
    hd_full = tomllib.loads((fake_robot / "duck.toml").read_text(encoding="utf-8"))
    assert hd_full["bus"]["position_kp"] == 8 and hd_full["bus"]["hd1910_servo_profile"] is True
    assert hd_full["bus"]["current_limit_ma"] == 1300.0
    assert hd_full["policy"]["walk"].endswith("hd1910_walk_m6_lateral_9497.onnx")
    assert hd_full["policy"]["stand"].endswith("hd1910_standup_clearance_13995.onnx")

    subprocess.run(["sh", str(switch), "hl2915"], env=env, check=True)
    hl_full = tomllib.loads((fake_robot / "duck.toml").read_text(encoding="utf-8"))
    assert hl_full["bus"]["position_kp"] == 10 and hl_full["bus"]["position_kp_head"] == 6 and hl_full["bus"]["position_kd"] == 0
    assert hl_full["bus"]["joint_kp_overrides"] == {"head_pitch": 12}
    assert hl_full["bus"]["current_limit_ma"] == 2000.0
    assert hl_full["policy"]["walk"].endswith("hl2915_walk_stride_style_6149.onnx")
    assert hl_full["policy"]["stand"].endswith("hl2915_standup_limited_10250.onnx")
    assert hl_full["policy"]["ground_pick"].endswith("hl2915_tissue_contact_8200.onnx")
    assert hl_full["policy"]["roulade"].endswith("hl2915_leg_drive_v2_13200.onnx")
    assert hl_full["policy"]["roulade_contract"] == "stateless" and hl_full["policy"]["roulade_duration"] == 2.2

print("r16 静态校验、双机型切换往返、中性命名与出厂干净状态核对通过")
PY

if command -v qemu-aarch64-static >/dev/null 2>&1; then
    echo "4/5 在 ARM64 镜像运行环境内执行控制台自检 + HD-1910/HL-2915 双机型 robotd --fake 实载自检"
    support=$(mktemp -d "$root/tmp/duck-r16-check.XXXXXXXX")
    support_rel="${support#"$root"}"
    qemu_guest="$support_rel/qemu"
    install -m 755 "$(command -v qemu-aarch64-static)" "$root$qemu_guest"

    # Prepare both HD-1910 and HL-2915 combined configs on the host using the image's duck-model
    python3 -B - "$root" "$support" <<'PY'
import os
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
support = Path(sys.argv[2])
robot_dir = root / "home/orangepi/robot"
switch = root / "usr/local/bin/duck-model"

for model in ("hd1910", "hl2915"):
    sim_home = support / f"sim-{model}"
    sim_robot = sim_home / "robot"
    sim_robot.mkdir(parents=True)
    for fn in ("duck.toml", "walk-hd1910.toml", "walk-hl2915.toml"):
        shutil.copy2(robot_dir / fn, sim_robot / fn)
    for m in ("hd1910", "hl2915"):
        rt = sim_robot / "robotd-runtime" / m
        rt.mkdir(parents=True)
        stub = rt / "robotd"
        stub.write_text("#!/bin/sh\n", encoding="utf-8")
        stub.chmod(0o755)
    subprocess.run(["sh", str(switch), model], env={**os.environ, "HOME": str(sim_home)}, check=True)
    text = (sim_robot / "duck.toml").read_text(encoding="utf-8")
    text += (sim_robot / f"walk-{model}.toml").read_text(encoding="utf-8")
    text = text.replace("[audio]\n", "[audio]\nenabled = false\n", 1)
    (support / f"{model}.toml").write_text(text, encoding="utf-8")
    shutil.rmtree(sim_home)
PY

    HOME=/home/orangepi chroot "$root" "$qemu_guest" /usr/bin/python3 -B - "$qemu_guest" "$support_rel" <<'PY'
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

qemu_bin = sys.argv[1]
support_rel = Path(sys.argv[2])

sys.path.insert(0, "/home/orangepi/duckweb")
sys.path.insert(0, "/home/orangepi/duckbrain")
sys.path.insert(0, "/home/orangepi/persona")

import ai_settings
import duckconsole
import duckweb
import openrouter_brain
import persona_settings
import robot_control

assert issubclass(duckconsole.ConsoleHandler, duckweb.Handler)
p = persona_settings.read()
assert p["name"] == "豆豆", p
prompt = openrouter_brain.build_system_prompt()
assert "豆豆" in prompt, prompt
ai = ai_settings.public()
assert ai["model"]["provider"] == "zhipu" and not ai["model"]["has_key"]
snap = duckconsole.CONTROL.snapshot(fresh=True)
assert len(snap["servos"]) == 15 and len(snap["expressions"]) >= 12
assert snap["modes"]["roller"]["available"] is False
assert not duckconsole._has_ducklife_unit()

# Real ARM64 robotd --fake startup & ONNX Runtime policy load test for BOTH HD-1910 and HL-2915
robotd_bin = "/home/orangepi/robot/robotd"
unit_text = Path("/home/orangepi/.config/systemd/user/robotd-dev.service").read_text(encoding="utf-8")
ort_path = None
for line in unit_text.splitlines():
    if line.startswith("Environment=ORT_DYLIB_PATH="):
        ort_path = line.split("=", 2)[2].strip().replace("%h", "/home/orangepi")
        break
assert ort_path and Path(ort_path).exists(), f"missing ORT_DYLIB_PATH from robotd-dev.service: {ort_path!r}"

for model, expected in (
    ("hd1910", {
        "walk": "hd1910_walk_m6_lateral_9497.onnx",
        "stand": "hd1910_standup_clearance_13995.onnx",
        "sitstand": "hd1910_m6_sitstand_8997.onnx",
        "ground_pick": "hd1910_m6_ground-pick_8497.onnx",
        "roulade": "hd1910_m6_roulade_11497.onnx",
    }),
    ("hl2915", {
        "walk": "hl2915_walk_stride_style_6149.onnx",
        "stand": "hl2915_standup_limited_10250.onnx",
        "sitstand": "hl2915_sitstand_v4bl_3999.onnx",
        "ground_pick": "hl2915_tissue_contact_8200.onnx",
        "roulade": "hl2915_leg_drive_v2_13200.onnx",
    }),
):
    conf = support_rel / f"{model}.toml"
    sock_path = str(support_rel / f"{model}.sock")
    env = {
        **os.environ,
        "HOME": "/home/orangepi",
        "LD_LIBRARY_PATH": f"{Path(ort_path).parent}:/home/orangepi/robot:/home/orangepi/robot/lib",
        "ORT_DYLIB_PATH": ort_path,
        "RUST_LOG": "info",
    }
    proc = subprocess.Popen(
        [qemu_bin, robotd_bin, "--fake", "--params", str(conf), "--socket", sock_path],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )
    try:
        deadline = time.monotonic() + 30.0
        reply = None
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                out = proc.stdout.read() if proc.stdout else ""
                raise RuntimeError(f"robotd exited early ({proc.returncode}) for {model}:\n{out}")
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
            time.sleep(0.25)
        assert reply and reply.get("accepted"), f"robotd subscribe failed for {model}: {reply}"
        assert not reply.get("unavailable"), f"robotd policy unavailable for {model}: {reply}"
        for slot, fname in expected.items():
            got = reply.get(slot) or ""
            assert got.endswith(fname), f"{model}.{slot} mismatch: got {got!r}, want {fname!r}"
        print(f"ARM64 robotd --fake [{model}] 通过: 5/5 策略加载正常")
    finally:
        proc.terminate()
        try:
            out, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
        assert "unknown field" not in out.lower() and "ignored" not in out.lower(), f"unexpected TOML warning in {model}:\n{out}"

print("ARM64 镜像内控制台自检 + 双机型 robotd --fake 全策略实载自检全部通过")
PY
    rm -rf -- "$support"
    qemu_guest=
fi

echo "5/5 卸载、fsck 与写入 SHA-256"
sync
umount "$root"
losetup -d "$loop"
loop=$(losetup --find --show --read-only --offset "$offset" "$pending")
e2fsck -fn "$loop"
losetup -d "$loop"
loop=
rmdir "$root"
trap - EXIT

digest=$(sha256sum "$pending" | cut -d ' ' -f 1)
mv -- "$pending" "$output"
printf '%s  %s\n' "$digest" "$(basename -- "$output")" > "$output.sha256"
ls -lh -- "$output" "$output.sha256"
