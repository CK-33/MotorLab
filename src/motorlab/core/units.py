"""Conversões de unidade.

Regra do projeto: internamente tudo em SI (rad/s, N·m, W, V, A, Ω).
rpm só existe na entrada e na saída; é aqui que a conversão acontece.
Funciona com números e com arrays do NumPy.
"""

from __future__ import annotations

import math


def rpm_to_rad_s(n_rpm):
    """ω = 2π·n/60 (Apostila, Convenções)."""
    return 2.0 * math.pi * n_rpm / 60.0


def rad_s_to_rpm(omega):
    """n = 60·ω/(2π)."""
    return 60.0 * omega / (2.0 * math.pi)
