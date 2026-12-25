import torch


def rotary(position, head_dim, sections, theta, dtype):
    with torch.autocast(position.device.type, enabled=False):
        exponent = torch.arange(0, head_dim, 2, device=position.device, dtype=torch.float32) / head_dim
        inv = 1.0 / (theta**exponent)
        phase = (inv[None, :, None] @ position.float()[:, None, :]).transpose(-1, -2)
        mixed = phase[0].clone()
        for axis in (1, 2):
            band = slice(axis, 3 * sections[axis], 3)
            mixed[:, band] = phase[axis, :, band]
        angles = torch.cat((mixed, mixed), dim=-1)[:, None, :]
        return angles.cos().to(dtype), angles.sin().to(dtype)


def apply_rotary(x, cos, sin):
    lo, hi = x.chunk(2, -1)
    return x * cos + torch.cat((-hi, lo), -1) * sin
