"""Frozen Wan 2.2 RGB codec, backed by the installed Diffusers implementation."""

import json
import re
from pathlib import Path

import torch


def wan_key(key):
    fixed = {"conv1": "quant_conv", "conv2": "post_quant_conv"}
    root, _, suffix = key.partition(".")
    if root in fixed:
        return fixed[root] + "." + suffix
    for source, dest in (
        ("conv1.", "conv_in."),
        ("head.0.", "norm_out."),
        ("head.2.", "conv_out."),
        ("middle.0.", "mid_block.resnets.0."),
        ("middle.1.", "mid_block.attentions.0."),
        ("middle.2.", "mid_block.resnets.1."),
    ):
        if suffix.startswith(source):
            suffix = dest + suffix[len(source) :]
            break
    group = re.match(r"(down|up)samples\.(\d+)\.\1samples\.(\d+)\.(.*)", suffix)
    if group:
        direction, block, sub, tail = group.groups()
        layer = direction + "sampler" if tail.startswith(("resample.", "time_conv.")) else "resnets." + sub
        suffix = f"{direction}_blocks.{block}.{layer}.{tail}"
    for source, dest in (
        ("residual.0.", "norm1."),
        ("residual.2.", "conv1."),
        ("residual.3.", "norm2."),
        ("residual.6.", "conv2."),
        ("shortcut.", "conv_shortcut."),
    ):
        suffix = suffix.replace(source, dest)
    return root + "." + suffix



class WanVAE:
    def __init__(self, path, stats_dtype, device="cuda"):
        from diffusers import AutoencoderKLWan

        config = json.loads(Path(__file__).with_name("wan.json").read_text())
        with torch.device("meta"):
            model = AutoencoderKLWan(**config)
        source = torch.load(path, weights_only=True, mmap=True, map_location="cpu")
        state = {wan_key(k): v for k, v in source.items()}
        if len(state) != len(source):
            raise ValueError("Duplicate Wan parameter mapping")
        model.load_state_dict(state, strict=True, assign=True)
        self.model = model.to(device=device, dtype=torch.float32).eval().requires_grad_(False)
        self.mean = torch.tensor(config["latents_mean"], dtype=stats_dtype, device=device).view(1, -1, 1, 1, 1)
        self.inv_std = 1.0 / torch.tensor(config["latents_std"], dtype=stats_dtype, device=device).view(1, -1, 1, 1, 1)

    def encode(self, video):
        with torch.autocast(video.device.type, dtype=torch.bfloat16):
            z = self.model.encode(video).latent_dist.mode()
            return ((z - self.mean) * self.inv_std).float()

    def decode(self, z):
        with torch.autocast(z.device.type, dtype=torch.bfloat16):
            return self.model.decode(z / self.inv_std + self.mean).sample.float()
