"""Balanço de potência, perdas e rendimento (Apostila, Tópico 4).

Cadeia de potências (Eqs. 4.1 a 4.4):
    Pent = Pcircuito + Pferro                (entrada nos terminais)
    Pag  = Pcircuito − Pecl                  (entreferro)
    Pconv = Pag − Prcl = (1 − s)·Pag         (mecânica convertida)
    Psai = Pconv − Patr+vent − Psup          (eixo)

Modelagem das perdas NÃO calculadas pelo circuito (as três são ASSUMIDAS):
- ferro: potência fixa, como um resistor nos terminais; a corrente de linha é a
  corrente do circuito mais a componente em fase Pferro/(3·Vφ);
- atrito e ventilação: potência fixa;
- suplementares: fração da potência convertida.
Não há valores padrão: dependem do motor e são decisão do usuário (ver
ARCHITECTURE.md, decisões abertas).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from motorlab.core.units import rpm_to_rad_s

from .circuit import slip_from_speed, solve_point
from .params import InductionMotor, Supply

# Origem de cada grandeza (requisito A8). "calculada" depende dos parâmetros do
# circuito, cuja própria origem é registrada em outro módulo.
ORIGIN = {
    "p_in": "calculada",
    "p_cu1": "calculada",
    "p_ag": "calculada",
    "p_rcl": "calculada",
    "p_conv": "calculada",
    "p_iron": "assumida",
    "p_fw": "assumida",
    "p_stray": "assumida",
    "p_out": "calculada",
}


@dataclass(frozen=True)
class LossAssumptions:
    iron: float  # perda no ferro, W (fixa)
    friction_windage: float  # atrito e ventilação, W (fixa)
    stray_fraction: float  # suplementares, fração de |Pconv|

    def __post_init__(self) -> None:
        if self.iron < 0 or self.friction_windage < 0:
            raise ValueError("perdas não podem ser negativas")
        if not 0.0 <= self.stray_fraction < 1.0:
            raise ValueError("a fração de perdas suplementares deve estar em [0, 1)")


@dataclass(frozen=True)
class PowerBalance:
    """Balanço trifásico em um escorregamento. Potências em W; torques em N·m.

    efficiency só é definido na região motora (potência de entrada e de saída
    positivas); fora dela vale NaN.
    """

    slip: object
    speed_rpm: object
    p_in: object
    p_cu1: object
    p_iron: object
    p_ag: object
    p_rcl: object
    p_conv: object
    p_fw: object
    p_stray: object
    p_out: object
    stator_current_abs: object  # corrente nos enrolamentos (a do circuito)
    line_current_abs: object  # corrente de linha (circuito + ramo de ferro)
    power_factor: object  # cos φ = Pent/(3·Vφ·I_linha)
    efficiency: object
    torque_em: object  # eletromagnético: Pag/ωs
    torque_shaft: object  # de eixo: Psai/ωm (NaN com o rotor parado)

    def breakdown(self):
        """Perdas separadas (requisito A9): (nome, W, % de Pent, origem)."""
        rows = [
            ("Cobre do estator", self.p_cu1, "p_cu1"),
            ("Ferro", self.p_iron, "p_iron"),
            ("Cobre do rotor", self.p_rcl, "p_rcl"),
            ("Atrito e ventilação", self.p_fw, "p_fw"),
            ("Suplementares", self.p_stray, "p_stray"),
        ]
        return [(n, w, 100.0 * w / self.p_in, ORIGIN[k]) for n, w, k in rows]


def balance_at_slip(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, slip
) -> PowerBalance:
    """Balanço completo para o escorregamento dado (escalar ou array)."""
    scalar = np.ndim(slip) == 0
    pt = solve_point(motor, supply, slip)
    v = supply.phase_voltage

    i_line = np.abs(np.asarray(pt.i1) + loss.iron / (3.0 * v))
    p_in = np.asarray(pt.p_in) + loss.iron
    p_conv = np.asarray(pt.p_conv)
    p_stray = loss.stray_fraction * np.abs(p_conv)
    p_out = p_conv - loss.friction_windage - p_stray

    omega_m = np.asarray(rpm_to_rad_s(np.asarray(pt.speed_rpm, dtype=float)))
    with np.errstate(divide="ignore", invalid="ignore"):
        torque_shaft = np.where(omega_m != 0.0, p_out / omega_m, np.nan)
        efficiency = np.where((p_in > 0) & (p_out > 0), p_out / p_in, np.nan)

    def out(x):
        x = np.asarray(x)
        return x.item() if scalar else x

    return PowerBalance(
        slip=out(pt.slip),
        speed_rpm=out(pt.speed_rpm),
        p_in=out(p_in),
        p_cu1=out(pt.p_cu1),
        p_iron=out(np.full_like(p_in, loss.iron, dtype=float)),
        p_ag=out(pt.p_ag),
        p_rcl=out(pt.p_rcl),
        p_conv=out(p_conv),
        p_fw=out(np.full_like(p_in, loss.friction_windage, dtype=float)),
        p_stray=out(p_stray),
        p_out=out(p_out),
        stator_current_abs=out(np.abs(pt.i1)),
        line_current_abs=out(i_line),
        power_factor=out(p_in / (3.0 * v * i_line)),
        efficiency=out(efficiency),
        torque_em=out(pt.torque),
        torque_shaft=out(torque_shaft),
    )


def balance_at_speed(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, speed_rpm: float
) -> PowerBalance:
    """Balanço para a velocidade do eixo em rpm (a entrada da v1)."""
    s = slip_from_speed(speed_rpm, motor.sync_speed_rpm(supply))
    return balance_at_slip(motor, supply, loss, s)


def slip_for_output_power(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, p_out: float
) -> float:
    """Escorregamento (ramo estável, o de menor s) que entrega p_out no eixo.

    Bisseção na faixa em que a potência de saída ainda cresce com s.
    """
    grid = np.linspace(0.0, 0.5, 5001)
    p_grid = balance_at_slip(motor, supply, loss, grid).p_out
    k = int(np.argmax(p_grid))
    if not p_grid[0] <= p_out <= p_grid[k]:
        raise ValueError(
            f"potência de saída fora do alcance do motor: {p_out:.0f} W "
            f"(faixa {p_grid[0]:.0f} a {p_grid[k]:.0f} W)"
        )
    lo, hi = 0.0, float(grid[k])
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if balance_at_slip(motor, supply, loss, mid).p_out < p_out:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def balance_at_output(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, p_out: float
) -> PowerBalance:
    """Balanço para a potência no eixo desejada (W)."""
    return balance_at_slip(motor, supply, loss, slip_for_output_power(motor, supply, loss, p_out))


def load_curve(
    motor: InductionMotor,
    supply: Supply,
    loss: LossAssumptions,
    rated_output: float,
    fractions,
) -> list[PowerBalance]:
    """Balanços para frações da potência nominal de saída (curvas η e cos φ × carga)."""
    return [balance_at_output(motor, supply, loss, f * rated_output) for f in fractions]


def peak_efficiency(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, rated_output: float
):
    """(fração da potência nominal, rendimento) no máximo da curva (Eq. 4.7)."""
    fractions = np.arange(0.10, 1.2501, 0.005)
    curve = load_curve(motor, supply, loss, rated_output, fractions)
    eta = np.array([b.efficiency for b in curve])
    k = int(np.nanargmax(eta))
    return float(fractions[k]), float(eta[k])
