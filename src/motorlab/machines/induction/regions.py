"""Regiões de operação do motor de indução (Apostila, Seção 1.5).

A região depende SÓ do escorregamento:
    s < 0        gerador (eixo acima da velocidade síncrona)
    s = 0        síncrona (sem torque)
    0 < s < 1    motor
    s = 1        rotor parado (condição de partida)
    s > 1        frenagem por contracorrente (eixo contra o campo)
"""

from __future__ import annotations

from enum import Enum

_EPS = 1e-9  # tolerância para reconhecer s = 0 e s = 1 em ponto flutuante


class Region(Enum):
    GENERATOR = "gerador"
    SYNCHRONOUS = "síncrona"
    MOTOR = "motor"
    STANDSTILL = "rotor parado"
    BRAKING = "frenagem"


def classify_slip(slip: float) -> Region:
    """Devolve a região de operação para um escorregamento escalar."""
    if slip < -_EPS:
        return Region.GENERATOR
    if abs(slip) <= _EPS:
        return Region.SYNCHRONOUS
    if abs(slip - 1.0) <= _EPS:
        return Region.STANDSTILL
    if slip < 1.0:
        return Region.MOTOR
    return Region.BRAKING
