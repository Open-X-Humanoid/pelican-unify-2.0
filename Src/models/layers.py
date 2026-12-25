"""Transformer layers for packed, bidirectional video denoising."""

import math

from .rope import apply_rotary

import torch
from torch import nn
from torch.nn import functional as F


class RMSNorm(nn.Module):
    def __init__(self, width, eps, multiply_fp32=False):
        super().__init__()
        self.weight = nn.Parameter(torch.ones(width))
        self.eps = eps
        self.multiply_fp32 = multiply_fp32

    def forward(self, x):
        value = x.float()
        normalized = value * torch.rsqrt(value.square().mean(-1, keepdim=True) + self.eps)
        if self.multiply_fp32:
            return (self.weight.float() * normalized).to(x.dtype)
        return self.weight * normalized.to(x.dtype)


class FeedForward(nn.Module):
    def __init__(self, width, inner, activation):
        super().__init__()
        self.up_proj = nn.Linear(width, inner, bias=False)
        self.down_proj = nn.Linear(inner, width, bias=False)
        if activation == "swiglu":
            self.gate_proj = nn.Linear(width, inner, bias=False)
        elif activation != "relu2":
            raise ValueError(f"Unknown FFN activation {activation}")

    def forward(self, x):
        value = self.up_proj(x)
        if hasattr(self, "gate_proj"):
            value = F.silu(self.gate_proj(x)) * value
        else:
            value = F.relu(value).square()
        return self.down_proj(value)


class TimeEmbedding(nn.Module):
    def __init__(self, width, output, *, cpu_frequencies=False):
        super().__init__()
        self.mlp = nn.Sequential(nn.Linear(256, width), nn.SiLU(), nn.Linear(width, output))
        # 8B computes exp on CPU before transfer. GPU rounding can change
        # individual BF16 modulation values partway through denoising.
        if cpu_frequencies:
            index = torch.arange(128, device="cpu", dtype=torch.float32)
            freq = torch.exp(-math.log(10000) * index / 128)
            self.register_buffer("freq", freq, persistent=False)
        else:
            self.freq = None

    def forward(self, sigma):
        freq = self.freq
        if freq is None:
            index = torch.arange(128, device=sigma.device, dtype=torch.float32)
            freq = torch.exp(index * (-math.log(10000) / 128))
        phase = sigma.float()[:, None] * freq
        return self.mlp(torch.cat((phase.cos(), phase.sin()), dim=-1))


class TimeCondition(nn.Module):
    def __init__(self, width, output):
        super().__init__()
        self.proj_in = nn.Linear(width, output)

    def forward(self, time):
        return F.silu(self.proj_in(time))


class Modulation(nn.Module):
    def __init__(self, condition, output):
        super().__init__()
        self.proj = nn.Linear(condition, output)


class Attention(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.heads, self.kv_heads, self.dim = cfg.num_attention_heads, cfg.num_key_value_heads, cfg.head_dim
        self.backend = cfg.attention_backend
        self.deterministic_flash_backward = cfg.deterministic_flash_backward
        self.q_proj = nn.Linear(cfg.hidden_size, self.heads * self.dim, bias=False)
        self.k_proj = nn.Linear(cfg.hidden_size, self.kv_heads * self.dim, bias=False)
        self.v_proj = nn.Linear(cfg.hidden_size, self.kv_heads * self.dim, bias=False)
        self.o_proj = nn.Linear(self.heads * self.dim, cfg.hidden_size, bias=False)
        self.q_norm = RMSNorm(self.dim, cfg.rms_norm_eps, cfg.norm_fp32_weight)
        self.k_norm = RMSNorm(self.dim, cfg.rms_norm_eps, cfg.norm_fp32_weight)

    def forward(self, x, cos, sin, lengths, offsets):
        k, v = self.k_proj(x), self.v_proj(x)
        v = v.reshape(-1, self.kv_heads, self.dim)
        q = self.q_norm(self.q_proj(x).reshape(-1, self.heads, self.dim)).to(v.dtype)
        k = self.k_norm(k.reshape(-1, self.kv_heads, self.dim)).to(v.dtype)
        q, k = apply_rotary(q, cos, sin), apply_rotary(k, cos, sin)
        if self.backend == "flash2":
            from flash_attn import flash_attn_varlen_func

            q, k = q.to(v.dtype), k.to(v.dtype)
            maximum = max(lengths)
            y = flash_attn_varlen_func(
                q, k, v, offsets, offsets, maximum, maximum,
                causal=False, deterministic=self.deterministic_flash_backward,
            )
        else:
            parts = []
            for qi, ki, vi in zip(q.split(lengths), k.split(lengths), v.split(lengths), strict=True):
                attended = F.scaled_dot_product_attention(
                    qi.transpose(0, 1)[None],
                    ki.transpose(0, 1)[None],
                    vi.transpose(0, 1)[None],
                    enable_gqa=self.heads != self.kv_heads,
                )
                parts.append(attended[0].transpose(0, 1))
            y = torch.cat(parts)
        return self.o_proj(y.flatten(1))


def route(x, groups, table, shift=None):
    pieces = []
    for start, stop, clock, modality in groups:
        scale = table[clock, modality]
        value = x[start:stop]
        pieces.append(value * scale if shift is None else value * (1 + scale) + shift[clock, modality])
    return torch.cat(pieces)


class MMDiTBlock(nn.Module):
    def __init__(self, cfg):
        super().__init__()
        self.norm1 = RMSNorm(cfg.hidden_size, cfg.rms_norm_eps, cfg.norm_fp32_weight)
        self.norm2 = RMSNorm(cfg.hidden_size, cfg.rms_norm_eps, cfg.norm_fp32_weight)
        self.attn = Attention(cfg)
        self.ffn = FeedForward(cfg.hidden_size, cfg.intermediate_size, cfg.ffn_activation)
        self.adaln = Modulation(cfg.time_dim, 2 * 6 * cfg.hidden_size)

    def forward(self, x, cond, groups, cos, sin, lengths, offsets):
        tables = self.adaln.proj(cond).view(-1, 2, 6, x.shape[-1]).to(x.dtype)
        shift, scale, gate, fshift, fscale, fgate = tables.unbind(2)
        norm = route(self.norm1(x), groups, scale, shift)
        x = x + route(self.attn(norm, cos, sin, lengths, offsets), groups, gate)
        return x + route(self.ffn(route(self.norm2(x), groups, fscale, fshift)), groups, fgate)
