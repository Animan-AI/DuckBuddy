"""HL-2915: roll from rest using the feet before loading the head, then settle."""

import math

import torch
from mjlab.managers import RewardTermCfg
from mjlab.tasks.registry import load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks import mdp

from .hl2915_d0_skills import randomize_per_joint_kp_friction
from .roulade_from_rest import TASK as PARENT, make as from_rest
from .hl2915_pack import edit as fit_pack

TASK = "Mjlab-HL2915-D0-2A-Roulade-LegDrive-MicroDuck"


def loaded_head(env, env_ids, **params):
    (motor,) = env.scene["robot"].actuators
    ids = torch.arange(env.num_envs, device=env.device) if env_ids is None else env_ids
    randomize_per_joint_kp_friction(env, ids, **params)
    # The registers stay P10/P6. Cover nominal tracking and the field-like
    # case in which head pitch carries load at half the already weak gain.
    mix = torch.rand(len(ids), device=env.device)
    whole = torch.rand_like(mix) * 0.55 + 0.45
    whole = torch.where(mix < 0.22, 1.0, torch.where(mix < 0.47, 0.5, whole))
    head = torch.rand_like(mix) * 0.55 + 0.45
    head = torch.where(mix < 0.22, 1.0, torch.where(mix < 0.47, 0.5, head))
    kp = motor.kp_scale[ids] * whole[:, None]
    kp[:, motor._target_names.index("head_pitch")] *= head
    motor.kp_scale[ids] = kp


class LegDrive:
    """Credit powered launch and early tuck only while making new forward progress."""

    def __init__(self, cfg, env):
        robot = env.scene["robot"]
        self.legs = [
            i
            for i, n in enumerate(robot.joint_names)
            if n.startswith(("left_", "right_"))
            and n.endswith(("hip_pitch", "knee", "ankle"))
        ]
        assert len(self.legs) == 6
        self.ankles = [robot.body_names.index(n) for n in ("ankle_left", "ankle_right")]
        self.max_angle = torch.zeros(env.num_envs, device=env.device)
        self.initial_span = torch.zeros_like(self.max_angle)
        self.head_touched = torch.zeros_like(self.max_angle, dtype=torch.bool)

    def reset(self, env_ids=None):
        ids = slice(None) if env_ids is None else env_ids
        self.max_angle[ids] = 0
        self.initial_span[ids] = 0
        self.head_touched[ids] = False

    def __call__(self, env):
        robot = env.scene["robot"]
        data = robot.data
        mdp._update_roulade_accum(env, robot)
        angle, frontier, _ = mdp._roulade_state(env)
        progress = ((frontier - self.max_angle) / (3.0 * env.step_dt)).clamp(0, 1)
        self.max_angle = frontier.clone()
        self.head_touched |= mdp._sensor_any_contact(env, "head_ground_contact")
        grounded = mdp._sensor_any_contact(env, "feet_ground_contact")
        power = (
            (data.qfrc_actuator[:, self.legs] * data.joint_vel[:, self.legs])
            .clamp_min(0)
            .sum(1)
        )
        push = grounded * ~self.head_touched * (power / 1.5).clamp(0, 1)
        span = (
            (data.body_link_pos_w[:, self.ankles] - data.root_link_pos_w[:, None, :])
            .norm(dim=2)
            .mean(1)
        )
        self.initial_span = torch.where(self.initial_span == 0, span, self.initial_span)
        compact = ((self.initial_span - span) / 0.030).clamp(0, 1)
        tuck = (angle > math.radians(20)) * (frontier < math.radians(125)) * compact
        return progress * (push + tuck)


def stuck_on_head(env):
    robot = env.scene["robot"]
    mdp._update_roulade_accum(env, robot)
    angle, frontier, _ = mdp._roulade_state(env)
    in_pivot = (
        (angle > math.radians(95)) & (angle < math.radians(175)) & (frontier < math.pi)
    )
    head = mdp._sensor_any_contact(env, "head_ground_contact")
    slow = (1.0 - robot.data.root_link_ang_vel_b[:, 1] / 1.5).clamp(0, 1)
    return in_pivot * head * slow


def settled_on_feet(env):
    robot = env.scene["robot"]
    mdp._update_roulade_accum(env, robot)
    angle, _, _ = mdp._roulade_state(env)
    single = (
        (angle > math.radians(300))
        & (angle < math.radians(420))
        & env._roulade_head_latch
    )
    feet = mdp._sensor_any_contact(env, "feet_ground_contact")
    head = mdp._sensor_any_contact(env, "head_ground_contact")
    upright = ((-robot.data.projected_gravity_b[:, 2] - 0.85) / 0.13).clamp(0, 1)
    height = robot.data.root_link_pos_w[:, 2] - env.scene.env_origins[:, 2]
    tall = ((height - 0.075) / 0.035).clamp(0, 1)
    quiet = torch.exp(-robot.data.root_link_ang_vel_b.square().sum(1) / 1.2**2)
    return single * feet * ~head * upright * tall * quiet


def make(play):
    cfg = from_rest(play)
    fit_pack("old_face", cfg.scene.entities["robot"])
    cfg.events["randomize_joint_actuators"].func = loaded_head
    cfg.episode_length_s = 2.2
    cfg.rewards["early_leg_drive"] = RewardTermCfg(func=LegDrive, weight=5.0)
    cfg.rewards["stuck_on_head"] = RewardTermCfg(func=stuck_on_head, weight=-8.0)
    cfg.rewards["settled_on_feet"] = RewardTermCfg(func=settled_on_feet, weight=5.0)
    return cfg


def register():
    register_mjlab_task(
        task_id=TASK,
        env_cfg=make(False),
        play_env_cfg=make(True),
        rl_cfg=load_rl_cfg(PARENT),
        runner_cls=load_runner_cls(PARENT),
    )
