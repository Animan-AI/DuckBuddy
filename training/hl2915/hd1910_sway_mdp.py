"""Source fragment installed into microduck_rl/tasks/mdp.py for the lateral-transfer trial.

Only the lateral component is windowed while commanded to translate. Forward and
vertical errors, and all zero-translation behavior, retain the stock reward.
"""
import torch
from mjlab.managers.scene_entity_config import SceneEntityCfg


class lateral_window_velocity_tracking:
    """Permit zero-mean lateral sway without forgiving sustained lateral drift.

    A 0.5 s boxcar approximates the measured full left-right stride. It is not a
    phase detector. Standing and turn-in-place still use instantaneous errors.
    History is cleared per environment on resets and translation-state changes.
    """

    def __init__(self, cfg, env):
        self._n = max(1, int(round(cfg.params.get("window_s", 0.5) / env.step_dt)))
        self._errors = torch.zeros(env.num_envs, self._n, device=env.device)
        self._count = torch.zeros(env.num_envs, dtype=torch.long, device=env.device)
        self._walking = torch.zeros(env.num_envs, dtype=torch.bool, device=env.device)
        self._i = 0

    def __call__(self, env, std, command_name, window_s=0.5, walking_threshold=0.01,
                 asset_cfg=SceneEntityCfg("robot")):
        actual = env.scene[asset_cfg.name].data.root_link_lin_vel_b
        command = env.command_manager.get_command(command_name)
        error = command[:, :2] - actual[:, :2]
        walking = torch.linalg.vector_norm(command[:, :2], dim=1) > walking_threshold
        changed = walking != self._walking
        self._errors[changed] = 0.0
        self._count[changed] = 0
        self._walking.copy_(walking)
        self._errors[:, self._i] = error[:, 1]
        self._i = (self._i + 1) % self._n
        self._count = (self._count + 1).clamp(max=self._n)
        lateral = self._errors.sum(dim=1) / self._count.float()
        lateral = torch.where(walking, lateral, error[:, 1])
        squared_error = error[:, 0].square() + lateral.square() + actual[:, 2].square()
        return torch.exp(-squared_error / std**2)

    def reset(self, env_ids=None):
        if env_ids is None:
            env_ids = slice(None)
        self._errors[env_ids] = 0.0
        self._count[env_ids] = 0
        self._walking[env_ids] = False
