"""Análise de conjugado-velocidade e busca numérica de extremos estacionários.

Técnicas computacionais empregadas:
1. Formulação racional ``T_em(s) = K * N(s) / D(s)`` em termos de ``Y_r(s)``.
2. Grade híbrida log-linear para capturar simultaneamente picos estreitos em
   baixo escorregamento (motores IE3/IE4) e máximos amplos em ``s ~ 0.2 .. 2.0``.
3. Regra do quociente reduzida ``g(s) = N'(s) D(s) - N(s) D'(s) = 0`` (elimina
   divisão por ``D(s)^2``) com derivadas por diferença central e passo ótimo
   ``h(s) = eps^(1/3) * max(|s|, s_floor)`` limitado a ``0.5 * |s|``.
4. Refinamento de cada mudança de sinal de ``g(s)`` via método de Brent
   (``scipy.optimize.brentq``), com convergência superlinear garantida.

Preserva também os adaptadores v1 (``sync_omega``, ``torque_of_speed``) para
compatibilidade com ``core.operating``, ``starting``, ``report`` e UI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq

from motorlab.core.units import rpm_to_rad_s

from .circuit import InductionCircuitParams, solve_sweep
from .params import InductionMotor, Supply
from .thevenin import thevenin_torque

Regime = Literal["motoring", "generating", "both"]
ExtremumKind = Literal["max", "min", "inflection"]

_EPS_CBRT = float(np.finfo(np.float64).eps) ** (1.0 / 3.0)
_DEFAULT_S_FLOOR = 1e-4


@dataclass(frozen=True)
class TorqueExtremum:
    """Ponto estacionário ``T_em'(s*) = 0`` da curva conjugado-velocidade."""

    slip: float
    speed_rpm: float
    torque_em: float
    kind: ExtremumKind
    derivative_residual: float
    iterations: int
    converged: bool
    is_interior: bool = True


def build_hybrid_slip_grid(
    s_min: float = 1e-5,
    s_split: float = 0.1,
    s_max: float = 2.0,
    n_log: int = 150,
    n_lin: int = 250,
    include_zero: bool = False,
) -> NDArray[np.float64]:
    """Constrói grade híbrida estritamente crescente combinando ``geomspace`` e ``linspace``.

    O segmento logarítmico resolve transições rápidas próximas ao sincronismo
    (motores de alto rendimento com ``s_n ~ 0.005``), enquanto o segmento linear
    mantém amostragem uniforme em regiões de alto escorregamento e partida.
    """
    if not (0.0 < s_min < s_split < s_max):
        raise ValueError(
            f"Exige-se 0 < s_min < s_split < s_max; recebido ({s_min}, {s_split}, {s_max})."
        )
    if n_log < 2 or n_lin < 2:
        raise ValueError("n_log e n_lin devem ser >= 2.")

    log_part = np.geomspace(s_min, s_split, n_log, endpoint=False, dtype=np.float64)
    lin_part = np.linspace(s_split, s_max, n_lin, dtype=np.float64)
    grid = np.concatenate([log_part, lin_part])
    if include_zero:
        grid = np.concatenate([np.array([0.0], dtype=np.float64), grid])
    return grid


def _torque_ratio_components(
    params: InductionCircuitParams, s: float | NDArray[np.float64]
) -> tuple[float | NDArray[np.float64], float | NDArray[np.float64], float]:
    """Retorna ``(N(s), D(s), K)`` tais que ``T_em(s) = K * N(s) / D(s)``.

    Com ``N(s) = Re{Y_r(s)}``, ``D(s) = |1 + Z_th * Y_r(s)|^2`` e
    ``K = m * |V_th|^2 / omega_s``.
    """
    th = params.thevenin
    k_const = params.phases * (th.v_th_mag**2) / params.omega_s
    y_r = params.rotor.admittance(s)
    denom_c = 1.0 + th.z_th * y_r

    if np.ndim(s) == 0:
        y_c = complex(y_r)
        d_c = complex(denom_c)
        n_val = float(y_c.real)
        d_val = float(d_c.real * d_c.real + d_c.imag * d_c.imag)
        return n_val, d_val, k_const

    n_arr = np.asarray(np.real(y_r), dtype=np.float64)
    d_arr = np.asarray(np.real(denom_c) ** 2 + np.imag(denom_c) ** 2, dtype=np.float64)
    return n_arr, d_arr, k_const


def torque_from_admittance(
    params: InductionCircuitParams, s: float | NDArray[np.float64]
) -> float | NDArray[np.float64]:
    """Avalia ``T_em(s) = K * N(s) / D(s)`` [N·m] diretamente a partir de ``Y_r(s)``."""
    n_val, d_val, k_const = _torque_ratio_components(params, s)
    return k_const * (n_val / d_val)


def _central_step(
    s: float | NDArray[np.float64],
    s_floor: float = _DEFAULT_S_FLOOR,
    rel_step: float = _EPS_CBRT,
) -> float | NDArray[np.float64]:
    """Passo adaptativo ótimo ``O(eps^(1/3))`` para diferença central sem cruzar ``s = 0``."""
    if np.ndim(s) == 0:
        s_val = float(s)
        base_h = rel_step * max(abs(s_val), s_floor)
        if s_val == 0.0:
            return base_h
        return min(base_h, 0.5 * abs(s_val))

    s_arr = np.asarray(s, dtype=np.float64)
    base_h_arr = rel_step * np.maximum(np.abs(s_arr), s_floor)
    return np.where(s_arr == 0.0, base_h_arr, np.minimum(base_h_arr, 0.5 * np.abs(s_arr)))


def quotient_rule_derivative_numerator(
    params: InductionCircuitParams,
    s: float | NDArray[np.float64],
    s_floor: float = _DEFAULT_S_FLOOR,
    rel_step: float = _EPS_CBRT,
) -> float | NDArray[np.float64]:
    """Calcula ``g(s) = N'(s) D(s) - N(s) D'(s)`` por diferença central.

    Como ``T_em(s) = K * N(s)/D(s)`` com ``K > 0`` e ``D(s) > 0``, os zeros de
    ``g(s)`` coincidem exatamente com os pontos estacionários ``T_em'(s) = 0``,
    evitando o mal-condicionamento da divisão por ``D(s)^2``.
    """
    h = _central_step(s, s_floor=s_floor, rel_step=rel_step)
    n_0, d_0, _ = _torque_ratio_components(params, s)
    n_p, d_p, _ = _torque_ratio_components(params, s + h)
    n_m, d_m, _ = _torque_ratio_components(params, s - h)

    dn = (n_p - n_m) / (2.0 * h)
    dd = (d_p - d_m) / (2.0 * h)
    return dn * d_0 - n_0 * dd


def _classify_extremum(g_left: float, g_right: float) -> ExtremumKind:
    """Classifica ponto estacionário pelo sinal de ``g(s)`` à esquerda e à direita."""
    if g_left > 0.0 and g_right < 0.0:
        return "max"
    if g_left < 0.0 and g_right > 0.0:
        return "min"
    return "inflection"


def _search_single_branch(
    params: InductionCircuitParams,
    grid: NDArray[np.float64],
    xtol: float,
    rtol: float,
    maxiter: int,
) -> list[TorqueExtremum]:
    """Detecta mudanças de sinal de ``g(s)`` na grade e refina com ``brentq``."""
    g_vals = np.asarray(quotient_rule_derivative_numerator(params, grid), dtype=np.float64)

    def g_scalar(s_val: float) -> float:
        return float(quotient_rule_derivative_numerator(params, s_val))

    raw_extrema: list[TorqueExtremum] = []
    for idx in range(len(grid) - 1):
        a = float(grid[idx])
        b = float(grid[idx + 1])
        ga = float(g_vals[idx])
        gb = float(g_vals[idx + 1])

        if ga == 0.0:
            g_left = float(g_vals[idx - 1]) if idx > 0 else ga
            kind = _classify_extremum(g_left, gb)
            t_val = float(torque_from_admittance(params, a))
            raw_extrema.append(
                TorqueExtremum(
                    slip=a,
                    speed_rpm=(1.0 - a) * params.n_sync_rpm,
                    torque_em=t_val,
                    kind=kind,
                    derivative_residual=ga,
                    iterations=0,
                    converged=True,
                    is_interior=True,
                )
            )
            continue

        if ga * gb < 0.0:
            root, info = brentq(
                g_scalar, a, b, xtol=xtol, rtol=rtol, maxiter=maxiter, full_output=True
            )
            s_star = float(root)
            g_res = g_scalar(s_star)
            t_star = float(torque_from_admittance(params, s_star))
            kind = _classify_extremum(ga, gb)
            raw_extrema.append(
                TorqueExtremum(
                    slip=s_star,
                    speed_rpm=(1.0 - s_star) * params.n_sync_rpm,
                    torque_em=t_star,
                    kind=kind,
                    derivative_residual=g_res,
                    iterations=int(info.iterations),
                    converged=bool(info.converged),
                    is_interior=True,
                )
            )

    if len(grid) > 1 and float(g_vals[-1]) == 0.0:
        s_end = float(grid[-1])
        t_end = float(torque_from_admittance(params, s_end))
        raw_extrema.append(
            TorqueExtremum(
                slip=s_end,
                speed_rpm=(1.0 - s_end) * params.n_sync_rpm,
                torque_em=t_end,
                kind="inflection",
                derivative_residual=0.0,
                iterations=0,
                converged=True,
                is_interior=False,
            )
        )

    # Deduplica raízes eventualmente tocadas em ambos os lados de um nó da grade.
    deduped: list[TorqueExtremum] = []
    for ext in sorted(raw_extrema, key=lambda item: item.slip):
        if deduped and abs(ext.slip - deduped[-1].slip) <= 1e-9:
            if abs(ext.derivative_residual) < abs(deduped[-1].derivative_residual):
                deduped[-1] = ext
        else:
            deduped.append(ext)
    return deduped


def find_stationary_extrema(
    params: InductionCircuitParams,
    s_min: float = 1e-5,
    s_split: float = 0.1,
    s_max: float = 2.0,
    n_log: int = 150,
    n_lin: int = 250,
    regime: Regime = "motoring",
    xtol: float = 1e-12,
    rtol: float = 1e-12,
    maxiter: int = 100,
) -> list[TorqueExtremum]:
    """Encontra todos os extremos estacionários ``T_em'(s) = 0`` no regime escolhido."""
    if regime not in ("motoring", "generating", "both"):
        raise ValueError(f"regime inválido: {regime!r}. Use 'motoring', 'generating' ou 'both'.")

    pos_grid = build_hybrid_slip_grid(
        s_min=s_min, s_split=s_split, s_max=s_max, n_log=n_log, n_lin=n_lin
    )
    results: list[TorqueExtremum] = []

    if regime in ("generating", "both"):
        neg_grid = -pos_grid[::-1]
        results.extend(_search_single_branch(params, neg_grid, xtol, rtol, maxiter))
    if regime in ("motoring", "both"):
        results.extend(_search_single_branch(params, pos_grid, xtol, rtol, maxiter))

    return sorted(results, key=lambda item: item.slip)


def breakdown_torque(
    params: InductionCircuitParams,
    regime: Literal["motoring", "generating"] = "motoring",
    s_min: float = 1e-5,
    s_split: float = 0.1,
    s_max_search: float = 2.0,
    max_expansion: float = 50.0,
    restrict_to_unit_slip: bool = False,
    n_log: int = 150,
    n_lin: int = 250,
    xtol: float = 1e-12,
    rtol: float = 1e-12,
) -> TorqueExtremum:
    """Determina o conjugado máximo (``T_max, s_max``) no modo motor ou gerador.

    No modo motor busca o maior ``T_em(s)`` em ``s > 0``; no modo gerador busca
    o extremo mais negativo (maior ``|T_em(s)|``) em ``s < 0``. Caso o pico esteja
    além de ``s_max_search``, amplia o limite automaticamente até ``max_expansion``.
    """
    if regime not in ("motoring", "generating"):
        raise ValueError("regime deve ser 'motoring' ou 'generating'.")

    current_max = float(s_max_search)
    if restrict_to_unit_slip and regime == "motoring":
        current_max = min(current_max, 1.0)
        s_split_eff = min(s_split, 0.5 * current_max)
        extrema = find_stationary_extrema(
            params,
            s_min=s_min,
            s_split=s_split_eff,
            s_max=current_max,
            n_log=n_log,
            n_lin=n_lin,
            regime="motoring",
            xtol=xtol,
            rtol=rtol,
        )
        peaks = [e for e in extrema if e.kind == "max"]
        t_start = float(torque_from_admittance(params, 1.0))
        boundary = TorqueExtremum(
            slip=1.0,
            speed_rpm=0.0,
            torque_em=t_start,
            kind="max",
            derivative_residual=float(quotient_rule_derivative_numerator(params, 1.0)),
            iterations=0,
            converged=True,
            is_interior=False,
        )
        if not peaks:
            return boundary
        best_peak = max(peaks, key=lambda e: e.torque_em)
        return best_peak if best_peak.torque_em >= boundary.torque_em else boundary

    while True:
        extrema = find_stationary_extrema(
            params,
            s_min=s_min,
            s_split=min(s_split, 0.5 * current_max),
            s_max=current_max,
            n_log=n_log,
            n_lin=n_lin,
            regime=regime,
            xtol=xtol,
            rtol=rtol,
        )
        if regime == "motoring":
            candidates = [e for e in extrema if e.kind == "max"]
            if candidates:
                return max(candidates, key=lambda e: e.torque_em)
        else:
            candidates = [e for e in extrema if e.kind == "min"]
            if candidates:
                return min(candidates, key=lambda e: e.torque_em)

        if current_max >= max_expansion:
            s_bound = current_max if regime == "motoring" else -current_max
            return TorqueExtremum(
                slip=s_bound,
                speed_rpm=(1.0 - s_bound) * params.n_sync_rpm,
                torque_em=float(torque_from_admittance(params, s_bound)),
                kind="max" if regime == "motoring" else "min",
                derivative_residual=float(quotient_rule_derivative_numerator(params, s_bound)),
                iterations=0,
                converged=True,
                is_interior=False,
            )
        current_max = min(current_max * 2.5, max_expansion)


def starting_torque(params: InductionCircuitParams) -> float:
    """Retorna o conjugado eletromagnético de partida (``s = 1``) [N·m]."""
    return float(torque_from_admittance(params, 1.0))


def torque_speed_curve(
    params: InductionCircuitParams,
    s_min: float = 0.0,
    s_max: float = 1.0,
    s_split: float = 0.1,
    n_log: int = 120,
    n_lin: int = 200,
) -> dict[str, NDArray[np.float64] | NDArray[np.complex128]]:
    """Gera a curva completa amostrada em grade híbrida log-linear."""
    if s_min < 0.0:
        raise ValueError("Para torque_speed_curve use s_min >= 0.0.")
    if s_min == 0.0:
        slips = build_hybrid_slip_grid(
            s_min=1e-5,
            s_split=min(s_split, 0.5 * s_max),
            s_max=s_max,
            n_log=n_log,
            n_lin=n_lin,
            include_zero=True,
        )
    else:
        slips = build_hybrid_slip_grid(
            s_min=s_min,
            s_split=min(s_split, 0.5 * (s_min + s_max)),
            s_max=s_max,
            n_log=n_log,
            n_lin=n_lin,
            include_zero=False,
        )
    return solve_sweep(params, slips)


# --- Adaptadores v1 para core.operating / starting / report / app ------------


def sync_omega(motor: InductionMotor, supply: Supply) -> float:
    """Velocidade síncrona mecânica, em rad/s (interface v1)."""
    return float(rpm_to_rad_s(motor.sync_speed_rpm(supply)))


def torque_of_speed(motor: InductionMotor, supply: Supply):
    """Devolve a função ω (rad/s) → τ eletromagnético (N·m) para a alimentação dada."""
    omega_s = sync_omega(motor, supply)

    def torque(omega):
        s = 1.0 - np.asarray(omega, dtype=float) / omega_s
        return thevenin_torque(motor, supply, s)

    return torque
