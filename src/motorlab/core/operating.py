"""Ponto de operação motor × carga, estabilidade e alcançabilidade (Seção 6.5).

Genérico: recebe duas funções τ(ω), a do motor e a da carga, e não sabe que tipo
de motor é. Três perguntas, nesta ordem:
  1. O motor parte? (τm > τL com o rotor parado)
  2. Onde as curvas se cruzam?
  3. Cada cruzamento é estável? e é ALCANÇÁVEL a partir do repouso?

Estável: dτm/dω < dτL/dω no cruzamento (Eq. 6.5). É sobre a DIFERENÇA das
inclinações, não só sobre o sinal da inclinação do motor.
Alcançável: é preciso τm > τL em todo o caminho a partir de ω = 0. Estabilidade
local não garante isso.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .units import rad_s_to_rpm


def _num(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


@dataclass(frozen=True)
class Crossing:
    omega: float  # rad/s
    speed_rpm: float
    torque: float  # N·m (valor comum a motor e carga)
    motor_slope: float  # dτm/dω
    load_slope: float  # dτL/dω
    stable: bool
    reachable: bool


@dataclass(frozen=True)
class LoadAnalysis:
    crossings: tuple[Crossing, ...]
    starts: bool
    starting_motor_torque: float
    starting_load_torque: float
    operating: Crossing | None  # o cruzamento em que o motor realmente se instala

    @property
    def starting_margin(self) -> float:
        """τm − τL com o rotor parado (negativa: o motor não parte)."""
        return self.starting_motor_torque - self.starting_load_torque

    def verdict(self) -> str:
        motor_t, load_t = self.starting_motor_torque, self.starting_load_torque
        if not self.starts:
            text = (
                f"O motor NÃO parte: com o rotor parado produz {_num(motor_t)} N·m e a carga "
                f"exige {_num(load_t)} N·m (faltam {_num(-self.starting_margin)} N·m)."
            )
            if self.crossings:
                parts = [
                    f"{_num(c.speed_rpm, 0)} rpm ({'estável' if c.stable else 'instável'})"
                    for c in self.crossings
                ]
                text += (
                    " As curvas se cruzam em "
                    + ", ".join(parts)
                    + ", mas nenhum desses pontos é alcançável a partir do repouso."
                )
            return text
        if self.operating is None:
            return (
                f"O motor parte (margem de {_num(self.starting_margin)} N·m), mas não há "
                f"cruzamento até a velocidade síncrona."
            )
        op = self.operating
        return (
            f"O motor parte (margem de {_num(self.starting_margin)} N·m no repouso) e se "
            f"estabiliza em {_num(op.speed_rpm, 0)} rpm, com {_num(op.torque)} N·m."
        )


def _bisect(net, lo: float, hi: float) -> float:
    f_lo = float(net(lo))
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        f_mid = float(net(mid))
        if (f_mid > 0) == (f_lo > 0):
            lo, f_lo = mid, f_mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def analyze_load(motor_torque, load, omega_max: float, n_grid: int = 20001) -> LoadAnalysis:
    """Analisa o motor contra a carga entre 0 e omega_max (rad/s)."""
    if omega_max <= 0:
        raise ValueError("omega_max deve ser positivo")

    def net(w):
        return np.asarray(motor_torque(w), dtype=float) - np.asarray(load(w), dtype=float)

    grid = np.linspace(0.0, omega_max, n_grid)
    values = net(grid)
    starts = bool(values[0] > 0)

    idx = np.where(np.sign(values[:-1]) != np.sign(values[1:]))[0]
    h = 1e-4 * omega_max
    crossings = []
    for k, i in enumerate(idx):
        w = _bisect(net, float(grid[i]), float(grid[i + 1]))
        d_motor = float((motor_torque(w + h) - motor_torque(w - h)) / (2 * h))
        d_load = float((load(w + h) - load(w - h)) / (2 * h))
        crossings.append(
            Crossing(
                omega=w,
                speed_rpm=float(rad_s_to_rpm(w)),
                torque=float(motor_torque(w)),
                motor_slope=d_motor,
                load_slope=d_load,
                stable=d_motor < d_load,
                reachable=starts and k == 0,
            )
        )

    operating = crossings[0] if (starts and crossings) else None
    return LoadAnalysis(
        crossings=tuple(crossings),
        starts=starts,
        starting_motor_torque=float(motor_torque(0.0)),
        starting_load_torque=float(load(0.0)),
        operating=operating,
    )


def min_net_torque(motor_torque, load, omega_from: float, omega_to: float, n: int = 20001):
    """(ω, margem) onde o torque acelerante τm − τL é mínimo no intervalo dado.

    Perto do ponto de operação a margem tende a zero; por isso o intervalo
    precisa terminar ANTES dele. O resultado depende da escolha de omega_to.
    """
    w = np.linspace(omega_from, omega_to, n)
    margin = np.asarray(motor_torque(w), dtype=float) - np.asarray(load(w), dtype=float)
    k = int(np.argmin(margin))
    return float(w[k]), float(margin[k])
