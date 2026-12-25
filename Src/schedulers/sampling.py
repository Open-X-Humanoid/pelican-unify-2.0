"""Flow sampling over one request with configurable integration and first-frame semantics."""

import math

import torch

from . import euler, unipc

SOLVERS = {"unipc": unipc, "euler": euler}


@torch.no_grad()
def sample_latents(
    model,
    initial,
    positive,
    *,
    negative,
    fps,
    i2v,
    layout,
    first=None,
    cfg=5.0,
    steps=40,
    shift=10.0,
    seed=42,
    first_policy="zero_first_velocity",
    sampler="unipc",
    unipc_backend="diffusers",
    trace=False,
):
    if first_policy not in ("clamp_each_step", "zero_first_velocity", "separate_reference"):
        raise ValueError("Unknown clean-first solver policy")
    if sampler not in SOLVERS:
        raise ValueError(f"Unknown flow sampler {sampler}")
    if steps < 2 or not math.isfinite(shift) or shift <= 0 or not math.isfinite(cfg) or cfg < 0:
        raise ValueError("Invalid flow solver or guidance parameters")
    if not math.isfinite(fps) or fps <= 0 or initial.ndim != 5 or initial.shape[0] != 1:
        raise ValueError("Invalid inference video geometry/FPS")
    if cfg != 1 and negative is None:
        raise ValueError("CFG requires explicitly encoded negative features")
    clean_prefix = i2v and first_policy != "separate_reference"
    if clean_prefix != (first is not None):
        raise ValueError("The reference policy and the supplied clean target prefix differ")
    state = initial.float().clone()
    if first is not None:
        if first.shape != state[:, :, :1].shape or not torch.isfinite(first).all():
            raise ValueError("Clean first-latent geometry/value mismatch")
        state[:, :, :1] = first
    options = {"backend": unipc_backend} if sampler == "unipc" else {}
    scheduler = SOLVERS[sampler].schedule(steps, float(shift), state.device, **options)
    calls = []
    for timestep in scheduler.timesteps:
        sigma = float(timestep) / 1000
        with torch.autocast(state.device.type, dtype=torch.bfloat16, enabled=state.device.type == "cuda"):
            prediction = model(state, positive, sigma, fps, i2v=i2v, layout=layout)
            if cfg != 1:
                null = model(state, negative, sigma, fps, i2v=i2v, layout=layout)
                prediction = null.float() + cfg * (prediction.float() - null.float())
        prediction = prediction.float()
        if prediction.shape != state.shape or not torch.isfinite(prediction).all():
            raise ValueError("Invalid packed-list velocity")
        if clean_prefix:
            prediction[:, :, :1] = 0
        # Match the published flattened [B,C] scheduler input exactly.
        state = scheduler.step(
            model_output=prediction.reshape(-1),
            timestep=timestep,
            sample=state.reshape(1, -1),
            return_dict=False,
        )[0].reshape_as(state)
        if clean_prefix and first_policy == "clamp_each_step":
            state[:, :, :1] = first
        row = {"sigma": sigma}
        if trace:
            row.update(
                timestep=float(timestep),
                velocity_rms=float(prediction.square().mean().sqrt()),
                first_velocity_absmax=float(prediction[:, :, :1].abs().max()),
            )
        calls.append(row)
    if not torch.isfinite(state).all():
        raise FloatingPointError("Nonfinite flow solver output")
    first_error = None if first is None else float((state[:, :, :1] - first).abs().max())
    if first is not None and not torch.allclose(state[:, :, :1], first, atol=1e-4, rtol=1e-4):
        raise FloatingPointError("The solver changed the clean first latent")
    return state, {
        "sampler": sampler,
        **({"unipc_backend": unipc_backend} if sampler == "unipc" else {}),
        "steps": steps,
        "cfg": cfg,
        "shift": shift,
        "i2v": i2v,
        "layout": layout,
        "calls": calls,
        "solver_autocast": False,
        "first_policy": first_policy,
        "first_latent_solver_max_error": first_error,
    }
