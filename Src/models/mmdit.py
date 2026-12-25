"""One packed, joint-sequence MMDiT for video and language-conditioned generation."""

from dataclasses import dataclass
from itertools import accumulate

import torch
from torch import nn
from torch.nn import functional as F
from .projection import ConditionAdapter
from .views import ViewAdapter

from .layers import MMDiTBlock, Modulation, RMSNorm, TimeCondition, TimeEmbedding
from .rope import rotary
from .packing import PackedTokens, patchify, text_positions, unpatchify, video_positions


@dataclass(frozen=True)
class ModelConfig:
    hidden_size: int
    intermediate_size: int
    num_hidden_layers: int
    num_attention_heads: int
    num_key_value_heads: int
    head_dim: int
    mrope_section: tuple
    rope_theta: float
    rms_norm_eps: float
    ffn_activation: str
    time_projection: str
    latent_channels: int = 48
    patch_size: int = 2
    time_dim: int = 256
    base_fps: float = 24.0
    temporal_compression: int = 4
    visual_offset: int = 0
    prefix_spatial: str = "index"
    norm_fp32_weight: bool = False
    io_fp32: bool = True
    cpu_time_frequencies: bool = False
    reference_sigma: float = 0.0
    attention_backend: str = "sdpa"
    deterministic_flash_backward: bool = False

    def __post_init__(self):
        if self.attention_backend not in {"sdpa", "flash2"} or self.time_projection not in {
            "direct",
            "bottleneck",
        }:
            raise ValueError("Unknown attention or time projection")
        if self.prefix_spatial not in {"index", "zero"} or not 0 <= self.reference_sigma <= 1:
            raise ValueError("Invalid position or reference configuration")
        if (
            self.num_attention_heads % self.num_key_value_heads
            or self.hidden_size != self.num_attention_heads * self.head_dim
        ):
            raise ValueError("Invalid grouped attention dimensions")
        if (
            self.num_hidden_layers < 1
            or len(self.mrope_section) != 3
            or 2 * sum(self.mrope_section) != self.head_dim
        ):
            raise ValueError("Invalid MMDiT depth or rotary sections")


class VideoInput:
    """Prepend the language condition and route a clean target prefix to its own clock."""

    full_precision = False

    def __init__(self, *, io_fp32=False, allow_empty=False):
        self.allow_empty = allow_empty
        self.io_fp32 = io_fp32

    def append(self, model, pack, video, condition, fps, current, reference, clean, options):
        cfg = model.config
        device = video.device
        tokens, shape = patchify(video, cfg.patch_size)
        if self.io_fp32:
            if len(condition):
                dtype = condition.dtype
            elif torch.is_autocast_enabled(device.type):
                dtype = torch.get_autocast_dtype(device.type)
            else:
                dtype = model.blocks[0].attn.q_proj.weight.dtype if model.blocks else tokens.dtype
            with torch.autocast(device.type, enabled=False):
                tokens = model.vae2llm(tokens.float()).to(dtype)
        else:
            tokens = model.vae2llm(tokens)
        if hasattr(model, "view_adapter"):
            tokens = model.view_adapter(tokens.unsqueeze(0), shape, options.get("views"))[0]
        start = len(condition) + cfg.visual_offset
        cache = options.get("cpu_position_cache")
        if cache is None:
            pos = video_positions(shape, fps, cfg, start, options.get("coordinates"), device)
        else:
            # Native 8B rounds scaled time on CPU before moving the grid to CUDA.
            if options.get("coordinates") is not None:
                raise ValueError("CPU position cache requires effective_fps")
            if start not in cache:
                cache[start] = video_positions(shape, fps, cfg, start, None, "cpu").to(device)
            pos = cache[start]
        if len(condition):
            pack.append(
                condition.to(tokens.dtype),
                text_positions(len(condition), device, cfg.prefix_spatial),
                current,
                1,
            )
        nclean = shape[3] * shape[4] if clean else 0
        pack.append(tokens[:nclean], pos[:, :nclean], reference, 0)
        target = pack.append(tokens[nclean:], pos[:, nclean:], current, 0)
        return target, len(tokens) - nclean, nclean, shape


class MMDiT(nn.Module):
    def __init__(self, cfg, inputs, view_adapter=None):
        super().__init__()
        self.config, self.inputs = cfg, inputs
        width = cfg.hidden_size
        patch_dim = cfg.latent_channels * cfg.patch_size**2
        self.vae2llm = nn.Linear(patch_dim, width)
        self.llm2vae = nn.Linear(width, patch_dim)
        self.time_embedder = TimeEmbedding(
            width, width if cfg.time_projection == "bottleneck" else cfg.time_dim,
            cpu_frequencies=cfg.cpu_time_frequencies,
        )
        self.adaln_condition = (
            TimeCondition(width, cfg.time_dim) if cfg.time_projection == "bottleneck" else nn.SiLU()
        )
        self.blocks = nn.ModuleList(MMDiTBlock(cfg) for _ in range(cfg.num_hidden_layers))
        self.norm = RMSNorm(width, cfg.rms_norm_eps, cfg.norm_fp32_weight)
        self.final_adaln = Modulation(cfg.time_dim, 2 * width)
        if view_adapter is not None:
            self.view_adapter = view_adapter

    def forward(
        self, videos, conditions, sigmas, fps_values, *, clean_first, view_layouts=None, contexts=None
    ):
        cfg = self.config
        count = len(videos)
        if not count or any(len(seq) != count for seq in (conditions, sigmas, fps_values, clean_first)):
            raise ValueError("Expected matching lists of videos, conditions, times and frame rates")
        contexts = [{} for _ in videos] if contexts is None else contexts
        views = [None] * count if view_layouts is None else view_layouts
        pack, readouts, lengths = PackedTokens(), [], []
        for i, (video, text, fps, clean, ctx, view) in enumerate(
            zip(videos, conditions, fps_values, clean_first, contexts, views, strict=True)
        ):
            if (
                text.ndim != 2
                or text.shape[-1] != cfg.hidden_size
                or (not len(text) and not self.inputs.allow_empty)
                or video.shape[2] < 2
                or type(clean) is not bool
            ):
                raise ValueError("Invalid packed video or condition")
            before = pack.count
            readouts.append(
                self.inputs.append(self, pack, video, text, fps, count + i, i, clean, {**ctx, "views": view})
            )
            lengths.append(pack.count - before)
        x = torch.cat(pack.tensors)
        # Runners supply host floats. Keep their validation off the CUDA stream.
        sigma = torch.as_tensor(sigmas, dtype=torch.float32).reshape(count)
        if not ((sigma >= 0) & (sigma <= 1)).all():
            raise ValueError("Sigma must be in [0,1]")
        sigma = sigma.to(x.device)
        with torch.autocast(x.device.type, enabled=False):
            cond = self.adaln_condition(
                self.time_embedder(torch.cat((sigma.clamp(max=cfg.reference_sigma), sigma)))
            )
        cond = cond.to(x.dtype)
        cos, sin = rotary(
            torch.cat(pack.positions, dim=1), cfg.head_dim, cfg.mrope_section, cfg.rope_theta, x.dtype
        )
        # Varlen boundaries belong to whole samples, never to optional condition or clock groups.
        if min(lengths) <= 0 or sum(lengths) != len(x) or len(x) >= 2**31:
            raise ValueError("Invalid packed attention lengths")
        offsets = torch.tensor([0, *accumulate(lengths)], device=x.device, dtype=torch.int32)
        for block in self.blocks:
            x = block(x, cond, pack.groups, cos, sin, lengths, offsets)
        predictions = []
        for i, (start, length, nclean, shape) in enumerate(readouts):
            hidden = self.norm(x[start : start + length])
            scale, shift = (
                self.final_adaln.proj(cond[count + i].to(self.final_adaln.proj.weight.dtype))
                .to(hidden.dtype)
                .chunk(2)
            )
            hidden = hidden * (1 + scale) + shift
            if self.inputs.io_fp32:
                with torch.autocast(x.device.type, enabled=False):
                    output = self.llm2vae(hidden.float())
            else:
                output = self.llm2vae(hidden)
            predictions.append(
                unpatchify(F.pad(output, (0, 0, nclean, 0)), shape, cfg.patch_size, cfg.latent_channels)
            )
        return predictions


class VideoModel(nn.Module):
    def __init__(self, dit, adapter):
        super().__init__()
        self.dit, self.adapter = dit, adapter


    @classmethod
    def from_config(cls, spec, attention="flash2"):
        cfg = ModelConfig(**spec, attention_backend=attention)
        # The 8B export keeps FP32 parameters but autocasts both video projections.
        inputs = VideoInput(io_fp32=cfg.io_fp32)
        views = ViewAdapter(cfg.hidden_size, cfg.patch_size)
        return cls(MMDiT(cfg, inputs, views), ConditionAdapter(cfg.hidden_size))
