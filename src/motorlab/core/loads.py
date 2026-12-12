"""Perfis de carga mecânica (Apostila, Seção 6.4).

Cada carga é um objeto chamável: carga(omega) devolve o torque resistente em
N·m para a velocidade mecânica omega em rad/s (escalar ou array). Nada aqui
sabe qual é o tipo de motor: só mecânica.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


def _check_non_negative(**values: float) -> None:
    for name, value in values.items():
        if value < 0:
            raise ValueError(f"{name} não pode ser negativo")


def _check_positive(**values: float) -> None:
    for name, value in values.items():
        if value <= 0:
            raise ValueError(f"{name} deve ser positivo")


@dataclass(frozen=True)
class ConstantTorque:
    """τL = τ0. Esteiras, guindastes, extrusoras (atrito e peso)."""

    torque0: float

    def __post_init__(self) -> None:
        _check_non_negative(torque0=self.torque0)

    def __call__(self, omega):
        return np.full_like(np.asarray(omega, dtype=float), self.torque0)


@dataclass(frozen=True)
class QuadraticTorque:
    """τL = τn·(ω/ωn)². Ventiladores e bombas centrífugas (leis de afinidade)."""

    torque_rated: float
    omega_rated: float

    def __post_init__(self) -> None:
        _check_non_negative(torque_rated=self.torque_rated)
        _check_positive(omega_rated=self.omega_rated)

    def __call__(self, omega):
        w = np.asarray(omega, dtype=float)
        return self.torque_rated * (w / self.omega_rated) ** 2


@dataclass(frozen=True)
class StaticHeadPump:
    """τL = τ0 + k·ω², com k definido pelo torque nominal.

    Bomba com altura estática: a parcela constante τ0 existe mesmo com a bomba
    quase parada. Parametrizada por τ0 (estático), τn e ωn (nominais).
    """

    torque_static: float
    torque_rated: float
    omega_rated: float

    def __post_init__(self) -> None:
        _check_non_negative(torque_static=self.torque_static)
        _check_positive(omega_rated=self.omega_rated)
        if self.torque_rated < self.torque_static:
            raise ValueError("o torque nominal não pode ser menor que o estático")

    def __call__(self, omega):
        w = np.asarray(omega, dtype=float)
        k = (self.torque_rated - self.torque_static) / self.omega_rated**2
        return self.torque_static + k * w**2


@dataclass(frozen=True)
class ConstantPower:
    """τL = P/ω, limitado abaixo de omega_min.

    A forma 1/ω não vale até a velocidade zero (o torque seria infinito); abaixo
    de omega_min o torque fica no valor P/omega_min, imposto pela mecânica.
    Enroladeiras, fusos acima da velocidade-base.
    """

    power: float
    omega_min: float

    def __post_init__(self) -> None:
        _check_positive(power=self.power, omega_min=self.omega_min)

    def __call__(self, omega):
        w = np.asarray(omega, dtype=float)
        return self.power / np.maximum(w, self.omega_min)
