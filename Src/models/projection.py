"""Mix the last four text layers in FP32, then project into the joint transformer."""
import torch
from torch import nn


class ConditionAdapter(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.layer_logits = nn.Parameter(torch.zeros(4))
        self.norm = nn.RMSNorm(width, eps=1e-6)
        self.proj = nn.Linear(width, width)

    def forward(self, layers):
        if layers.ndim != 3 or layers.shape[0] != 4 or layers.shape[-1] != self.proj.in_features:
            raise ValueError("Expected four unpadded Qwen layers [4,tokens,width]")
        weights = self.layer_logits.float().softmax(0)
        fused = (layers.float() * weights[:, None, None]).sum(0)
        return self.proj(self.norm(fused))
