"""Flow UniPC using the pinned Diffusers solver and the published WAM timestep grid."""

import numpy as np
import torch
from diffusers import UniPCMultistepScheduler


class _Flow8B(UniPCMultistepScheduler):
    """Order-two flow UniPC (BH2) with the 8B export's CPU scalar arithmetic.

    Keep Diffusers' timestep, history and warmup handling. Only the predictor
    and corrector need different arithmetic. Even an FP32 ULP can change the
    next BF16 velocity, so keep the operation order of fm_solvers_unipc.py.
    """

    def multistep_uni_p_bh_update(self, model_output, sample, order):
        return self._update(sample, self.step_index, order)

    def multistep_uni_c_bh_update(self, this_model_output, last_sample, this_sample, order):
        return self._update(last_sample, self.step_index - 1, order, this_model_output)

    def _update(self, x, i, order, correction=None):
        if order not in (1, 2):
            raise ValueError("8B Flow UniPC supports only orders 1 and 2")
        source, target = self.sigmas[i], self.sigmas[i + 1]
        log_snr = torch.log(1 - source) - torch.log(source)
        h = (torch.log(1 - target) - torch.log(target)) - log_snr
        phi = torch.expm1(-h)
        scale = (1 - target) * phi
        m0 = self.model_outputs[-1]
        base = (target / source) * x - scale * m0
        if order == 1:
            if correction is None:
                return base
            residual = 0.5 * (correction - m0)
        else:
            previous = self.sigmas[i - 1]
            ratio = (torch.log(1 - previous) - torch.log(previous) - log_snr) / h
            delta = (self.model_outputs[-2] - m0) / ratio
            if correction is None:
                residual = 0.5 * delta
            else:
                # UniC solves the two BH2 moment equations on the sample device.
                phi2 = phi / (-h) - 1
                phi3 = phi2 / (-h) - 0.5
                matrix = torch.tensor([[1.0, 1.0], [ratio, 1.0]], device=x.device, dtype=h.dtype)
                rhs = torch.tensor([phi2 / phi, phi3 * 2 / phi], device=x.device, dtype=h.dtype)
                weights = torch.linalg.solve(matrix, rhs).to(x.dtype)
                residual = weights[0] * delta + weights[1] * (correction - m0)
        return base - scale * residual


def schedule(steps, shift, device, *, backend="diffusers"):
    if backend not in ("diffusers", "flow_8b"):
        raise ValueError(f"Unknown UniPC backend {backend}")
    scheduler = _Flow8B if backend == "flow_8b" else UniPCMultistepScheduler
    solver = scheduler(prediction_type="flow_prediction", use_flow_sigmas=True, flow_shift=shift)
    raw = np.linspace(float(np.float32(0.999)), 0.0, steps + 1)[:-1]
    solver.set_timesteps(sigmas=raw, device=device)
    return solver
