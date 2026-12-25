"""Local inference exports only. No training repository or remote code required."""
from pathlib import Path

import torch
import yaml
from safetensors.torch import load_file

from .models.mmdit import VideoModel


def config_for(size):
    if size not in ("2b", "8b"):
        raise ValueError("Expected 2b or 8b")
    path = Path(__file__).resolve().parents[1] / "configs" / f"unify_{size}.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_joint(path, network, attention, device="cuda"):
    path = Path(path)
    files = sorted(path.glob("*.safetensors")) if path.is_dir() else [path]
    if not files:
        raise FileNotFoundError(f"No DiT safetensors in {path}")
    with torch.device("meta"):
        joint = VideoModel.from_config(network, attention)
    state = {}
    for file in files:
        shard = load_file(str(file), device="cpu")
        overlap = state.keys() & shard.keys()
        if overlap:
            raise ValueError(f"Duplicate parameter in {file.name}: {min(overlap)}")
        state.update(shard)
    joint.load_state_dict(state, strict=True, assign=True)
    # Blocks run in BF16. The adapter, time embedding and I/O stay FP32.
    for name, value in joint.named_parameters():
        if not name.startswith("dit.blocks.") and value.dtype != torch.float32:
            raise ValueError(f"Expected FP32 boundary parameter: {name}")
    joint.dit.blocks.bfloat16()
    return joint.eval().requires_grad_(False).to(device)
