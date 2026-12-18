"""Equivalente de Thévenin do estator e ramo magnetizante (circuito T).

A formulação usa ``1 / (1 + Z_1 Y_m)`` em vez de ``Z_m / (Z_1 + Z_m)``,
evitando operações com infinito mesmo no caso limite ``X_m -> inf`` (``Y_m = 0``).
Preserva também os auxiliares da v1 (``thevenin_equivalent``, ``thevenin_torque``,
``max_torque``, ``starting_torque``) para compatibilidade com os módulos existentes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .params import InductionMotor, Supply
from .rotor import SingleCage


@dataclass(frozen=True)
class TheveninEquivalent:
    """Parâmetros de Thévenin vistos a partir dos terminais do entreferro."""

    v_th: complex
    z_th: complex
    y_m: complex
    z_1: complex

    @property
    def r_th(self) -> float:
        """Resistência de Thévenin ``R_th`` [ohm]."""
        return float(self.z_th.real)

    @property
    def x_th(self) -> float:
        """Reatância de Thévenin ``X_th`` [ohm]."""
        return float(self.z_th.imag)

    @property
    def v_th_mag(self) -> float:
        """Módulo da tensão de Thévenin ``|V_th|`` [V]."""
        return abs(self.v_th)


def compute_thevenin(
    r1_ohm: float,
    x1_ohm: float,
    xm_ohm: float,
    v_phase_v: float,
    rc_ohm: float | None = None,
) -> TheveninEquivalent:
    r"""Calcula o equivalente de Thévenin ``(V_th, Z_th)`` visto do entreferro.

    Equações:

    .. math::

        Z_1 = R_1 + j X_1, \qquad Y_m = \frac{1}{R_c} - j \frac{1}{X_m}

        V_{th} = \frac{V_{ph}}{1 + Z_1 Y_m}, \qquad Z_{th} = \frac{Z_1}{1 + Z_1 Y_m}

    Parâmetros
    ----------
    r1_ohm : float
        Resistência de fase do estator ``R_1`` [ohm], >= 0.
    x1_ohm : float
        Reatância de dispersão de fase do estator ``X_1`` [ohm], >= 0.
    xm_ohm : float
        Reatância de magnetização ``X_m`` [ohm], > 0 (aceita ``math.inf``).
    v_phase_v : float
        Tensão eficaz de fase no estator ``V_ph`` [V], >= 0 (referência angular 0°).
    rc_ohm : float | None, optional
        Resistência equivalente de perdas no núcleo ``R_c`` [ohm] (``None`` ou ``inf``
        para omitir perdas no ferro).
    """
    r1 = float(r1_ohm)
    x1 = float(x1_ohm)
    xm = float(xm_ohm)
    v_ph = float(v_phase_v)

    if not math.isfinite(r1) or r1 < 0.0:
        raise ValueError(f"r1_ohm deve ser finito e >= 0; recebido {r1_ohm!r}.")
    if not math.isfinite(x1) or x1 < 0.0:
        raise ValueError(f"x1_ohm deve ser finito e >= 0; recebido {x1_ohm!r}.")
    if math.isnan(xm) or xm <= 0.0:
        raise ValueError(f"xm_ohm deve ser > 0 (ou inf); recebido {xm_ohm!r}.")
    if not math.isfinite(v_ph) or v_ph < 0.0:
        raise ValueError(f"v_phase_v deve ser finito e >= 0; recebido {v_phase_v!r}.")

    g_c = 0.0
    if rc_ohm is not None:
        rc = float(rc_ohm)
        if math.isnan(rc) or rc <= 0.0:
            raise ValueError(f"rc_ohm deve ser > 0 (ou None/inf); recebido {rc_ohm!r}.")
        g_c = 0.0 if math.isinf(rc) else 1.0 / rc

    b_m = 0.0 if math.isinf(xm) else -1.0 / xm
    y_m = complex(g_c, b_m)
    z_1 = complex(r1, x1)

    denom = 1.0 + z_1 * y_m
    if denom == 0.0:
        raise ValueError("Denominador nulo em 1 + Z_1 * Y_m; verifique os parâmetros.")

    v_th = complex(v_ph, 0.0) / denom
    z_th = z_1 / denom
    return TheveninEquivalent(v_th=v_th, z_th=z_th, y_m=y_m, z_1=z_1)


# --- Compatibilidade com chamadores v1 ---------------------------------------


def thevenin_equivalent(motor: InductionMotor, supply: Supply) -> tuple[complex, complex]:
    """VTh e ZTh vistos pelo ramo do rotor (Eqs. 2.4 e 2.5, interface v1)."""
    p = motor.params
    th = compute_thevenin(
        r1_ohm=p.r1,
        x1_ohm=p.x1,
        xm_ohm=p.xm,
        v_phase_v=supply.phase_voltage,
    )
    return th.v_th, th.z_th


def thevenin_torque(motor: InductionMotor, supply: Supply, slip):
    """τ_ind(s) pela formulação de Thévenin com Y_r(s), em N·m. Aceita s escalar ou array."""
    scalar = np.ndim(slip) == 0
    s = np.asarray(slip, dtype=float)
    p = motor.params
    v_th, z_th = thevenin_equivalent(motor, supply)
    omega_s = rpm_to_rad_s(motor.sync_speed_rpm(supply))

    rotor = SingleCage(r2_ohm=p.r2, x2_ohm=p.x2)
    y_r = rotor.admittance(s)
    denom = 1.0 + z_th * y_r
    k_const = 3.0 * (abs(v_th) ** 2) / omega_s
    torque = k_const * np.real(y_r) / (np.real(denom) ** 2 + np.imag(denom) ** 2)
    return float(torque) if scalar else torque


def max_torque(motor: InductionMotor, supply: Supply) -> tuple[float, float]:
    """(s_max, T_max) pelas Eqs. 2.8 e 2.9 (transferência máxima de potência, interface v1)."""
    p = motor.params
    v_th, z_th = thevenin_equivalent(motor, supply)
    omega_s = rpm_to_rad_s(motor.sync_speed_rpm(supply))
    k = math.hypot(z_th.real, z_th.imag + p.x2)
    s_max = p.r2 / k
    t_max = 3.0 * abs(v_th) ** 2 / (2.0 * omega_s * (z_th.real + k))
    return s_max, t_max


def starting_torque(motor: InductionMotor, supply: Supply) -> float:
    """Torque com o rotor parado (s = 1, interface v1)."""
    return float(thevenin_torque(motor, supply, 1.0))
