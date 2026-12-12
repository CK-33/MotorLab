"""Definição do motor: parâmetros do circuito, alimentação e número de polos.

Convenções (ARCHITECTURE.md, seção 3):
- grandezas por fase, em estrela equivalente (Vφ = V_linha/√3);
- rotor referido ao estator (r2, x2 correspondem a R'2, X'2 da Apostila);
- reatâncias na frequência nominal.
Estes dados NÃO dizem de onde os valores vieram (medida, inferida ou assumida);
a rastreabilidade entra num módulo próprio, depois.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class CircuitParameters:
    """Os cinco parâmetros do circuito equivalente (Figura 2.1), em ohms."""

    r1: float  # resistência do estator
    x1: float  # reatância de dispersão do estator
    xm: float  # reatância de magnetização
    r2: float  # resistência do rotor, referida ao estator (R'2)
    x2: float  # reatância de dispersão do rotor, referida (X'2)

    def __post_init__(self) -> None:
        for name in ("r1", "x1", "x2"):
            if getattr(self, name) < 0:
                raise ValueError(f"{name} não pode ser negativo")
        for name in ("xm", "r2"):
            if getattr(self, name) <= 0:
                raise ValueError(f"{name} deve ser positivo")


@dataclass(frozen=True)
class Supply:
    """Alimentação trifásica equilibrada."""

    v_line: float  # tensão de linha, V (eficaz)
    frequency: float  # frequência, Hz

    def __post_init__(self) -> None:
        if self.v_line <= 0 or self.frequency <= 0:
            raise ValueError("tensão e frequência devem ser positivas")

    @property
    def phase_voltage(self) -> float:
        """Vφ = V_linha/√3 (estrela equivalente)."""
        return self.v_line / math.sqrt(3.0)


@dataclass(frozen=True)
class InductionMotor:
    """Motor = parâmetros do circuito + número de polos."""

    params: CircuitParameters
    poles: int

    def __post_init__(self) -> None:
        if self.poles < 2 or self.poles % 2 != 0:
            raise ValueError("o número de polos deve ser par e >= 2")

    def sync_speed_rpm(self, supply: Supply) -> float:
        """n_s = 120·f/P (Eq. 1.4)."""
        return 120.0 * supply.frequency / self.poles
