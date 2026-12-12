"""Torque do motor de indução em função da velocidade mecânica.

Adapta o torque τ(s) do Thévenin à forma τ(ω) que o módulo genérico
core.operating espera. Aceita ω escalar ou array (rad/s).
"""

from __future__ import annotations

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .params import InductionMotor, Supply
from .thevenin import thevenin_torque


def sync_omega(motor: InductionMotor, supply: Supply) -> float:
    """Velocidade síncrona mecânica, em rad/s."""
    return float(rpm_to_rad_s(motor.sync_speed_rpm(supply)))


def torque_of_speed(motor: InductionMotor, supply: Supply):
    """Devolve a função ω (rad/s) → τ eletromagnético (N·m) para a alimentação dada."""
    omega_s = sync_omega(motor, supply)

    def torque(omega):
        s = 1.0 - np.asarray(omega, dtype=float) / omega_s
        return thevenin_torque(motor, supply, s)

    return torque
