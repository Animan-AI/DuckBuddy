"""Soft approach plus jaw/paper contacts and retained paper height in the training world."""

import math
from dataclasses import dataclass, fields
from functools import partial

import mujoco
import torch
from mjlab.entity import EntityCfg
from mjlab.managers import EventTermCfg, RewardTermCfg
from mjlab.sensor import ContactMatch, ContactSensorCfg
from mjlab.utils.spec_config import CollisionCfg
from mjlab.tasks.registry import load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks import mdp

from .roulade_from_rest import LimitedAction, LimitedActionCfg
from .tissue_pick import TASK as PARENT, make as soft_approach

TASK = "Mjlab-HL2915-D0-2A-TissuePick-Contact-MicroDuck"


def with_jaw(make_robot):
    spec = make_robot()
    tip = spec.site("mouth_tip")
    frame = spec.body("jaw_soft").add_body(name="beak_pads", pos=tip.pos, quat=tip.quat)
    surface = dict(
        type=mujoco.mjtGeom.mjGEOM_ELLIPSOID,
        size=[0.006, 0.009, 0.0015],
        mass=0.0005,
        friction=[0.8, 0.003, 0.0001],
        contype=4,
        conaffinity=3,
    )
    frame.add_geom(name="grasp_upper", pos=[-0.006, 0, 0.0015], **surface)
    jaw = frame.add_body(name="lower_gripper", pos=[-0.025, 0, 0])
    jaw.add_joint(
        name="passive_tissue_jaw",
        axis=[0, 1, 0],
        limited=True,
        range=[-0.10, 0.55],
        armature=0.00008,
        damping=0.002,
    )
    jaw.add_geom(name="grasp_lower", pos=[0.019, 0, -0.0015], **surface)
    return spec


def sheet_spec():
    return mujoco.MjSpec.from_string("""
    <mujoco><worldbody><body name="sheet"><freejoint/>
      <geom name="paper_face" type="box" size=".014 .01 .00025" mass=".00075"
        contype="2" conaffinity="5" friction=".8 .003 .0001"/>
      <body name="corner" pos="-.014 0 0" euler="0 45 0">
        <joint name="crease" axis="0 1 0" stiffness=".0006" damping=".000006" range="-67 67"/>
        <geom name="paper_edge" pos="-.004 0 0" type="box" size=".004 .009 .00022"
          mass=".00015" contype="2" conaffinity="5" friction=".8 .003 .0001"/>
        <site name="bite_corner" pos="-.007 0 0" size=".0002"/>
      </body></body></worldbody></mujoco>""")


def place_sheet(env, env_ids):
    robot = env.scene["robot"]
    root = env.sim.data.qpos[env_ids][:, robot.indexing.free_joint_q_adr.long()]
    w, x, y, z = root[:, 3:7].unbind(1)
    yaw = torch.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))
    c, s = torch.cos(yaw), torch.sin(yaw)
    pose = torch.zeros(len(env_ids), 7, device=env.device)
    # The reference bite is 94 mm forward and 29 mm left of the initial trunk.
    # Place the free corner there, with a 3 mm placement variation per axis.
    dx = 0.112 + torch.empty_like(c).uniform_(-0.003, 0.003)
    dy = 0.029 + torch.empty_like(c).uniform_(-0.003, 0.003)
    pose[:, 0] = root[:, 0] + dx * c - dy * s
    pose[:, 1] = root[:, 1] + dx * s + dy * c
    pose[:, 2] = env.scene.env_origins[env_ids, 2] + 0.0005
    pose[:, 3], pose[:, 6] = torch.cos(yaw / 2), torch.sin(yaw / 2)
    paper = env.scene["paper"]
    paper.write_root_link_pose_to_sim(pose, env_ids)
    paper.write_root_link_velocity_to_sim(
        torch.zeros(len(env_ids), 6, device=env.device), env_ids
    )
    zero = torch.zeros(len(env_ids), 1, device=env.device)
    paper.write_joint_state_to_sim(zero, zero, env_ids=env_ids)


class JawAction(LimitedAction):
    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        self.robot_env = env
        self.jaw_i = self._entity.joint_names.index("passive_tissue_jaw")
        self.jaw_dof = self._entity.indexing.joint_v_adr[self.jaw_i]
        for name in ("grasp_upper", "grasp_lower"):
            geom = env.sim.mj_model.geom("robot/" + name)
            assert int(geom.contype[0]) == 4 and int(geom.conaffinity[0]) & 2

    def process_actions(self, actions):
        super().process_actions(actions)
        phase = mdp._gp_phase(self.robot_env, "twist")
        u = torch.minimum(phase / 0.14, (0.50 - phase) / 0.07).clamp(0, 1)
        self.jaw_goal = math.radians(-5) + math.radians(35) * u.square() * (3 - 2 * u)

    def apply_actions(self):
        super().apply_actions()
        q = self._entity.data.joint_pos[:, self.jaw_i]
        dq = self._entity.data.joint_vel[:, self.jaw_i]
        self.robot_env.sim.data.qfrc_applied[:, self.jaw_dof] = (
            0.35 * (self.jaw_goal - q) - 0.006 * dq
        ).clamp(-0.06, 0.06)


@dataclass(kw_only=True)
class JawActionCfg(LimitedActionCfg):
    def build(self, env):
        return JawAction(self, env)


def pinch_and_carry(env):
    both = env.scene["upper_paper"].data.found.reshape(env.num_envs, -1).any(
        1
    ) & env.scene["lower_paper"].data.found.reshape(env.num_envs, -1).any(1)
    z = env.scene["paper"].data.root_link_pos_w[:, 2] - env.scene.env_origins[:, 2]
    phase = mdp._gp_phase(env, "twist")
    upright = (-env.scene["robot"].data.projected_gravity_b[:, 2]).clamp(0, 1)
    return both * (phase >= 0.43) * (1 + 8 * (z / 0.05).clamp(0, 1) * upright)


def aim_at_edge(env):
    r = env.scene["robot"]
    p = env.scene["paper"]
    tip = r.data.site_pos_w[:, r.site_names.index("mouth_tip")]
    edge = p.data.site_pos_w[:, p.site_names.index("bite_corner")]
    phase = mdp._gp_phase(env, "twist")
    distance = (tip - edge).square().sum(-1)
    return (phase >= 0.24) * (phase <= 0.50) * torch.exp(-distance / 0.013**2)


def make(play):
    cfg = soft_approach(play)
    robot = cfg.scene.entities["robot"]
    robot.spec_fn = partial(with_jaw, robot.spec_fn)
    # The inherited collision editor disables all geoms outside *_collision.
    # Re-enable the two soft pads after that editor has run.
    robot.collisions += (
        CollisionCfg(
            geom_names_expr=("grasp_upper", "grasp_lower"),
            contype=4,
            conaffinity=3,
            disable_other_geoms=False,
            friction=(0.8, 0.003, 0.0001),
        ),
    )
    cfg.scene.entities["paper"] = EntityCfg(spec_fn=sheet_spec)
    cfg.events["place_sheet"] = EventTermCfg(func=place_sheet, mode="reset")
    cfg.events.pop("sample_mouth_payload", None)
    for k in list(cfg.rewards):
        if "payload" in k:
            del cfg.rewards[k]
    action = cfg.actions["joint_pos"]
    cfg.actions["joint_pos"] = JawActionCfg(
        **{f.name: getattr(action, f.name) for f in fields(action) if f.init}
    )
    for side in ("upper", "lower"):
        sensor = ContactSensorCfg(
            name=f"{side}_paper",
            primary=ContactMatch(mode="geom", pattern=f"grasp_{side}", entity="robot"),
            secondary=ContactMatch(mode="subtree", pattern="sheet", entity="paper"),
            fields=("found",),
            reduce="none",
            num_slots=2,
        )
        cfg.scene.sensors += (sensor,)
    cfg.rewards["aim_at_paper_edge"] = RewardTermCfg(func=aim_at_edge, weight=8.0)
    cfg.rewards["pinch_and_carry"] = RewardTermCfg(func=pinch_and_carry, weight=12.0)
    # One physical paper pickup per reset.
    cfg.episode_length_s = 4.0
    return cfg


def register():
    register_mjlab_task(
        task_id=TASK,
        env_cfg=make(False),
        play_env_cfg=make(True),
        rl_cfg=load_rl_cfg(PARENT),
        runner_cls=load_runner_cls(PARENT),
    )
