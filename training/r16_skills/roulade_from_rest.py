"""HL-2915's 1.3 s forward roll from rest, with robotd's post-filter joint limits."""
from dataclasses import dataclass, fields

import torch
from mjlab.tasks.registry import load_env_cfg, load_rl_cfg, load_runner_cls, register_mjlab_task
from mjlab_microduck.tasks import mdp
from mjlab_microduck.tasks.hl2915 import Hl2915JointPositionAction, Hl2915JointPositionActionCfg
from .hl2915_d0_skills import ROULADE_TASK, randomize_per_joint_kp_friction

TASK = "Mjlab-HL2915-D0-2A-Roulade-Limited-FromRest-MicroDuck"
# duck-control/src/model.rs JOINT_LIMITS, in degrees. The mouth has no policy output.
LIMITS = {
    "left_hip_yaw": (-25, 30), "right_hip_yaw": (-30, 25),
    "left_hip_roll": (-22, 22), "right_hip_roll": (-22, 22),
    "left_hip_pitch": (-90, 90), "right_hip_pitch": (-90, 90),
    "left_knee": (-90, 90), "right_knee": (-90, 90),
    "left_ankle": (-90, 90), "right_ankle": (-90, 90),
    "neck_pitch": (-90, 60), "head_pitch": (-90, 90), "head_yaw": (-170, 170), "head_roll": (-25, 25),
}


class LimitedAction(Hl2915JointPositionAction):
    def __init__(self, cfg, env):
        super().__init__(cfg, env)
        assert set(self._target_names) == LIMITS.keys()
        self.lower, self.upper = torch.deg2rad(torch.tensor(
            [LIMITS[n] for n in self._target_names], device=self.device, dtype=torch.float32)).T

    def process_actions(self, actions):
        super().process_actions(actions)
        self._processed_actions = self._processed_actions.clamp(self.lower, self.upper)


@dataclass(kw_only=True)
class LimitedActionCfg(Hl2915JointPositionActionCfg):
    def build(self, env):
        return LimitedAction(self, env)


def standing_start(env, env_ids, **params):
    mdp.reset_roulade_state(env, env_ids, **params)
    env.sim.data.qvel[env_ids, :] = 0.


def loaded_actuators(env, env_ids, kp_range, friction_range, kp_base):
    # The physical registers stay P10/P6. Sample coherent weaker tracking across the
    # robot, including the half-strength sensitivity case observed in the field replay.
    randomize_per_joint_kp_friction(env, env_ids, kp_range, friction_range, kp_base)
    motor, = env.scene["robot"].actuators
    ids = slice(None) if env_ids is None else env_ids
    scale = motor.kp_scale[ids]
    strength = torch.empty((len(scale),1), device=env.device).uniform_(.45, 1.10).clamp_max(1.)
    motor.kp_scale[ids] = scale * strength


def make(play):
    cfg = load_env_cfg(ROULADE_TASK, play=play)
    old = cfg.actions["joint_pos"]
    values = {f.name: getattr(old, f.name) for f in fields(old) if f.init}
    cfg.actions["joint_pos"] = LimitedActionCfg(**(values | {"gain_range": (1.,1.)}))
    cfg.curriculum.pop("roulade_spawn_mix", None)
    event = cfg.events["set_roulade_state"]
    event.func = standing_start
    event.params.update(standing_prob=1., midroll_prob=0., forward_vel_range=(0.,0.), midroll_omega_range=(0.,0.))
    cfg.events.pop("push_robot", None)
    cfg.events["randomize_joint_actuators"].func = loaded_actuators
    cfg.events["randomize_joint_actuators"].params["kp_range"] = (1.,1.)
    cfg.episode_length_s = 1.3
    return cfg


def register():
    register_mjlab_task(task_id=TASK, env_cfg=make(False), play_env_cfg=make(True),
                        rl_cfg=load_rl_cfg(ROULADE_TASK), runner_cls=load_runner_cls(ROULADE_TASK))
