"""HL-2915 (3S + 3S, 920 g, P10/6 D0 2A) & HD-1910 (2S + 2S, P5/8/10 D0) skill fine-tunes.

Targets the verified real-robot joint parameters:
  - HL-2915 (3S): legs P10 / head P6 / D0 (hl2915_m4_d0.json) / 2.0 A / 920 g / LP 0.5·0.7
  - HD-1910 (2S): knees+neck P10 / hips+ankles+head_pitch P8 / head_yaw+roll P5 / D0 / LP 0.5·0.7
"""
from dataclasses import dataclass, fields, replace
from pathlib import Path
import re

import torch
from mjlab.managers import EventTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.robot.hl2915_constants import (
    PerJointBacklashBamActuator,
    PerJointBacklashBamActuatorCfg,
    _per_joint,
)
from mjlab_microduck.tasks.hl2915 import (
    Hl2915JointPositionActionCfg,
    LOWPASS_HEAD,
    LOWPASS_LEGS,
    _mass920,
)
from .hd1910_actuator import Hd1910BacklashActuator, Hd1910BacklashActuatorCfg

PARAMS_D0 = Path(__file__).with_name("hl2915_m4_d0.json")
HD1910_PARAMS = Path(__file__).with_name("hd1910_m6.json")

ROULADE_PARENT = "Mjlab-Roulade-Flat-Backlash-Mass920-HL2915-MicroDuck"
ROULADE_TASK = "Mjlab-HL2915-D0-2A-Roulade-MicroDuck"

CLOTHPICK_PARENT = "Mjlab-GroundPick-Flat-Backlash-Mass920-Sym-Cloth-ClothNear-HL2915-MicroDuck"
CLOTHPICK_TASK = "Mjlab-HL2915-D0-2A-ClothPick-MicroDuck"

STANDUP_PARENT = "Mjlab-hl2915-StandUp-FootClearance-MicroDuck"
STANDUP_TASK = "Mjlab-HL2915-D0-2A-StandUp-MicroDuck"

HD1910_STANDUP_PARENT = "Mjlab-hd1910-StandUp-FootClearance-MicroDuck"
HD1910_STANDUP_TASK = "Mjlab-HD1910-M6-P5810-StandUp-MicroDuck"


class Hl2915D02AActuator(PerJointBacklashBamActuator):
    """Per-joint HL-2915 backlash BAM actuator with configurable goal-current cap (2.0 A)."""

    def initialize(self, mj_model, model, data, device) -> None:
        super().initialize(mj_model, model, data, device)
        self._bam_model.actuator.max_current = float(self.cfg.max_current)
        print(
            f"[Hl2915D02AActuator] kp_fw={self._base_kp:.1f} "
            f"max_current={self._bam_model.actuator.max_current:.2f}A "
            f"viscous={self._bam_model.friction_viscous.value:.4f}"
        )


@dataclass(kw_only=True)
class Hl2915D02AActuatorCfg(PerJointBacklashBamActuatorCfg):
    max_current: float = 2.0

    def build(self, entity, target_ids, target_names) -> Hl2915D02AActuator:
        return Hl2915D02AActuator(self, entity, target_ids, target_names)


class Hd1910PerJointBacklashActuator(Hd1910BacklashActuator):
    """HD-1910 m6 backlash actuator widened to per-joint kp_scale & friction_scale for P5/8/10."""

    def initialize(self, mj_model, model, data, device) -> None:
        super().initialize(mj_model, model, data, device)
        _per_joint(self)
        print(
            f"[Hd1910PerJointBacklashActuator] kp_fw={self._base_kp:.1f} "
            f"joints={len(self._target_names)} kp_scale_shape={tuple(self.kp_scale.shape)}"
        )


@dataclass(kw_only=True)
class Hd1910PerJointBacklashActuatorCfg(Hd1910BacklashActuatorCfg):
    def build(self, entity, target_ids, target_names) -> Hd1910PerJointBacklashActuator:
        return Hd1910PerJointBacklashActuator(self, entity, target_ids, target_names)


def randomize_per_joint_kp_friction(
    env,
    env_ids,
    kp_range,
    friction_range,
    kp_base=None,
    asset_cfg=SceneEntityCfg("robot"),
):
    """Per-joint gain & friction randomization that works on any widened BAM actuator."""
    if env_ids is None:
        env_ids = torch.arange(env.num_envs, device=env.device)
    asset = env.scene[asset_cfg.name]
    for actuator in asset.actuators:
        if not hasattr(actuator, "kp_scale") or actuator.kp_scale.ndim != 2:
            continue
        j = len(actuator.ctrl_ids)
        if actuator.kp_scale.shape[1] != j:
            continue
        n = len(env_ids)

        def draw(lo_hi):
            lo, hi = lo_hi
            return torch.rand(n, j, device=env.device) * (hi - lo) + lo

        kp = draw(kp_range)
        base_vec = [1.0] * j
        for pattern, factor in (kp_base or {}).items():
            for i, name in enumerate(actuator._target_names):
                if re.match(pattern, name):
                    kp[:, i] *= factor
                    base_vec[i] *= factor
        actuator.kp_scale[env_ids] = kp
        actuator.friction_scale[env_ids] = draw(friction_range)
        if not getattr(actuator, "_logged_kp_base", False):
            actuator._logged_kp_base = True
            nom = {name: round(actuator._base_kp * f, 1) for name, f in zip(actuator._target_names, base_vec)}
            print(f"[PerJointDR] nominal_kp={nom} kp_range={kp_range} friction_range={friction_range}")


def _set_lowpass_action(cfg):
    act = cfg.actions["joint_pos"]
    kw = {f.name: getattr(act, f.name) for f in fields(act) if f.init}
    kw.update(gain_range=(0.9, 1.1), head_alpha=LOWPASS_HEAD, legs_alpha=LOWPASS_LEGS)
    cfg.actions["joint_pos"] = Hl2915JointPositionActionCfg(**kw)


def hl2915_d0_2a_actuator() -> Hl2915D02AActuatorCfg:
    return Hl2915D02AActuatorCfg(
        json_path=str(PARAMS_D0),
        target_names_expr=(r"^(?!passive_).*",),
        kp_fw=10.0,
        max_current=2.0,
        vin_range=(10.0, 12.8),
        vin_drop_gain_range=(0.0, 0.15),
        vin_min=9.5,
        delay_min_lag=2,
        delay_max_lag=6,
    )


def hd1910_per_joint_actuator() -> Hd1910PerJointBacklashActuatorCfg:
    return Hd1910PerJointBacklashActuatorCfg(
        json_path=str(HD1910_PARAMS),
        target_names_expr=(
            "left_hip_yaw", "left_hip_roll", "left_hip_pitch", "left_knee", "left_ankle",
            "neck_pitch", "head_pitch", "head_yaw", "head_roll",
            "right_hip_yaw", "right_hip_roll", "right_hip_pitch", "right_knee", "right_ankle",
        ),
        kp_fw=5.0,
        vin_range=(7.4, 8.0),
        vin_drop_gain_range=(0.0, 0.2),
        vin_min=7.0,
        delay_min_lag=3,
        delay_max_lag=6,
    )


def apply_hl2915_d0_2a(cfg, kp_range=(0.75, 1.25)):
    robot = cfg.scene.entities["robot"]
    robot.articulation = replace(robot.articulation, actuators=(hl2915_d0_2a_actuator(),))
    cfg.events.pop("randomize_joint_friction", None)
    cfg.events["randomize_joint_actuators"] = EventTermCfg(
        func=randomize_per_joint_kp_friction,
        mode="reset",
        params={
            "kp_base": {r"^(neck_pitch|head_.*)$": 0.6},
            "kp_range": kp_range,
            "friction_range": (0.5, 1.5),
        },
    )
    _set_lowpass_action(cfg)
    return cfg


def make_roulade_cfg(play: bool):
    cfg = load_env_cfg(ROULADE_PARENT, play=play)
    return apply_hl2915_d0_2a(cfg)


def make_clothpick_cfg(play: bool):
    cfg = load_env_cfg(CLOTHPICK_PARENT, play=play)
    cfg = apply_hl2915_d0_2a(cfg)
    near = cfg.rewards.get("mouth_floor_near")
    if near is not None:
        near.weight = 5.0
        near.params["target_height"] = 0.003
        near.params["std"] = 0.012
    impact = cfg.rewards.get("head_impact_penalty")
    if impact is not None:
        impact.params["threshold"] = 2.5
    return cfg


def make_standup_cfg(play: bool):
    cfg = load_env_cfg(STANDUP_PARENT, play=play)
    _mass920(cfg)
    # Real HL-2915 under heavy get-up load drops to ~0.4x bench stiffness (reproduced 7498's
    # supine/side 4/5 failure at P10/6 in BAM sim on 2026-12-04). Train down to 0.35x and
    # smooth-floor friction 0.25 while preserving 7498's foot-head clearance reward.
    cfg = apply_hl2915_d0_2a(cfg, kp_range=(0.35, 1.15))
    fric_ev = cfg.events.get("foot_friction")
    if fric_ev is not None:
        fric_ev.params["ranges"] = (0.25, 1.3)
    return cfg


def make_hd1910_standup_cfg(play: bool):
    cfg = load_env_cfg(HD1910_STANDUP_PARENT, play=play)
    robot = cfg.scene.entities["robot"]
    robot.articulation = replace(robot.articulation, actuators=(hd1910_per_joint_actuator(),))
    cfg.events.pop("randomize_joint_friction", None)
    # Match HD-1910's real P5/8/10 D0 profile:
    #   knees & neck_pitch = P10 (2.0x of kp_fw=5)
    #   hips, ankles & head_pitch = P8 (1.6x of kp_fw=5)
    #   head_yaw & head_roll = P5 (1.0x of kp_fw=5)
    # Plus heavy-load soft-stiffness DR (0.55..1.15) & smooth-floor friction (0.25..1.3).
    cfg.events["randomize_joint_actuators"] = EventTermCfg(
        func=randomize_per_joint_kp_friction,
        mode="reset",
        params={
            "kp_base": {
                r"^(left_knee|right_knee|neck_pitch)$": 2.0,
                r"^((left|right)_(hip_yaw|hip_roll|hip_pitch|ankle)|head_pitch)$": 1.6,
            },
            "kp_range": (0.55, 1.15),
            "friction_range": (0.7, 1.4),
        },
    )
    _set_lowpass_action(cfg)
    fric_ev = cfg.events.get("foot_friction")
    if fric_ev is not None:
        fric_ev.params["ranges"] = (0.25, 1.3)
    # Strengthen foot-head clearance slightly and bias supine/side spawns where 13995 struggled.
    clr = cfg.rewards.get("foot_head_clearance")
    if clr is not None:
        clr.weight = -12.0
    mix = dict(standing_prob=0.1, sitting_prob=0.1, face_down_prob=0.3, face_up_prob=0.5)
    cfg.events["set_ground_state"].params.update(mix)
    cfg.curriculum["ground_state_mix"].params["param_stages"] = [dict(step=0, params=mix)]
    return cfg


def register():
    register_mjlab_task(
        task_id=ROULADE_TASK,
        env_cfg=make_roulade_cfg(False),
        play_env_cfg=make_roulade_cfg(True),
        rl_cfg=load_rl_cfg(ROULADE_PARENT),
        runner_cls=load_runner_cls(ROULADE_PARENT),
    )
    register_mjlab_task(
        task_id=CLOTHPICK_TASK,
        env_cfg=make_clothpick_cfg(False),
        play_env_cfg=make_clothpick_cfg(True),
        rl_cfg=load_rl_cfg(CLOTHPICK_PARENT),
        runner_cls=load_runner_cls(CLOTHPICK_PARENT),
    )
    register_mjlab_task(
        task_id=STANDUP_TASK,
        env_cfg=make_standup_cfg(False),
        play_env_cfg=make_standup_cfg(True),
        rl_cfg=load_rl_cfg(STANDUP_PARENT),
        runner_cls=load_runner_cls(STANDUP_PARENT),
    )
    register_mjlab_task(
        task_id=HD1910_STANDUP_TASK,
        env_cfg=make_hd1910_standup_cfg(False),
        play_env_cfg=make_hd1910_standup_cfg(True),
        rl_cfg=load_rl_cfg(HD1910_STANDUP_PARENT),
        runner_cls=load_runner_cls(HD1910_STANDUP_PARENT),
    )
