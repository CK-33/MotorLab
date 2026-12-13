"""Dinâmica mecânica do eixo (Apostila, Seção 6.3).

    J·dω/dt = τm(ω, t) − τL(ω)                                   (Eq. 6.2)

Integra a equação do movimento com Runge-Kutta de 4ª ordem e passo fixo.
Genérico: não sabe de que tipo de motor vem τm. Aproximação quase estática:
usa o torque de regime permanente, sem os transitórios eletromagnéticos.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Acceleration:
    t: np.ndarray  # s
    omega: np.ndarray  # rad/s
    motor_torque: np.ndarray  # N·m
    load_torque: np.ndarray  # N·m
    reached: bool  # True se atingiu omega_stop dentro de t_max

    def time_to(self, omega_target: float) -> float:
        """Primeiro instante em que a velocidade atinge omega_target (NaN se nunca)."""
        above = np.where(self.omega >= omega_target)[0]
        if len(above) == 0:
            return float("nan")
        k = int(above[0])
        if k == 0:
            return float(self.t[0])
        w0, w1 = self.omega[k - 1], self.omega[k]
        frac = (omega_target - w0) / (w1 - w0)
        return float(self.t[k - 1] + frac * (self.t[k] - self.t[k - 1]))


def simulate_acceleration(
    motor_torque,
    load,
    inertia: float,
    omega_stop: float,
    t_max: float = 30.0,
    dt: float = 1e-3,
    omega0: float = 0.0,
) -> Acceleration:
    """Acelera a partir de omega0 até omega_stop (ou até t_max).

    motor_torque(omega, t) e load(omega) devolvem N·m. inertia é o momento de
    inércia TOTAL referido ao eixo do motor, em kg·m² (motor + carga refletida).
    """
    if inertia <= 0 or dt <= 0 or t_max <= 0:
        raise ValueError("inertia, dt e t_max devem ser positivos")

    def accel(w, t):
        return (float(motor_torque(w, t)) - float(load(w))) / inertia

    t, w = 0.0, float(omega0)
    ts, ws = [t], [w]
    reached = w >= omega_stop
    # Se não há torque acelerante na partida, o motor não sai do lugar.
    if not reached and accel(w, t) <= 0.0:
        reached = False
    else:
        while t < t_max and not reached:
            k1 = accel(w, t)
            k2 = accel(w + 0.5 * dt * k1, t + 0.5 * dt)
            k3 = accel(w + 0.5 * dt * k2, t + 0.5 * dt)
            k4 = accel(w + dt * k3, t + dt)
            w += dt * (k1 + 2 * k2 + 2 * k3 + k4) / 6.0
            t += dt
            ts.append(t)
            ws.append(w)
            reached = w >= omega_stop

    t_arr, w_arr = np.array(ts), np.array(ws)
    tm = np.array([float(motor_torque(wi, ti)) for wi, ti in zip(w_arr, t_arr, strict=True)])
    tl = np.array([float(load(wi)) for wi in w_arr])
    return Acceleration(t_arr, w_arr, tm, tl, reached)
