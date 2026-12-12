"""Equivalente de Thévenin e curva torque–escorregamento (Apostila, Seção 2.4).

Uma segunda rota, independente de circuit.solve_point, para o mesmo torque.
Os testes exigem que as duas coincidam em qualquer s.
"""

from __future__ import annotations

import math

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .params import InductionMotor, Supply


def thevenin_equivalent(motor: InductionMotor, supply: Supply):
    """VTh e ZTh vistos pelo ramo do rotor (Eqs. 2.4 e 2.5).

    São equivalentes MATEMÁTICOS: não existem como pontos físicos da máquina.
    """
    p = motor.params
    z1 = p.r1 + 1j * p.x1
    zm = 1j * p.xm
    v_th = supply.phase_voltage * zm / (z1 + zm)
    z_th = z1 * zm / (z1 + zm)
    return v_th, z_th


def thevenin_torque(motor: InductionMotor, supply: Supply, slip):
    """τ_ind(s) pela Eq. 2.7, em N·m. Aceita s escalar ou array.

    A Eq. 2.7 tem R'2/s e explodiria em s = 0. Multiplicando numerador e
    denominador por s², a forma abaixo é equivalente e finita em todo s.
    """
    scalar = np.ndim(slip) == 0
    s = np.asarray(slip, dtype=float)
    p = motor.params
    v_th, z_th = thevenin_equivalent(motor, supply)
    omega_s = rpm_to_rad_s(motor.sync_speed_rpm(supply))

    num = 3.0 * abs(v_th) ** 2 * p.r2 * s
    den = omega_s * ((s * z_th.real + p.r2) ** 2 + (s * (z_th.imag + p.x2)) ** 2)
    torque = num / den
    return torque.item() if scalar else torque


def max_torque(motor: InductionMotor, supply: Supply):
    """(s_max, T_max) pelas Eqs. 2.8 e 2.9 (transferência máxima de potência)."""
    p = motor.params
    v_th, z_th = thevenin_equivalent(motor, supply)
    omega_s = rpm_to_rad_s(motor.sync_speed_rpm(supply))
    k = math.hypot(z_th.real, z_th.imag + p.x2)
    s_max = p.r2 / k
    t_max = 3.0 * abs(v_th) ** 2 / (2.0 * omega_s * (z_th.real + k))
    return s_max, t_max


def starting_torque(motor: InductionMotor, supply: Supply) -> float:
    """Torque com o rotor parado (s = 1)."""
    return thevenin_torque(motor, supply, 1.0)
