"""Circuito equivalente por fase (Apostila, Tópicos 1 e 2).

Dado o escorregamento s, resolve o circuito da Figura 2.1 e devolve corrente,
potências e torque. Aceita s escalar ou array (para gerar curvas).

Um detalhe de projeto: o ramo do rotor tem impedância R'2/s + jX'2, que explode
em s = 0. Trabalhamos com a ADMITÂNCIA do ramo, Y2 = s/(R'2 + j·s·X'2), que é
finita em todo s (vale 0 em s = 0: ramo aberto). Assim o código não precisa
tratar o caso s = 0 à parte.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .params import InductionMotor, Supply

# --- Velocidades e escorregamento (Tópico 1) ---------------------------------


def slip_from_speed(speed_rpm, sync_rpm):
    """s = (ns − n)/ns (Eq. 1.5). Aceita rpm negativo (s > 1: contracorrente)."""
    return (sync_rpm - speed_rpm) / sync_rpm


def speed_from_slip(slip, sync_rpm):
    """n = (1 − s)·ns."""
    return (1.0 - slip) * sync_rpm


def rotor_frequency(slip, frequency):
    """f_r = s·f (Eq. 1.6): frequência elétrica das correntes do rotor."""
    return slip * frequency


# --- Solução do circuito (Tópico 2) ------------------------------------------


@dataclass(frozen=True)
class CircuitPoint:
    """Resultado do circuito em um escorregamento (por fase, exceto potências).

    Potências são TRIFÁSICAS, em W. Convenção de motor: potência elétrica
    absorvida é positiva; torque positivo no sentido do campo girante.
    Torque aqui é o ELETROMAGNÉTICO (Pag/ωs), não o de eixo.
    """

    slip: object
    speed_rpm: object
    v_phase: float  # tensão de fase aplicada (V, eficaz)
    i1: object  # corrente do estator, fasor complexo (A, eficaz)
    i2: object  # corrente do rotor referida, fasor complexo (A, eficaz)
    p_in: object  # potência ativa de entrada (W)
    p_cu1: object  # perda joule no estator (W)
    p_ag: object  # potência no entreferro (W)
    p_rcl: object  # perda joule no rotor, = s·Pag (W)
    p_conv: object  # potência mecânica convertida, = (1−s)·Pag (W)
    torque: object  # torque eletromagnético (N·m)

    @property
    def i1_abs(self):
        return np.abs(self.i1)

    @property
    def power_factor(self):
        """cos φ = P/S. Fica negativo quando a máquina devolve potência à rede."""
        return self.p_in / (3.0 * np.abs(self.i1) * self.v_phase)


def solve_point(motor: InductionMotor, supply: Supply, slip) -> CircuitPoint:
    """Resolve o circuito equivalente (Figura 2.1) para o escorregamento dado."""
    scalar = np.ndim(slip) == 0
    s = np.asarray(slip, dtype=float)
    p = motor.params
    v = supply.phase_voltage

    # Ramo do rotor como admitância (finita em s = 0).
    y2 = s / (p.r2 + 1j * s * p.x2)
    # Paralelo entre o ramo de magnetização (jXm) e o ramo do rotor.
    z_gap = 1.0 / (1.0 / (1j * p.xm) + y2)
    # Impedância vista dos terminais, por fase.
    z_in = p.r1 + 1j * p.x1 + z_gap

    i1 = v / z_in
    v_gap = i1 * z_gap  # tensão sobre o paralelo
    i2 = v_gap * y2

    p_in = 3.0 * np.real(v * np.conj(i1))
    p_cu1 = 3.0 * np.abs(i1) ** 2 * p.r1
    # Sem Rc, o paralelo só tem a perda do rotor: o que sobra é o entreferro.
    p_ag = p_in - p_cu1
    p_rcl = s * p_ag  # Eq. 2.2
    p_conv = (1.0 - s) * p_ag  # Eq. 2.2

    sync_rpm = motor.sync_speed_rpm(supply)
    omega_s = rpm_to_rad_s(sync_rpm)
    torque = p_ag / omega_s  # Eq. 2.3

    def out(x):
        return x.item() if scalar else x

    return CircuitPoint(
        slip=out(s),
        speed_rpm=out(speed_from_slip(s, sync_rpm)),
        v_phase=v,
        i1=out(i1),
        i2=out(i2),
        p_in=out(p_in),
        p_cu1=out(p_cu1),
        p_ag=out(p_ag),
        p_rcl=out(p_rcl),
        p_conv=out(p_conv),
        torque=out(torque),
    )
