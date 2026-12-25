import torch
from diffusers import FlowMatchEulerDiscreteScheduler


def schedule(steps, shift, device):
    solver = FlowMatchEulerDiscreteScheduler(num_train_timesteps=1000, shift=1.0)
    raw = torch.linspace(1.0, 0.0, steps + 1, dtype=torch.float64)[:-1]
    solver.set_timesteps(sigmas=(shift * raw / (1 + (shift - 1) * raw)).tolist(), device=device)
    return solver
