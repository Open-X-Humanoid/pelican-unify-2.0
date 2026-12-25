"""Video patch geometry and packed token routing shared by both model sizes."""

from dataclasses import dataclass, field

import torch
from torch.nn import functional as F


def patchify(z, patch):
    if z.ndim != 5 or z.shape[0] != 1:
        raise ValueError("Expected one [1,C,T,H,W] latent")
    _, channels, time, height, width = z.shape
    padded = F.pad(z, (0, -width % patch, 0, -height % patch))
    rows, cols = padded.shape[-2] // patch, padded.shape[-1] // patch
    flat = padded.reshape(channels, time, rows, patch, cols, patch).permute(1, 2, 4, 3, 5, 0)
    return flat.reshape(time * rows * cols, -1), (time, height, width, rows, cols)


def unpatchify(flat, shape, patch, channels):
    time, height, width, rows, cols = shape
    grid = flat.reshape(time, rows, cols, patch, patch, channels).permute(5, 0, 1, 3, 2, 4)
    return grid.reshape(1, channels, time, rows * patch, cols * patch)[:, :, :, :height, :width]


def text_positions(length, device, spatial):
    ids = torch.arange(length, dtype=torch.float32, device=device)
    space = ids if spatial == "index" else torch.zeros_like(ids)
    return torch.stack((ids, space, space))


def video_positions(shape, fps, cfg, start, coordinates, device):
    time, _, _, rows, cols = shape
    index = (
        torch.arange(time, device=device, dtype=torch.float32)
        if coordinates is None
        else coordinates.to(device)
    )
    if index.numel() != time or fps <= 0:
        raise ValueError("Invalid temporal coordinates or FPS")
    if coordinates is None:
        t = index / (fps / cfg.temporal_compression) * (cfg.base_fps / cfg.temporal_compression) + start
    else:
        t = index * cfg.temporal_compression * (cfg.base_fps / cfg.temporal_compression) / fps + start
    return torch.stack(
        torch.meshgrid(
            t,
            torch.arange(rows, device=device).float(),
            torch.arange(cols, device=device).float(),
            indexing="ij",
        )
    ).flatten(1)


@dataclass
class PackedTokens:
    tensors: list = field(default_factory=list)
    positions: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    count: int = 0

    def append(self, tokens, pos, clock, modality):
        if len(tokens) != pos.shape[1]:
            raise ValueError("Token and position counts differ")
        start = self.count
        self.count += len(tokens)
        if self.count > start:
            self.tensors.append(tokens)
            self.positions.append(pos)
            self.groups.append((start, self.count, clock, modality))
        return start
