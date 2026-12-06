#!/usr/bin/env bash
# Build the standalone ~15 MB r16 in-place upgrade tarball for existing r13/r14/r15 boards.
# Usage: bash pack-r16-upgrade.sh output.tar.gz [--robotd /path/to/robotd] [--console-dir /path/to/console]
set -euo pipefail

usage() {
    echo '用法：pack-r16-upgrade.sh output.tar.gz [--robotd /path/to/robotd] [--console-dir /path/to/console]' >&2
    exit 2
}

if [[ $# -lt 1 ]]; then
    usage
fi

output_arg="$1"
shift

robotd_arg=""
console_arg=""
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

output=$(realpath -m -- "$output_arg")
robotd_bin=$(realpath -- "$robotd_arg")
test -f "$robotd_bin"

echo "1/3 校验 ARM64 robotd 与 10 份双机型 ONNX 模型哈希"
python3 -B - "$robotd_bin" "$repo_root" <<'PY'
import hashlib
import struct
import sys
from pathlib import Path

robotd = Path(sys.argv[1])
repo = Path(sys.argv[2])
data = robotd.read_bytes()
assert data[:5] == b"\x7fELF\x02", "robotd is not 64-bit ELF"
assert struct.unpack_from("<H", data, 18)[0] == 183, "robotd is not AArch64"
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
    ("training/policies/hl2915_sitstand_v4bl_3999.onnx", "52ed3d19ed23722e549de53d082cb204c24cbe79df4a3cc0ec9f5f412309f8d4"),
    ("reports/xiaobai-tissue-20261205/hl2915_tissue_contact_8200.onnx", "2496677caa8b9669b2624bff264e4b9c0590a9e756dedd9a8baf3bc757d31500"),
    ("training/policies/sweep/hl2915/20261205-v2-skills/hl2915_leg_drive_v2_13200.onnx", "befa2882d5450743259e5417e0574b4b97e037e8e99cde48fa45dabb64a564df"),
]
for rel, expected in models:
    p = repo / rel
    assert p.is_file(), f"missing model: {p}"
    got = hashlib.sha256(p.read_bytes()).hexdigest()
    assert got == expected, f"hash mismatch for {p.name}: {got} != {expected}"
print(f"robotd SHA-256: {hashlib.sha256(data).hexdigest()} (AArch64 OK, 10 ONNX models OK)")
PY

stage_parent=$(mktemp -d)
cleanup() { rm -rf -- "$stage_parent"; }
trap cleanup EXIT

stage="$stage_parent/duckbuddy-r16-upgrade"
mkdir -p "$stage/bin" "$stage/config" "$stage/console" "$stage/brain" "$stage/policies"

copy_lf() {
    local mode="$1" src="$2" dst="$3"
    sed 's/\r$//' "$src" > "$dst"
    chmod "$mode" "$dst"
}

echo "2/3 整理升级包目录与校验清单"
copy_lf 755 "$here/upgrade-to-r16.sh" "$stage/upgrade-to-r16.sh"
copy_lf 755 "$opi_dir/duck-model" "$stage/bin/duck-model"
install -m 755 "$robotd_bin" "$stage/bin/robotd"
copy_lf 644 "$opi_dir/walk-hd1910.toml" "$stage/config/walk-hd1910.toml"
copy_lf 644 "$opi_dir/walk-hl2915.toml" "$stage/config/walk-hl2915.toml"
copy_lf 644 "$opi_dir/openrouter_brain.py" "$stage/brain/openrouter_brain.py"

for name in duckconsole.py robot_control.py persona_settings.py vision_console.py console.html console.css console.js persona.html persona.js; do
    copy_lf 644 "$console/$name" "$stage/console/$name"
done
python3 - "$stage/console/console.html" <<'PY'
import pathlib, re, sys
html_text = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
tab_ids = set(re.findall(r'data-tab="([^"]+)"', html_text))
assert tab_ids == {"control", "ai", "monitor", "settings"}, f"r16 console must contain only the 4 standard tabs, got: {sorted(tab_ids)}"
PY

for rel in \
    training/policies/sweep/hd1910/20261126-m6-lateral/hd1910_walk_m6_lateral_9497.onnx \
    training/policies/sweep/hd1910/20261202-recovery-clearance/hd1910_standup_clearance_13995.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_sitstand_8997.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_ground-pick_8497.onnx \
    training/policies/sweep/hd1910/20261127-m6-skills/hd1910_m6_roulade_11497.onnx \
    training/policies/sweep/hl2915/20261127-stride-style/hl2915_walk_stride_style_6149.onnx \
    training/policies/sweep/hl2915/20261205-v2-skills/hl2915_standup_limited_10250.onnx \
    training/policies/hl2915_sitstand_v4bl_3999.onnx \
    reports/xiaobai-tissue-20261205/hl2915_tissue_contact_8200.onnx \
    training/policies/sweep/hl2915/20261205-v2-skills/hl2915_leg_drive_v2_13200.onnx; do
    install -m 644 "$repo_root/$rel" "$stage/policies/$(basename -- "$rel")"
done

cat > "$stage/README-UPGRADE.txt" <<'EOF'
DuckBuddy r13 / r14 / r15 -> r16 无损就地升级说明
================================================

适用对象：
  已完成关节映射与零位标定的 r13 / r14 / r15 老卡，不想重新烧卡标定。
  （新装机或 r12 及更早镜像，请直接烧录完整 r16 整卡镜像。）

升级步骤：
  1. 先让小鸭躺下或用手托稳（升级期间控制服务会短暂停机卸力）。
  2. 将压缩包上传到小鸭主板并解压：
       tar -xzf duckbuddy-r16-upgrade.tar.gz
       cd duckbuddy-r16-upgrade
  3. 以 orangepi 用户运行一键升级脚本（自动识别当前是 HD-1910 还是 HL-2915）：
       bash upgrade-to-r16.sh
     如需显式切换或指定机型，可加参数：
       bash upgrade-to-r16.sh --model hd1910
       bash upgrade-to-r16.sh --model hl2915

升级保障：
  - 完整保留已标定的 joint_ids / joint_signs / joint_offsets / IMU 偏置、Wi-Fi、人设与 API 配置。
  - 自动备份原配置与程序到 ~/.local/state/duck-r16-upgrade/backup-*。
  - 重启前先用新 robotd --fake 预检全部 5 项动作模型，预检失败会自动回滚。
EOF

bash -n "$stage/upgrade-to-r16.sh"
sh -n "$stage/bin/duck-model"

# Hygiene check across all text files and filenames in the staged bundle
python3 -B - "$stage" <<'PY'
import sys
from pathlib import Path

stage = Path(sys.argv[1])
banned = bytes.fromhex("6b6973737179").decode("ascii")
for p in stage.rglob("*"):
    assert banned not in p.name.lower(), f"forbidden filename: {p.name}"
    if p.is_file() and p.suffix not in (".onnx", "") and p.name != "robotd":
        text = p.read_text(encoding="utf-8", errors="ignore")
        assert banned not in text.lower(), f"forbidden token in {p.relative_to(stage)}"
PY

(
    cd "$stage"
    find bin config console brain policies -type f | sort | xargs sha256sum > SHA256SUMS
    sha256sum -c SHA256SUMS --quiet
)

echo "3/3 打包 tar.gz 与写入 SHA-256"
mkdir -p "$(dirname -- "$output")"
tar -C "$stage_parent" --numeric-owner --owner=0 --group=0 -czf "$output" duckbuddy-r16-upgrade
digest=$(sha256sum "$output" | cut -d ' ' -f 1)
printf '%s  %s\n' "$digest" "$(basename -- "$output")" > "$output.sha256"
ls -lh -- "$output" "$output.sha256"
cat "$output.sha256"
