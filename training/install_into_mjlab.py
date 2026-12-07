#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Install DuckBuddy's dual-model (HL-2915 3S + HD-1910 2S) training pack into microduck_rl.

Usage:
    python training/install_into_mjlab.py /path/to/microduck_rl
    python training/install_into_mjlab.py /path/to/microduck_rl --dry-run

What this script installs into <microduck_rl>/src/mjlab_microduck/:
  1. BAM actuator models: actuator/hl2915.py, actuator/hd1910.py
  2. Robot constants:     robot/hl2915_constants.py, robot/hd1910_constants.py
  3. Mass-scaled MJCFs:   robot/microduck_hl2915/ (850 g) & robot/microduck_hd1910/ (806 g)
                          plus hl2915_m4.json & hd1910_m4.json
  4. Task packages:       tasks/hl2915.py & tasks/r16_skills/ (all 10 r16 dual-model recipes)
  5. MDP & task hook:     appends lateral_window_velocity_tracking to tasks/mdp.py and
                          imports mjlab_microduck.tasks.hl2915 in tasks/__init__.py (idempotent)
"""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

TRAINING_DIR = Path(__file__).resolve().parent


def copy_file(src: Path, dst: Path, dry_run: bool) -> None:
    print(f"  copy  {src.relative_to(TRAINING_DIR)} -> {dst}")
    if dry_run:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def copy_tree(src: Path, dst: Path, dry_run: bool) -> None:
    print(f"  sync  {src.relative_to(TRAINING_DIR)}/ -> {dst}/")
    if dry_run:
        return
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def append_if_missing(target: Path, marker: str, snippet: str, dry_run: bool) -> None:
    text = target.read_text(encoding="utf-8")
    if marker in text:
        print(f"  keep  {target} (already contains {marker!r})")
        return
    print(f"  patch {target} (+ {marker!r})")
    if dry_run:
        return
    sep = "" if text.endswith("\n") else "\n"
    target.write_text(text + sep + "\n" + snippet.lstrip("\n"), encoding="utf-8", newline="")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("microduck_rl", type=Path, help="Path to a local clone of pollen-robotics/microduck_rl")
    ap.add_argument("--hl2915-total", type=float, default=0.850, help="HL-2915 total mass in kg (default: 0.850)")
    ap.add_argument("--hl2915-servo", type=float, default=0.028, help="HL-2915 servo mass in kg (default: 0.028)")
    ap.add_argument("--hd1910-total", type=float, default=0.806, help="HD-1910 total mass in kg (default: 0.806)")
    ap.add_argument("--hd1910-servo", type=float, default=0.021, help="HD-1910 servo mass in kg (default: 0.021)")
    ap.add_argument("--dry-run", action="store_true", help="Print actions without modifying files")
    args = ap.parse_args()

    rl_root = args.microduck_rl.resolve()
    pkg = rl_root / "src" / "mjlab_microduck"
    base_mjcf = pkg / "robot" / "microduck"
    mdp_py = pkg / "tasks" / "mdp.py"
    tasks_init = pkg / "tasks" / "__init__.py"

    for req in (pkg, base_mjcf, mdp_py, tasks_init):
        if not req.exists():
            sys.exit(f"ERROR: expected {req} inside microduck_rl checkout")

    print(f"Installing DuckBuddy HL-2915 + HD-1910 training pack into {pkg}")

    # 1. BAM actuator models
    copy_file(TRAINING_DIR / "bam/hl2915.py", pkg / "actuator/hl2915.py", args.dry_run)
    copy_file(TRAINING_DIR / "bam/hd1910.py", pkg / "actuator/hd1910.py", args.dry_run)

    # 2. Robot constants
    copy_file(TRAINING_DIR / "hl2915/hl2915_constants.py", pkg / "robot/hl2915_constants.py", args.dry_run)
    copy_file(TRAINING_DIR / "hl2915/hd1910_constants.py", pkg / "robot/hd1910_constants.py", args.dry_run)

    # 3. Mass-scaled MJCF directories + BAM m4 JSONs
    make_models = TRAINING_DIR / "hl2915/make_models.py"
    for name, total, servo, param_src, param_name in (
        ("microduck_hl2915", args.hl2915_total, args.hl2915_servo, TRAINING_DIR / "bam/params/hl2915/m4.json", "hl2915_m4.json"),
        ("microduck_hd1910", args.hd1910_total, args.hd1910_servo, TRAINING_DIR / "bam/params/hd1910/m4.json", "hd1910_m4.json"),
    ):
        out_dir = pkg / "robot" / name
        cmd = [sys.executable, str(make_models), str(base_mjcf), str(out_dir), "--total", str(total), "--servo", str(servo)]
        print("  build", " ".join(cmd))
        if not args.dry_run:
            subprocess.run(cmd, check=True)
        copy_file(param_src, out_dir / param_name, args.dry_run)

    # 4. Task registry & r16_skills package
    copy_file(TRAINING_DIR / "hl2915/hl2915_tasks.py", pkg / "tasks/hl2915.py", args.dry_run)
    copy_tree(TRAINING_DIR / "r16_skills", pkg / "tasks/r16_skills", args.dry_run)

    # 5. Patch lateral_window_velocity_tracking into tasks/mdp.py and hook tasks/__init__.py
    sway_src = (TRAINING_DIR / "hl2915/hd1910_sway_mdp.py").read_text(encoding="utf-8")
    body_start = sway_src.index("class lateral_window_velocity_tracking")
    mdp_snippet = (
        "# --- DuckBuddy lateral_window_velocity_tracking ---\n"
        "from mjlab.managers.scene_entity_config import SceneEntityCfg as _DuckSceneEntityCfg\n"
        + sway_src[body_start:].replace('SceneEntityCfg("robot")', '_DuckSceneEntityCfg("robot")')
    )
    append_if_missing(mdp_py, "class lateral_window_velocity_tracking", mdp_snippet, args.dry_run)
    append_if_missing(
        tasks_init,
        "mjlab_microduck.tasks.hl2915",
        "# DuckBuddy dual-model tasks (HL-2915 3S & HD-1910 2S)\nimport mjlab_microduck.tasks.hl2915  # noqa: F401\n",
        args.dry_run,
    )

    print("Done. Verify with: .venv/bin/python -c 'import mjlab_microduck; print(\"OK\")'")


if __name__ == "__main__":
    main()
