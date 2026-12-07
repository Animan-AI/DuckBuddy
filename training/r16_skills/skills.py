"""HD-1910 motions for flat soles and passive roller skates."""
from dataclasses import replace

from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.robot.hd1910_constants import _spec
from mjlab_microduck.robot.microduck_constants import MICRODUCK_ROLLERS_BACKLASH_ROBOT_CFG
from mjlab_microduck.tasks.backlash import make_backlash_variant
from . import apply_m6


# Task name, registered parent, DuckBuddy checkpoint directory, checkpoint, training iterations.
# An empty parent directory starts PPO from random weights on the HD-1910 roller model.
JOBS = (
    ("standup", "Mjlab-StandUp-Flat-Backlash-Sym-RuntimeLP-GyroNoise10-Kp16-HD1910-MicroDuck",
     "2026-11-08_08-52-37_hd1910-stand-noise10-20261107", 9997, 2500),
    ("ground-pick", "Mjlab-GroundPick-Flat-Backlash-Mass920-Sym-Cloth-ClothNear-HL2915-MicroDuck",
     "2026-10-18_09-40-33_hl2915-clothpick-v2", 5998, 2500),
    ("sitstand", "Mjlab-SitStand-Flat-Backlash-Kp16-HD1910-MicroDuck",
     "2026-10-31_01-34-10_hd1910-sitstand-kp16", 6998, 2000),
    ("roulade", "Mjlab-Roulade-Flat-Backlash-HL2915-MicroDuck",
     "2026-10-18_01-06-38_hl2915-roulade-v5", 8998, 2500),
    ("roller-swizzle", "Mjlab-Velocity-Swizzle-Backlash-MicroDuck", "", 0, 8000),
    ("roller-crouch", "Mjlab-RollerCrouch-Flat-Backlash-MicroDuck", "", 0, 8000),
    ("roller-spin", "Mjlab-Spin-Flat-MicroDuck", "", 0, 8000),
    ("roller-standup", "Mjlab-RollerStandUp-Flat-MicroDuck", "", 0, 12000),
)


def task_id(name):
    return f"Mjlab-HD1910-M6-{name}-MicroDuck"


def skill_cfg(name, parent, play):
    from mjlab_microduck.tasks.hl2915 import _randomize_backlash

    cfg = load_env_cfg(parent, play=play)
    roller = name.startswith("roller-")
    if roller and "-Backlash-" not in parent:
        cfg = make_backlash_variant(cfg, MICRODUCK_ROLLERS_BACKLASH_ROBOT_CFG)
    filename = "robot_allcollisions_rollers_backlash.xml" if roller else "robot_allcollisions_backlash.xml"
    robot = cfg.scene.entities["robot"]
    cfg.scene.entities["robot"] = replace(robot, spec_fn=_spec(filename))
    if roller:
        _randomize_backlash(cfg)
    if name == "ground-pick":
        # Retain the cloth task's beak-floor and lift phases, remove HL-2915's extra trunk load.
        ref = load_env_cfg("Mjlab-SitStand-Flat-Backlash-Kp16-HD1910-MicroDuck", play=play)
        cfg.events["randomize_mass_inertia"] = ref.events["randomize_mass_inertia"]
    if name == "standup":
        mix = cfg.curriculum["ground_state_mix"].params["param_stages"][0]["params"]
        mix.update(standing_prob=.1, sitting_prob=.1, face_down_prob=.4, face_up_prob=.4)
    if name == "roller-standup":
        # The pose functions operate on the 14-servo view, not the interleaved wheel joints.
        for term in cfg.rewards.values():
            if "joint_indices" in term.params:
                term.params["joint_indices"] = [0, 1, 2, 3, 4, 9, 10, 11, 12, 13]
    if name == "roller-spin":
        # The plain-wheel task selects all passive joints. Backlash hinges are also passive.
        for term in (cfg.events["randomize_wheel_friction"], cfg.observations["critic"].terms["wheel_vel"]):
            term.params["asset_cfg"].joint_names = (r"^passive_.*wheel$",)
    return apply_m6(cfg)


def register_skills():
    for name, parent, *_ in JOBS:
        register_mjlab_task(task_id=task_id(name), env_cfg=skill_cfg(name, parent, False),
                            play_env_cfg=skill_cfg(name, parent, True), rl_cfg=load_rl_cfg(parent),
                            runner_cls=load_runner_cls(parent))
