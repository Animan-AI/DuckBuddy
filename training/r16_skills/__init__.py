"""DuckBuddy r16 dual-model training recipes (HD-1910 2S & HL-2915 3S).

Registers the verified r16 walk, stand-up, sit-stand, ground-pick, and forward-roll
tasks for both HD-1910 (2S, Luwu Dynamics M6 BAM parameters) and HL-2915 (3S, P10/P6 D0 2A).
"""
from dataclasses import replace

from mjlab.managers import EventTermCfg, RewardTermCfg
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks.mdp import randomize_bam_friction

from .hd1910_actuator import hardware_actuator

PARENT = "Mjlab-Velocity-Flat-Backlash-WideFriction-V6LP-Sym-YawDrift-LinMid-Kp16-HD1910-MicroDuck"
TASK = PARENT.replace("Kp16-HD1910", "M6-P5-HD1910")
LATERAL_PARENT = PARENT.replace("-LinMid-", "-LinMid-LateralWindow-")
LATERAL_TASK = TASK.replace("-LinMid-", "-LinMid-LateralWindow-")
STYLE_TASK = LATERAL_TASK.replace("-LateralWindow-", "-LateralWindow-StrideStyle-")
HL_PARENT = "Mjlab-Velocity-Flat-Backlash-WideFriction-V6LP-Sym-YawDrift-HL2915-MicroDuck"
HL_STYLE_TASK = HL_PARENT.replace("-HL2915-", "-LateralWindow-StrideStyle-HL2915-")


def apply_m6(cfg):
    robot = cfg.scene.entities["robot"]
    robot.articulation = replace(robot.articulation, actuators=(hardware_actuator(backlash=True),))
    # The parent scales a P32 motor down to P16 and randomizes gains per joint.
    # The M6 reference motor already uses P5; restore friction-only randomization.
    cfg.events.pop("randomize_joint_actuators", None)
    cfg.events["randomize_joint_friction"] = EventTermCfg(
        func=randomize_bam_friction, mode="reset", params={"scale_range": (0.9, 1.1)}
    )
    cfg.events["randomize_armature"].params["ranges"] = (0.9, 1.1)
    cfg.events["randomize_backlash"].params["half_deg"] = (1.0, 1.0)
    return cfg


def register():
    register_mjlab_task(
        task_id=TASK,
        env_cfg=apply_m6(load_env_cfg(PARENT)),
        play_env_cfg=apply_m6(load_env_cfg(PARENT, play=True)),
        rl_cfg=load_rl_cfg(PARENT),
        runner_cls=load_runner_cls(PARENT),
    )
    train, play = (load_env_cfg(TASK, play=p) for p in (False, True))
    for cfg, play_mode in ((train, False), (play, True)):
        cfg.rewards["track_linear_velocity"] = load_env_cfg(
            LATERAL_PARENT, play=play_mode
        ).rewards["track_linear_velocity"]
    register_mjlab_task(
        task_id=LATERAL_TASK,
        env_cfg=train,
        play_env_cfg=play,
        rl_cfg=load_rl_cfg(TASK),
        runner_cls=load_runner_cls(TASK),
    )
    from .stride_style import StrideStyle

    train, play = (load_env_cfg(LATERAL_TASK, play=p) for p in (False, True))
    for cfg in (train, play):
        cfg.rewards["straight_stride_style"] = RewardTermCfg(
            func=StrideStyle,
            weight=1.0,
            params=dict(cadence=3.75, travel_m=0.035, cadence_width=0.50, travel_width_m=0.009),
        )
        cfg.rewards["yaw_drift"].weight = 2.0
    register_mjlab_task(
        task_id=STYLE_TASK,
        env_cfg=train,
        play_env_cfg=play,
        rl_cfg=load_rl_cfg(LATERAL_TASK),
        runner_cls=load_runner_cls(LATERAL_TASK),
    )
    from mjlab_microduck.tasks.mdp import lateral_window_velocity_tracking

    train, play = (load_env_cfg(HL_PARENT, play=p) for p in (False, True))
    for cfg in (train, play):
        tracking = cfg.rewards["track_linear_velocity"]
        tracking.func = lateral_window_velocity_tracking
        tracking.params.update(window_s=0.5, walking_threshold=0.01)
        cfg.rewards["straight_stride_style"] = RewardTermCfg(
            func=StrideStyle,
            weight=1.0,
            params=dict(cadence=3.50, travel_m=0.036, cadence_width=0.50, travel_width_m=0.009),
        )
        cfg.rewards["yaw_drift"].weight = 2.0
    register_mjlab_task(
        task_id=HL_STYLE_TASK,
        env_cfg=train,
        play_env_cfg=play,
        rl_cfg=load_rl_cfg(HL_PARENT),
        runner_cls=load_runner_cls(HL_PARENT),
    )

    from .skills import register_skills
    from . import (
        hl2915_d0_skills,
        recovery_clearance,
        roulade_from_rest,
        roulade_leg_drive,
        standup_and_roll_v2,
        tissue_contact,
        tissue_pick,
    )

    register_skills()
    recovery_clearance.register()
    hl2915_d0_skills.register()
    roulade_from_rest.register()
    tissue_pick.register()
    tissue_contact.register()
    roulade_leg_drive.register()
    standup_and_roll_v2.register()
