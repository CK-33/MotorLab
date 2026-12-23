"""Incerteza estatistica via Jacobiana e SVD para ajustes de motor (M18)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


@dataclass(frozen=True)
class JacobianUncertaintyReport:
    """Incertezas linearizadas e condicionamento local em torno da solucao otima."""

    parameter_names: tuple[str, ...]
    estimates: tuple[float, ...]
    std_errors: tuple[float, ...]
    rel_std_pct: tuple[float, ...]
    condition_number: float
    effective_rank: int
    residual_sigma: float
    collinear_warning: str | None


def finite_diff_jacobian(
    residual_fn: Callable[[NDArray[np.float64]], NDArray[np.float64]],
    x_opt: NDArray[np.float64],
    *,
    rel_step: float = 1e-5,
) -> NDArray[np.float64]:
    """Calcula Jacobiana central ``J`` de forma numericamente estavel."""
    x = np.asarray(x_opt, dtype=np.float64).ravel()
    r0 = np.asarray(residual_fn(x), dtype=np.float64).ravel()
    m = r0.size
    n = x.size
    jac = np.empty((m, n), dtype=np.float64)
    for j in range(n):
        step = rel_step * max(abs(float(x[j])), 1.0)
        dx = np.zeros_like(x)
        dx[j] = step
        r_plus = np.asarray(residual_fn(x + dx), dtype=np.float64).ravel()
        r_minus = np.asarray(residual_fn(x - dx), dtype=np.float64).ravel()
        jac[:, j] = (r_plus - r_minus) / (2.0 * step)
    return jac


def compute_jacobian_uncertainty(
    residual_fn: Callable[[NDArray[np.float64]], NDArray[np.float64]],
    x_opt: NDArray[np.float64],
    parameter_names: tuple[str, ...],
    *,
    rel_step: float = 1e-5,
    rcond: float = 1e-6,
    cond_warn_threshold: float = 1e4,
) -> JacobianUncertaintyReport:
    """Estima desvios padrao e colinearidade via decomposicao SVD da Jacobiana."""
    x = np.asarray(x_opt, dtype=np.float64).ravel()
    if len(parameter_names) != x.size:
        raise ValueError("parameter_names deve ter mesmo tamanho que x_opt.")

    r_opt = np.asarray(residual_fn(x), dtype=np.float64).ravel()
    m = r_opt.size
    n = x.size
    jac = finite_diff_jacobian(residual_fn, x, rel_step=rel_step)

    _, s_vals, vt = np.linalg.svd(jac, full_matrices=False)
    s_max = float(s_vals[0]) if s_vals.size > 0 else 0.0
    cutoff = rcond * s_max
    keep = s_vals > cutoff
    eff_rank = int(np.sum(keep))
    cond = float("inf") if s_max == 0.0 or eff_rank < n else float(s_max / s_vals[keep][-1])

    dof = max(m - eff_rank, 1)
    rss = float(np.dot(r_opt, r_opt))
    sigma2 = rss / dof

    inv_s2 = np.zeros_like(s_vals)
    inv_s2[keep] = 1.0 / (s_vals[keep] ** 2)
    cov = (vt.T * inv_s2) @ vt * sigma2
    std_err = np.sqrt(np.maximum(np.diag(cov), 0.0))

    rel_pct = tuple(float(100.0 * std_err[i] / max(abs(float(x[i])), 1e-12)) for i in range(n))

    warning: str | None = None
    if eff_rank < n:
        warning = (
            f"Posto deficiente ({eff_rank}/{n}): direcao nao identificavel "
            "no conjunto de residuos atual."
        )
    elif cond > cond_warn_threshold:
        warning = f"Condicionamento elevado (cond(J)={cond:.2e}): parametros fortemente colineares."

    return JacobianUncertaintyReport(
        parameter_names=parameter_names,
        estimates=tuple(float(v) for v in x),
        std_errors=tuple(float(v) for v in std_err),
        rel_std_pct=rel_pct,
        condition_number=cond,
        effective_rank=eff_rank,
        residual_sigma=float(np.sqrt(sigma2)),
        collinear_warning=warning,
    )
