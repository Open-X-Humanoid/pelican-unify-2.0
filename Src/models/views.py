"""Zero-initialized camera-ID residual; existing mRoPE is unmodified.

This encodes camera identity, not extrinsics or a physical left/right transform.
The sole new parameter has three rows: left, right, unspecified wrist.
Main and padding receive no identity offset. Boundary patch weights reflect
content-area fractions, rather than assigning an arbitrary whole patch ID.
"""

import torch
from torch import nn

from .layout import ROLES, validate_layout


def region_weights(layout, t, hp, wp, *, device, spatial_stride=32):
    if layout is None:
        return torch.zeros(t * hp * wp, len(ROLES), device=device, dtype=torch.float32)
    validate_layout(layout, latent_patch_wh=(wp, hp), spatial_stride=spatial_stride)
    weights = torch.zeros(hp, wp, len(ROLES), device=device, dtype=torch.float32)
    x0 = torch.arange(wp, device=device, dtype=torch.float32) * spatial_stride
    y0 = torch.arange(hp, device=device, dtype=torch.float32) * spatial_stride
    for region in layout["regions"]:
        x, y, w, h = region["xywh"]
        xs = (
            torch.minimum(x0 + spatial_stride, x0.new_tensor(x + w)) - torch.maximum(x0, x0.new_tensor(x))
        ).clamp_min(0)
        ys = (
            torch.minimum(y0 + spatial_stride, y0.new_tensor(y + h)) - torch.maximum(y0, y0.new_tensor(y))
        ).clamp_min(0)
        weights[:, :, ROLES.index(region["role"])] = ys[:, None] * xs[None, :] / (spatial_stride**2)
    return weights.reshape(1, hp * wp, len(ROLES)).expand(t, -1, -1).reshape(t * hp * wp, len(ROLES))


class ViewAdapter(nn.Module):
    def __init__(self, hidden_size, patch_size=2):
        super().__init__()
        self.offset = nn.Parameter(torch.zeros(3, hidden_size))
        self.spatial_stride = 16 * patch_size  # frozen Wan VAE spatial compression

    def forward(self, video, shape, layout):
        t, h, w, hp, wp = shape
        weights = region_weights(layout, t, hp, wp, device=video.device, spatial_stride=self.spatial_stride)
        # Compute zero gradients for all rows on main-only samples, so packed
        # ranks with different view availability still use the same parameter set.
        delta = weights.to(self.offset.dtype) @ self.offset
        return video + delta.to(video.dtype).unsqueeze(0)
