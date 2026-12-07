"""Fine-tune 7997 to brake before the first close-to-floor tissue pickup."""

from dataclasses import fields

import torch
from mjlab.managers import RewardTermCfg
from mjlab.managers.scene_entity_config import SceneEntityCfg
from mjlab.tasks.registry import (
    load_env_cfg,
    load_rl_cfg,
    load_runner_cls,
    register_mjlab_task,
)
from mjlab_microduck.tasks import mdp

from .hl2915_d0_skills import CLOTHPICK_TASK
from .roulade_from_rest import LimitedActionCfg

TASK = "Mjlab-HL2915-D0-2A-TissuePick-SoftApproach-MicroDuck"


def downward_overspeed(env, asset_cfg):
    body = env.scene[asset_cfg.name].data
    sid = asset_cfg.site_ids[0]
    z = body.site_pos_w[:, sid, 2]
    downward = -body.site_lin_vel_w[:, sid, 2]
    # 0.06 m/s at the paper, 0.15 m/s at 3 cm; start braking above this band.
    speed_budget = 0.06 + 3.0 * z.clamp_min(0)
    approach = ((0.09 - z) / 0.03).clamp(0, 1)
    return approach * (
        (downward - speed_budget).clamp_min(0) / 0.20
    ).square().clamp_max(30)


def at_paper_when_closing(env, asset_cfg):
    body = env.scene[asset_cfg.name].data
    sid = asset_cfg.site_ids[0]
    z = body.site_pos_w[:, sid, 2]
    vz = body.site_lin_vel_w[:, sid, 2]
    phase = mdp._gp_phase(env, "twist")
    # robotd closes the jaw from phase 0.43 to 0.50. Keep the tip at the
    # paper while it closes; a quick brush on the way down earns little.
    return ((phase >= 0.43) & (phase <= 0.50)) * torch.exp(
        -((z - 0.003) / 0.006).square() - (vz / 0.09).square()
    )


def make(play):
    cfg = load_env_cfg(CLOTHPICK_TASK, play=play)
    old = cfg.actions["joint_pos"]
    cfg.actions["joint_pos"] = LimitedActionCfg(
        **{f.name: getattr(old, f.name) for f in fields(old) if f.init}
    )
    tip = SceneEntityCfg("robot", site_names=["mouth_tip"])
    cfg.rewards["tip_overspeed"] = RewardTermCfg(
        func=downward_overspeed, weight=-18.0, params={"asset_cfg": tip}
    )
    cfg.rewards["close_on_paper"] = RewardTermCfg(
        func=at_paper_when_closing, weight=16.0, params={"asset_cfg": tip}
    )
    cfg.events["sample_mouth_payload"].params.update(min_kg=0.0005, max_kg=0.002)
    cfg.commands["twist"].randomize_phase = False
    return cfg


def register():
    register_mjlab_task(
        task_id=TASK,
        env_cfg=make(False),
        play_env_cfg=make(True),
        rl_cfg=load_rl_cfg(CLOTHPICK_TASK),
        runner_cls=load_runner_cls(CLOTHPICK_TASK),
    )
