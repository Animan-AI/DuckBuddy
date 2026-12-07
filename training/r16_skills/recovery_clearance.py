"""Recovery fine-tunes for HD-1910 (2S) and HL-2915 (3S). Keep normal head/floor support."""
from dataclasses import dataclass, replace

import mujoco as mj
import torch
from mjlab.managers import RewardTermCfg
from mjlab.sensor import ContactMatch, ContactSensorCfg
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks import mdp
from mjlab_microduck.tasks.microduck_sitstand_env_cfg import SITTING_TARGET_OVERRIDES

PARENTS = {"hd1910": "Mjlab-HD1910-M6-standup-MicroDuck",
           "hl2915": "Mjlab-StandUp-Flat-Backlash-HL2915-MicroDuck"}
FEET = ("left_foot_collision", "right_foot_collision")
SHELL = ("jaw", "bottom_head_shell", "top_head_shell")
CUTOFF = .025


def task(chassis):
    return f"Mjlab-{chassis}-StandUp-FootClearance-MicroDuck"


@dataclass
class FootHeadSensors:
    def edit_spec(self, spec):
        # Apply after the parent's name-based collision filters, preserving the collision
        # flags and contact dimensions of the formerly unnamed head meshes.
        for mesh in SHELL:
            geom, = [g for g in spec.geoms if g.meshname == mesh and g.group == 3]
            geom.name = f"recovery_{mesh}"
        for foot in FEET:
            for mesh in SHELL:
                spec.add_sensor(name=f"{foot}_to_{mesh}", type=mj.mjtSensor.mjSENS_GEOMDIST,
                                objtype=mj.mjtObj.mjOBJ_GEOM, objname=foot,
                                reftype=mj.mjtObj.mjOBJ_GEOM, refname=f"recovery_{mesh}", cutoff=CUTOFF)


def gaps(env):
    slots = getattr(env, "_foot_head_distance_slots", None)
    if slots is None:
        slots = [int(env.sim.mj_model.sensor(f"robot/{f}_to_{h}").adr[0]) for f in FEET for h in SHELL]
        env._foot_head_distance_slots = slots
    return env.sim.data.sensordata[:, slots]


def contact_force(env):
    return env.scene["feet_against_head"].data.force_history.norm(dim=-1).amax(dim=(1, 2))


def foot_head_cost(env, clearance):
    # Penalize intrusion into a small clearance band and weight hard impacts more.
    closest = gaps(env).amin(dim=1)
    proximity = ((clearance - closest) / clearance).clamp(0., 2.)
    return proximity + (contact_force(env) / 8.).clamp(0., 3.)


def recovery_reset(env, env_ids, asset_cfg=mdp._DEFAULT_ASSET_CFG, **params):
    """Include the bent legs left by a fall as well as the nominal straight-leg starts."""
    mdp.set_random_ground_state(env, env_ids, asset_cfg=asset_cfg, **params)
    if env_ids is None:
        return
    qpos = env.sim.data.qpos
    upright_z = 1 - 2 * qpos[env_ids, 4:6].square().sum(1)
    ids = env_ids[(upright_z.abs() < .5) & (torch.rand(len(env_ids), device=env.device) < .5)]
    ratio = torch.empty(len(ids), device=env.device).uniform_(.25, .75)
    servo_ids = mdp._servo_joint_ids(env, env.scene[asset_cfg.name])
    for joint, target in SITTING_TARGET_OVERRIDES.items():
        col = 7 + servo_ids[joint]
        qpos[ids, col] += ratio * (target - qpos[ids, col])


def make(chassis, play):
    cfg = load_env_cfg(PARENTS[chassis], play=play)
    r = cfg.scene.entities["robot"]
    cfg.scene.entities["robot"] = replace(r, collisions=(*r.collisions, FootHeadSensors()))
    cfg.scene.sensors = (*cfg.scene.sensors, ContactSensorCfg(
        name="feet_against_head", primary=ContactMatch(mode="geom", pattern=FEET, entity="robot"),
        secondary=ContactMatch(mode="body", pattern="jaw_soft", entity="robot"),
        fields=("found", "force"), reduce="maxforce", history_length=cfg.decimation))
    cfg.rewards["foot_head_clearance"] = RewardTermCfg(func=foot_head_cost, weight=-8., params={"clearance": .015})
    # A resumed runner starts its environment curriculum at step zero.
    mix = dict(standing_prob=.1, sitting_prob=.1, face_down_prob=.4, face_up_prob=.4)
    cfg.events["set_ground_state"].func = recovery_reset
    cfg.events["set_ground_state"].params.update(mix)
    cfg.curriculum["ground_state_mix"].params["param_stages"] = [dict(step=0, params=mix)]
    return cfg


def register():
    for chassis, parent in PARENTS.items():
        register_mjlab_task(task_id=task(chassis), env_cfg=make(chassis, False), play_env_cfg=make(chassis, True),
                            rl_cfg=load_rl_cfg(parent), runner_cls=load_runner_cls(parent))
