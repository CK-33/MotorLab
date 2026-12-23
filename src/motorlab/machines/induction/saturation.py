"""Saturacao magnetica nao linear opcional Xm(Im) (M25).

Implementa uma curva suave de saturacao magnetica::

    Xm(Im) = Xm_unsat / (1 + (Im / I_sat) ** k)

e resolve o ponto de operacao do circuito equivalente por iteracao de ponto
fixo sub-relaxada (autoconsistencia entre E_gap, Im e Xm).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SaturationCurve:
    """Modelo analitico suave de saturacao magnetizante Xm(Im)."""

    xm_unsat_ohm: float
    i_sat_a: float
    exponent: float = 2.0

    def __post_init__(self) -> None:
        if self.xm_unsat_ohm <= 0.0:
            raise ValueError("xm_unsat_ohm deve ser > 0.")
        if self.i_sat_a <= 0.0:
            raise ValueError("i_sat_a deve ser > 0.")
        if self.exponent < 1.0:
            raise ValueError("exponent deve ser >= 1.0.")

    def factor(self, i_mag_a: float) -> float:
        """Retorna fator de saturacao Xm(Im) / Xm_unsat em (0, 1]."""
        i_eff = max(0.0, float(i_mag_a))
        return 1.0 / (1.0 + (i_eff / self.i_sat_a) ** self.exponent)

    def xm_ohm(self, i_mag_a: float) -> float:
        """Retorna reatancia de magnetizacao saturada Xm(Im) (ohm)."""
        return self.xm_unsat_ohm * self.factor(i_mag_a)

    @classmethod
    def from_rated_point(
        cls,
        *,
        xm_rated_ohm: float,
        i_mag_rated_a: float,
        sat_factor_at_rated: float = 0.88,
        exponent: float = 2.0,
    ) -> SaturationCurve:
        """Calibra curva a partir do fator de saturacao no ponto nominal."""
        if not (0.3 < sat_factor_at_rated < 1.0):
            raise ValueError("sat_factor_at_rated deve estar em (0.3, 1.0).")
        if xm_rated_ohm <= 0.0 or i_mag_rated_a <= 0.0:
            raise ValueError("xm_rated_ohm e i_mag_rated_a devem ser > 0.")
        xm_unsat = xm_rated_ohm / sat_factor_at_rated
        ratio = (1.0 / sat_factor_at_rated) - 1.0
        i_sat = i_mag_rated_a / (ratio ** (1.0 / exponent))
        return cls(xm_unsat_ohm=xm_unsat, i_sat_a=i_sat, exponent=exponent)


@dataclass(frozen=True)
class SaturatedPoint:
    """Ponto de operacao autoconsistente sob saturacao magnetica."""

    converged: bool
    iterations: int
    v_line_v: float
    slip: float
    xm_ohm: float
    xm_ratio: float
    i_mag_a: float
    e_gap_v: float
    current_a: float
    torque_nm: float
    power_factor: float


def solve_saturated_operating_point(
    *,
    v_line_v: float,
    freq_hz: float,
    poles: int,
    r1_ohm: float,
    x1_ohm: float,
    r2_ohm: float,
    x2_ohm: float,
    curve: SaturationCurve,
    slip: float,
    relax: float = 0.5,
    tol: float = 1e-7,
    max_iter: int = 80,
) -> SaturatedPoint:
    """Resolve Xm(Im) acoplado ao circuito equivalente por ponto fixo."""
    if v_line_v <= 0.0 or freq_hz <= 0.0 or poles < 2 or poles % 2 != 0:
        raise ValueError("Dados nominais invalidos.")
    if not (0.0 < relax <= 1.0):
        raise ValueError("relax deve estar em (0, 1].")

    s_eff = float(np.clip(slip, 1e-6, 1.5))
    v_ph = v_line_v / math.sqrt(3.0)
    omega_s = 4.0 * math.pi * freq_hz / poles
    z1 = complex(r1_ohm, x1_ohm)
    z2 = complex(r2_ohm / s_eff, x2_ohm)

    xm = curve.xm_unsat_ohm
    converged = False
    iters = 0
    i_mag = 0.0
    e_gap_mag = 0.0
    i1_mag = 0.0
    t_em = 0.0
    pf = 0.0

    for k in range(1, max_iter + 1):
        iters = k
        zm = complex(0.0, xm)
        z_par = (zm * z2) / (zm + z2)
        z_in = z1 + z_par
        i1_c = v_ph / z_in
        e_gap_c = i1_c * z_par
        e_gap_mag = abs(e_gap_c)
        i_mag = e_gap_mag / xm
        xm_target = curve.xm_ohm(i_mag)
        xm_next = (1.0 - relax) * xm + relax * xm_target

        i1_mag = abs(i1_c)
        p_ag = 3.0 * (e_gap_mag**2) * (1.0 / z2).real
        t_em = p_ag / omega_s
        pf = float(z_in.real / abs(z_in))

        if abs(xm_next - xm) / max(xm, 1e-12) < tol:
            xm = xm_next
            converged = True
            break
        xm = xm_next

    return SaturatedPoint(
        converged=converged,
        iterations=iters,
        v_line_v=v_line_v,
        slip=s_eff,
        xm_ohm=xm,
        xm_ratio=xm / curve.xm_unsat_ohm,
        i_mag_a=i_mag,
        e_gap_v=e_gap_mag,
        current_a=i1_mag,
        torque_nm=t_em,
        power_factor=pf,
    )


def sweep_no_load_saturation(
    *,
    v_lines_v: list[float],
    freq_hz: float,
    poles: int,
    r1_ohm: float,
    x1_ohm: float,
    r2_ohm: float,
    x2_ohm: float,
    curve: SaturationCurve,
    slip_no_load: float = 0.002,
) -> tuple[list[float], list[float]]:
    """Compara I0 linear vs. I0 saturado em varredura de tensao."""
    i0_linear: list[float] = []
    i0_sat: list[float] = []
    linear_curve = SaturationCurve(xm_unsat_ohm=curve.xm_unsat_ohm, i_sat_a=1e12, exponent=2.0)
    for v_l in v_lines_v:
        p_lin = solve_saturated_operating_point(
            v_line_v=v_l,
            freq_hz=freq_hz,
            poles=poles,
            r1_ohm=r1_ohm,
            x1_ohm=x1_ohm,
            r2_ohm=r2_ohm,
            x2_ohm=x2_ohm,
            curve=linear_curve,
            slip=slip_no_load,
        )
        p_sat = solve_saturated_operating_point(
            v_line_v=v_l,
            freq_hz=freq_hz,
            poles=poles,
            r1_ohm=r1_ohm,
            x1_ohm=x1_ohm,
            r2_ohm=r2_ohm,
            x2_ohm=x2_ohm,
            curve=curve,
            slip=slip_no_load,
        )
        i0_linear.append(p_lin.current_a)
        i0_sat.append(p_sat.current_a)
    return i0_linear, i0_sat
