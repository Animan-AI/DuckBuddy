"""V2 targeted fine-tunes for HL-2915 roulade + HL-2915/HD-1910 supine stand-up.

1. Mjlab-HL2915-D0-2A-Roulade-LegDrive-V2-MicroDuck (from 13000):
   Adds per-env real head_pitch torque-ceiling DR (0.20..1.47 Nm) matching the real 2 A
   stall threshold (~0.45 Nm) and down to 0.20 Nm, widens foot friction (0.35..1.3),
   and strengthens leg launch + post-roll settled_on_feet stability to eliminate handoff drops.

2. Mjlab-HL2915-D0-2A-StandUp-Limited-MicroDuck (from 9497):
   Enforces exact robotd 14-axis LimitedAction clamps, measured 121 g battery geometry,
   coherent whole-body load-sag DR (0.35..1.10x), and dead-flat supine spawns so the policy
   generates strong push-off inside +-90 deg / +-22 deg instead of relying on clipped targets.

3. Mjlab-HD1910-M6-P5810-StandUp-Limited-MicroDuck (from 13995):
   Preserves 13995's bold leg excursion while enforcing robotd LimitedAction, real P5/8/10,
   coherent load-sag DR down to 0.35x (fixing 15994's 0.50x collapse), moderate clearance (-8.0),
   and dead-flat supine spawns.
"""
from dataclasses import dataclass, fields, replace

import torch
from mjlab.managers import EventTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks import mdp
from mjlab_microduck.tasks.hl2915 import LOWPASS_HEAD, LOWPASS_LEGS
from mjlab_microduck.tasks.microduck_sitstand_env_cfg import SITTING_TARGET_OVERRIDES

from .hl2915_d0_skills import (
    HD1910_STANDUP_TASK,
    STANDUP_TASK,
    Hl2915D02AActuator,
    Hl2915D02AActuatorCfg,
    PARAMS_D0,
    randomize_per_joint_kp_friction,
)
from .roulade_from_rest import LimitedActionCfg
from .roulade_leg_drive import TASK as ROULADE_LEG_DRIVE_TASK, make as make_leg_drive
from .hl2915_pack import edit as fit_pack

ROULADE_V2_TASK = "Mjlab-HL2915-D0-2A-Roulade-LegDrive-V2-MicroDuck"
STANDUP_HL_V2_TASK = "Mjlab-HL2915-D0-2A-StandUp-Limited-MicroDuck"
STANDUP_HD_V2_TASK = "Mjlab-HD1910-M6-P5810-StandUp-Limited-MicroDuck"


class HeadTorqueCapHl2915Actuator(Hl2915D02AActuator):
    """HL-2915 D0 2A actuator with per-env torque cap on head_pitch for real-load stall DR."""

    def initialize(self, mj_model, model, data, device) -> None:
        super().initialize(mj_model, model, data, device)
        self._hp_idx = list(self._target_names).index("head_pitch")
        n = data.qpos.shape[0]
        self.head_pitch_tau_cap = torch.full((n,), 1.47, device=device, dtype=torch.float32)
        print(f"[HeadTorqueCapHl2915Actuator] hp_idx={self._hp_idx} envs={n} default_cap=1.47Nm")

    def compute(self, cmd):
        out = super().compute(cmd)
        cap = self.head_pitch_tau_cap
        out[:, self._hp_idx] = torch.clamp(out[:, self._hp_idx], -cap, cap)
        return out


@dataclass(kw_only=True)
class HeadTorqueCapHl2915ActuatorCfg(Hl2915D02AActuatorCfg):
    def build(self, entity, target_ids, target_names) -> HeadTorqueCapHl2915Actuator:
        return HeadTorqueCapHl2915Actuator(self, entity, target_ids, target_names)


def head_torque_cap_actuator() -> HeadTorqueCapHl2915ActuatorCfg:
    return HeadTorqueCapHl2915ActuatorCfg(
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


def loaded_head_and_torque(env, env_ids, **params):
    """Jointly randomize coherent whole-body kp, head_pitch kp, and head_pitch hard torque cap."""
    (motor,) = env.scene["robot"].actuators
    ids = torch.arange(env.num_envs, device=env.device) if env_ids is None else env_ids
    randomize_per_joint_kp_friction(env, ids, **params)
    n = len(ids)
    mix = torch.rand(n, device=env.device)
    whole = torch.rand(n, device=env.device) * 0.55 + 0.45
    whole = torch.where(mix < 0.22, 1.0, torch.where(mix < 0.50, 0.5, whole))
    head = torch.rand(n, device=env.device) * 0.55 + 0.45
    head = torch.where(mix < 0.22, 1.0, torch.where(mix < 0.50, 0.5, head))
    kp = motor.kp_scale[ids] * whole[:, None]
    kp[:, motor._target_names.index("head_pitch")] *= head
    motor.kp_scale[ids] = kp

    if hasattr(motor, "head_pitch_tau_cap"):
        tmix = torch.rand(n, device=env.device)
        low_cap = torch.rand(n, device=env.device) * 0.35 + 0.20   # 0.20..0.55 Nm (covers real stall!)
        mid_cap = torch.rand(n, device=env.device) * 0.65 + 0.55   # 0.55..1.20 Nm
        cap = torch.where(tmix < 0.25, 1.47, torch.where(tmix < 0.70, low_cap, mid_cap))
        motor.head_pitch_tau_cap[ids] = cap
        if not getattr(motor, "_logged_tau_cap", False):
            motor._logged_tau_cap = True
            print(
                f"[HeadTorqueDR] cap_min={float(cap.min()):.2f}Nm "
                f"cap_med={float(cap.median()):.2f}Nm cap_max={float(cap.max()):.2f}Nm"
            )


def coherent_load_sag(env, env_ids, kp_range, friction_range, kp_base=None, asset_cfg=SceneEntityCfg("robot")):
    """Coherent whole-body load sag (0.35..1.10x) + mild per-joint jitter on top of real nominal P."""
    ids = torch.arange(env.num_envs, device=env.device) if env_ids is None else env_ids
    # Draw base nominal gains with mild +-12% per-joint jitter first
    randomize_per_joint_kp_friction(env, ids, kp_range=(0.88, 1.12), friction_range=friction_range, kp_base=kp_base, asset_cfg=asset_cfg)
    (motor,) = env.scene[asset_cfg.name].actuators
    n = len(ids)
    lo, hi = kp_range
    mix = torch.rand(n, device=env.device)
    uni = torch.rand(n, device=env.device) * (hi - lo) + lo
    hard = torch.rand(n, device=env.device) * 0.17 + 0.35  # 0.35..0.52 heavy coherent sag
    whole = torch.where(mix < 0.20, 1.0, torch.where(mix < 0.55, hard, uni))
    motor.kp_scale[ids] = motor.kp_scale[ids] * whole[:, None]
    if not getattr(motor, "_logged_coherent_sag", False):
        motor._logged_coherent_sag = True
        print(
            f"[CoherentLoadSag] whole_min={float(whole.min()):.2f} "
            f"whole_med={float(whole.median()):.2f} whole_max={float(whole.max()):.2f}"
        )


def supine_heavy_ground_state(env, env_ids, asset_cfg=mdp._DEFAULT_ASSET_CFG, **params):
    """65% supine/side (half dead-flat back with roll<=5 deg & folded/home legs), 25% prone, 10% sit/stand."""
    if env_ids is None:
        env_ids = torch.arange(env.num_envs, device=env.device)
    if len(env_ids) == 0:
        return
    u = torch.rand(len(env_ids), device=env.device)
    flat_sup = env_ids[u < 0.35]
    roll_sup = env_ids[(u >= 0.35) & (u < 0.65)]
    other = env_ids[u >= 0.65]

    if len(flat_sup):
        p = dict(params)
        p.update(
            standing_prob=0.0, sitting_prob=0.0, face_down_prob=0.0, face_up_prob=1.0,
            face_up_roll_max=0.085, prone_z_min=0.065, prone_z_max=0.085,
        )
        mdp.set_random_ground_state(env, flat_sup, asset_cfg=asset_cfg, **p)
        folded = flat_sup[torch.rand(len(flat_sup), device=env.device) < 0.5]
        if len(folded):
            servo_ids = mdp._servo_joint_ids(env, env.scene["robot"])
            for j, angle in SITTING_TARGET_OVERRIDES.items():
                col = 7 + servo_ids[j]
                env.sim.data.qpos[folded, col] = 0.5 * (env.sim.data.qpos[folded, col] + angle)
        env.sim.data.qvel[flat_sup, :] = 0.0

    if len(roll_sup):
        p = dict(params)
        p.update(
            standing_prob=0.0, sitting_prob=0.0, face_down_prob=0.0, face_up_prob=1.0,
            face_up_roll_max=1.57,
        )
        mdp.set_random_ground_state(env, roll_sup, asset_cfg=asset_cfg, **p)

    if len(other):
        p = dict(params)
        p.update(standing_prob=0.14, sitting_prob=0.14, face_down_prob=0.72, face_up_prob=0.0)
        mdp.set_random_ground_state(env, other, asset_cfg=asset_cfg, **p)


def _apply_limited_action(cfg, gain_range=(0.9, 1.1)):
    old = cfg.actions["joint_pos"]
    kw = {f.name: getattr(old, f.name) for f in fields(old) if f.init}
    kw.update(gain_range=gain_range, head_alpha=LOWPASS_HEAD, legs_alpha=LOWPASS_LEGS)
    cfg.actions["joint_pos"] = LimitedActionCfg(**kw)


def make_roulade_v2(play: bool):
    cfg = make_leg_drive(play)
    robot = cfg.scene.entities["robot"]
    robot.articulation = replace(robot.articulation, actuators=(head_torque_cap_actuator(),))
    cfg.events["randomize_joint_actuators"].func = loaded_head_and_torque
    fric_ev = cfg.events.get("foot_friction")
    if fric_ev is not None:
        fric_ev.params["ranges"] = (0.35, 1.3)
    cfg.rewards["early_leg_drive"].weight = 6.5
    cfg.rewards["stuck_on_head"].weight = -10.0
    cfg.rewards["settled_on_feet"].weight = 8.5
    return cfg


def make_standup_hl_v2(play: bool):
    cfg = load_env_cfg(STANDUP_TASK, play=play)
    fit_pack("old_face", cfg.scene.entities["robot"])
    _apply_limited_action(cfg, gain_range=(0.9, 1.1))
    cfg.events["randomize_joint_actuators"].func = coherent_load_sag
    cfg.events["randomize_joint_actuators"].params["kp_range"] = (0.35, 1.10)
    cfg.events["set_ground_state"].func = supine_heavy_ground_state
    cfg.curriculum.pop("ground_state_mix", None)
    return cfg


def make_standup_hd_v2(play: bool):
    cfg = load_env_cfg(HD1910_STANDUP_TASK, play=play)
    _apply_limited_action(cfg, gain_range=(0.9, 1.1))
    cfg.events["randomize_joint_actuators"].func = coherent_load_sag
    cfg.events["randomize_joint_actuators"].params["kp_range"] = (0.35, 1.10)
    clr = cfg.rewards.get("foot_head_clearance")
    if clr is not None:
        clr.weight = -8.0
    cfg.events["set_ground_state"].func = supine_heavy_ground_state
    cfg.curriculum.pop("ground_state_mix", None)
    return cfg


def register():
    register_mjlab_task(
        task_id=ROULADE_V2_TASK,
        env_cfg=make_roulade_v2(False),
        play_env_cfg=make_roulade_v2(True),
        rl_cfg=load_rl_cfg(ROULADE_LEG_DRIVE_TASK),
        runner_cls=load_runner_cls(ROULADE_LEG_DRIVE_TASK),
    )
    register_mjlab_task(
        task_id=STANDUP_HL_V2_TASK,
        env_cfg=make_standup_hl_v2(False),
        play_env_cfg=make_standup_hl_v2(True),
        rl_cfg=load_rl_cfg(STANDUP_TASK),
        runner_cls=load_runner_cls(STANDUP_TASK),
    )
    register_mjlab_task(
        task_id=STANDUP_HD_V2_TASK,
        env_cfg=make_standup_hd_v2(False),
        play_env_cfg=make_standup_hd_v2(True),
        rl_cfg=load_rl_cfg(HD1910_STANDUP_TASK),
        runner_cls=load_runner_cls(HD1910_STANDUP_TASK),
    )
