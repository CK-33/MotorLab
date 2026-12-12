"""Ponto de operação a partir da velocidade do eixo (requisitos A1 a A5).

Entrada: motor, alimentação e velocidade do eixo em rpm (negativa = eixo girando
contra o campo). Saída: velocidades, polos, escorregamento, frequência do rotor,
região de operação, potências e um veredito em uma frase.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .circuit import CircuitPoint, rotor_frequency, slip_from_speed, solve_point
from .params import InductionMotor, Supply
from .regions import Region, classify_slip


def _num(x: float, digits: int = 1) -> str:
    """Formata com vírgula decimal."""
    return f"{x:.{digits}f}".replace(".", ",")


@dataclass(frozen=True)
class OperatingPoint:
    speed_rpm: float
    sync_speed_rpm: float
    poles: int
    pole_pairs: int
    frequency: float  # frequência do estator (Hz)
    omega_sync: float  # velocidade síncrona mecânica (rad/s)
    omega_mech: float  # velocidade mecânica do eixo (rad/s)
    slip: float
    rotor_frequency: float  # Hz
    region: Region
    circuit: CircuitPoint
    q_var: float  # potência reativa absorvida (var); positiva = indutiva

    def verdict(self) -> str:
        """Frase que diz, para ESTE ponto, como a máquina está se comportando."""
        c = self.circuit
        head = (
            f"Com {_num(self.speed_rpm, 0)} rpm (n_s = {_num(self.sync_speed_rpm, 0)} rpm, "
            f"s = {_num(self.slip * 100, 2)} %): "
        )
        kw_in = c.p_in / 1e3
        kw_conv = c.p_conv / 1e3
        kw_rcl = c.p_rcl / 1e3
        kvar = self.q_var / 1e3

        if self.region is Region.MOTOR:
            return head + (
                f"MOTOR. Absorve {_num(kw_in)} kW da rede, converte {_num(kw_conv)} kW "
                f"em potência mecânica e dissipa {_num(kw_rcl)} kW no rotor."
            )
        if self.region is Region.GENERATOR:
            if c.p_in < 0:
                return head + (
                    f"GERADOR. O eixo está acima da síncrona: recebe {_num(-kw_conv)} kW "
                    f"mecânicos, devolve {_num(-kw_in)} kW à rede e ainda absorve "
                    f"{_num(kvar)} kvar para magnetizar."
                )
            return head + (
                f"GERADOR no limite. Converte {_num(-kw_conv)} kW mecânicos em elétricos, "
                f"mas ainda absorve {_num(kw_in)} kW líquidos da rede para cobrir as "
                f"perdas no cobre do estator."
            )
        if self.region is Region.BRAKING:
            return head + (
                f"FRENAGEM por contracorrente. O eixo gira contra o campo: absorve "
                f"{_num(kw_in)} kW da rede e {_num(-kw_conv)} kW mecânicos, e dissipa "
                f"{_num(kw_rcl)} kW no rotor."
            )
        if self.region is Region.SYNCHRONOUS:
            return head + "SÍNCRONA. Sem torque; só circula a corrente de magnetização."
        return head + (
            f"ROTOR PARADO (partida). Corrente de {_num(c.i1_abs)} A e torque de "
            f"{_num(c.torque)} N·m."
        )


def operate_at_speed(motor: InductionMotor, supply: Supply, speed_rpm: float) -> OperatingPoint:
    """Resolve o ponto de operação para a velocidade do eixo dada (rpm)."""
    ns = motor.sync_speed_rpm(supply)
    s = float(slip_from_speed(speed_rpm, ns))
    pt = solve_point(motor, supply, s)
    v = supply.phase_voltage
    # Q = 3·Im(V·I*): positivo quando a corrente atrasa a tensão (indutivo).
    q = 3.0 * float(np.imag(v * np.conj(pt.i1)))
    return OperatingPoint(
        speed_rpm=float(speed_rpm),
        sync_speed_rpm=ns,
        poles=motor.poles,
        pole_pairs=motor.poles // 2,
        frequency=supply.frequency,
        omega_sync=rpm_to_rad_s(ns),
        omega_mech=rpm_to_rad_s(speed_rpm),
        slip=s,
        rotor_frequency=float(rotor_frequency(s, supply.frequency)),
        region=classify_slip(s),
        circuit=pt,
        q_var=q,
    )
