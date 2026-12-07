"""Straight-line stride timing and lateral trunk travel, measured between alternating landings."""
import torch


class StrideStyle:
    def __init__(self, cfg, env):
        z = torch.zeros(env.num_envs, device=env.device)
        self.air = z[:, None].repeat(1, 2)
        self.last_side = torch.full_like(z, -1, dtype=torch.long)
        self.elapsed, self.previous_period, self.distance = (z.clone() for _ in range(3))
        self.y, self.lo, self.hi, self.prev_lo, self.prev_hi, self.score = (z.clone() for _ in range(6))

    def reset(self, env_ids=None):
        ids = slice(None) if env_ids is None else env_ids
        for v in (self.air, self.elapsed, self.previous_period, self.distance, self.y,
                  self.lo, self.hi, self.prev_lo, self.prev_hi, self.score):
            v[ids] = 0
        self.last_side[ids] = -1

    def __call__(self, env, cadence, travel_m, cadence_width, travel_width_m):
        cmd = env.command_manager.get_command("twist")
        straight = (cmd[:, 0] >= .1) & (cmd[:, 0] <= .35) & (cmd[:, 1].abs() < .05) & (cmd[:, 2].abs() < .20)
        body = env.scene["robot"].data
        c, s = body.heading_w.cos(), body.heading_w.sin()
        vx, vy = body.root_link_lin_vel_w[:, :2].unbind(1)
        contact = env.scene["feet_ground_contact"].data.found > 0
        return self.update(contact, vx*c + vy*s, -vx*s + vy*c, straight, env.step_dt,
                           cadence, travel_m, cadence_width, travel_width_m)

    def update(self, contact, forward, lateral, straight, dt, cadence, travel_m, cadence_width, travel_width_m):
        # A foot must have left the ground before it can supply another landing.
        landed = contact & (self.air >= .055)
        self.air = torch.where(contact | ~straight[:, None], 0., self.air + dt)
        side = landed[:, 1].long()
        exchange = straight & (landed.sum(dim=1) == 1) & (side != self.last_side)
        self.elapsed = torch.where(straight, self.elapsed + dt, 0.)
        self.distance = torch.where(straight, self.distance + forward*dt, 0.)
        # Remove long-term lateral drift without removing the stride oscillation.
        self.y = torch.where(straight, self.y * (1. - dt) + lateral*dt, 0.)
        self.lo = torch.minimum(self.lo, self.y)
        self.hi = torch.maximum(self.hi, self.y)
        period = self.previous_period + self.elapsed
        width = torch.maximum(self.hi, self.prev_hi) - torch.minimum(self.lo, self.prev_lo)
        rate = 2. / period.clamp_min(dt)
        actual_forward = self.distance / self.elapsed.clamp_min(dt)
        valid = (self.previous_period > 0) & (self.elapsed < .60) & (actual_forward > .05)
        timing_error = (rate - cadence) / cadence_width
        travel_error = (width - travel_m) / travel_width_m
        completed = torch.exp(-.5 * (timing_error.square() + travel_error.square()))
        self.score = torch.where(exchange, torch.where(valid, completed, 0.), self.score)
        self.score = torch.where(straight & (self.elapsed <= .60), self.score, 0.)
        self.previous_period = torch.where(exchange, torch.where(
            (self.last_side >= 0) & (self.elapsed < .60), self.elapsed, 0.), self.previous_period)
        self.previous_period = torch.where(straight, self.previous_period, 0.)
        self.prev_lo = torch.where(exchange, self.lo, self.prev_lo)
        self.prev_hi = torch.where(exchange, self.hi, self.prev_hi)
        self.lo = torch.where(exchange | ~straight, self.y, self.lo)
        self.hi = torch.where(exchange | ~straight, self.y, self.hi)
        self.distance = torch.where(exchange, 0., self.distance)
        self.elapsed = torch.where(exchange, 0., self.elapsed)
        self.last_side = torch.where(straight, torch.where(exchange, side, self.last_side), -1)
        return self.score
