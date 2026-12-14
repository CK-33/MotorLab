"""Parâmetros do circuito a partir de placa e catálogo — estimativa inicial 7a.

Método (fórmulas fechadas, sem otimização):
  1. Do rendimento e da corrente nominais, monta o fasor da corrente de linha.
  2. Fixa R1 (medido, ou pela partida, ou por uma parcela assumida das perdas).
  3. Fecha o balanço de potência para achar as perdas rotacionais (ferro + atrito
     e ventilação), repartidas por uma regra ASSUMIDA (padrão 60/40).
  4. Da corrente a vazio, X1 + Xm. Da partida, X1 + X'2; a divisão X1/X'2 segue a
     classe de projeto (assumida).
  5. Do ponto nominal, divide a impedância do ramo do rotor: R'2/s + jX'2.
O ponto nominal (s, corrente, rendimento) é reproduzido por construção. Os demais
dados do catálogo (cos φ, partida, torque máximo, rendimento parcial) viram
RESÍDUOS, mostrados sem retoque: com parâmetros constantes, motores de rotor de
barras profundas (categoria N, projeto B) não reproduzem a partida (v2).

Cuidados de conta: as perdas rotacionais saem como diferença de números grandes e
são sensíveis a R1 e às perdas suplementares atribuídas. Elas são informadas, nunca
apresentadas como medidas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from motorlab.core.provenance import Origin, Quantity
from motorlab.core.units import rpm_to_rad_s

from ..circuit import solve_point
from ..losses import LossAssumptions, balance_at_output
from ..params import CircuitParameters, InductionMotor, Supply
from ..thevenin import max_torque
from .assumptions import (
    X1_FRACTION_SOURCE,
    stray_loss_iec_assigned,
    stray_loss_ieee112_assumed,
)


@dataclass(frozen=True)
class CatalogInput:
    """Dados de placa e de catálogo, TODOS na tensão e frequência informadas."""

    poles: int
    frequency: float  # Hz
    v_line: float  # V
    rated_power: float  # W no eixo
    rated_speed_rpm: float
    rated_current: float  # A de linha
    efficiency_100: float  # fração
    no_load_current: float  # A de linha a vazio
    start_current: float  # A de linha com rotor bloqueado, na tensão acima
    start_torque_ratio: float  # Cp/Cn
    # opcionais: usados nos resíduos (e a partida, se informada, para achar R1)
    start_power_factor: float | None = None
    max_torque_ratio: float | None = None
    power_factor_100: float | None = None
    efficiency_partial: dict = field(default_factory=dict)  # {75: 0.91, 50: 0.90}
    power_factor_partial: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 < self.efficiency_100 < 1.0:
            raise ValueError("o rendimento deve estar entre 0 e 1")
        if (
            min(
                self.rated_power,
                self.rated_current,
                self.no_load_current,
                self.start_current,
                self.start_torque_ratio,
            )
            <= 0
        ):
            raise ValueError("potência, correntes e Cp/Cn devem ser positivos")
        if self.start_current <= self.rated_current:
            raise ValueError("a corrente de partida deve superar a nominal")


@dataclass(frozen=True)
class EstimationOptions:
    """Escolhas do usuário. Nenhuma tem valor padrão, exceto a divisão ferro/atrito."""

    x1_fraction: float  # X1/(X1+X'2), por classe de projeto (assumida)
    stray_method: str  # 'iec', 'ieee112' ou 'fracao' (fração da potência convertida)
    stray_fraction: float | None = None  # só com stray_method == 'fracao'
    r1: float | None = None  # Ω medido (ensaio CC), se houver
    stator_copper_share: float | None = None  # parcela das perdas totais no cobre do estator
    iron_share_of_rotational: float = 0.6  # ASSUMIDA: ferro / (ferro + atrito e ventilação)

    def __post_init__(self) -> None:
        if not 0.0 < self.x1_fraction < 1.0:
            raise ValueError("x1_fraction deve estar em (0, 1)")
        if self.stray_method not in ("iec", "ieee112", "fracao"):
            raise ValueError("stray_method deve ser 'iec', 'ieee112' ou 'fracao'")
        if self.stray_method == "fracao" and self.stray_fraction is None:
            raise ValueError("informe stray_fraction para stray_method='fracao'")
        if not 0.0 <= self.iron_share_of_rotational <= 1.0:
            raise ValueError("iron_share_of_rotational deve estar em [0, 1]")


@dataclass(frozen=True)
class FitRow:
    name: str
    catalog: float
    model: float

    @property
    def error(self) -> float:
        """Erro relativo do modelo em relação ao catálogo."""
        return self.model / self.catalog - 1.0


@dataclass(frozen=True)
class CatalogEstimate:
    parameters: CircuitParameters
    loss: LossAssumptions
    quantities: dict  # nome -> Quantity
    fit: tuple  # de FitRow
    notes: tuple  # strings: como R1 foi obtida, parcela das perdas etc.

    def report_rows(self) -> list[tuple]:
        return [q.row(name) for name, q in self.quantities.items()]


def _solve_x0(v_ph: float, r1: float, i_iron: float, i0_line: float) -> float:
    """X0 = X1 + Xm tal que |I0_linha| = i0_line, com R1 e a componente de ferro."""

    def mismatch(x0: float) -> float:
        z2 = r1**2 + x0**2
        re = v_ph * r1 / z2 + i_iron
        im = v_ph * x0 / z2
        return math.hypot(re, im) - i0_line

    lo, hi = 1e-3, 100.0 * v_ph / i0_line
    if mismatch(lo) < 0 or mismatch(hi) > 0:
        raise ValueError("não há X0 compatível com a corrente a vazio informada")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mismatch(mid) > 0:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def estimate_from_catalog(data: CatalogInput, options: EstimationOptions) -> CatalogEstimate:
    notes: list[str] = []
    v_ph = data.v_line / math.sqrt(3.0)
    omega_s = rpm_to_rad_s(120.0 * data.frequency / data.poles)
    sync = 120.0 * data.frequency / data.poles
    s = (sync - data.rated_speed_rpm) / sync
    p_out = data.rated_power
    p_in = p_out / data.efficiency_100

    # --- perdas suplementares (ASSUMIDAS) ---
    # P_conv = a + b·P_fw: nos modos IEC/IEEE a suplementar é um valor fixo; no modo
    # 'fracao' ela é k·P_conv, e então P_conv = (P_out + P_fw)/(1 − k).
    if options.stray_method == "iec":
        p_sup_fixed = stray_loss_iec_assigned(p_out, p_in)
        stray_src = "IEC 60034-2-1, valor atribuído (sobre a potência de entrada)"
    elif options.stray_method == "ieee112":
        p_sup_fixed = stray_loss_ieee112_assumed(p_out)
        stray_src = "IEEE Std 112, valor assumido (sobre a potência de saída)"
    else:
        p_sup_fixed = None
        stray_src = f"fração informada ({options.stray_fraction:g}) da potência convertida"
    if p_sup_fixed is not None:
        conv_a, conv_b = p_out + p_sup_fixed, 1.0
    else:
        k = options.stray_fraction
        conv_a, conv_b = p_out / (1.0 - k), 1.0 / (1.0 - k)

    # --- fasor da corrente de linha: parte ativa pelo rendimento, reativa pela corrente ---
    i_active = p_in / (3.0 * v_ph)
    if i_active >= data.rated_current:
        raise ValueError("rendimento e corrente nominais incompatíveis (parte ativa > corrente)")
    i_react = math.sqrt(data.rated_current**2 - i_active**2)
    i_line = complex(i_active, -i_react)

    # --- R1 ---
    z_lr = v_ph / data.start_current
    t_n = p_out / rpm_to_rad_s(data.rated_speed_rpm)
    t_start = data.start_torque_ratio * t_n
    r2_start = t_start * omega_s / (3.0 * data.start_current**2)
    if options.r1 is not None:
        r1, r1_origin = options.r1, Origin.MEASURED
        r1_src = "informada (ensaio CC)"
        r_lr = r1 + r2_start
    elif options.stator_copper_share is not None:
        r1 = options.stator_copper_share * (p_in - p_out) / (3.0 * data.rated_current**2)
        r1_origin = Origin.ASSUMED
        r1_src = f"suposição: {options.stator_copper_share:g} das perdas totais no cobre do estator"
        r_lr = r1 + r2_start
    elif data.start_power_factor is not None:
        r_lr = z_lr * data.start_power_factor
        r1 = r_lr - r2_start
        r1_origin = Origin.INFERRED
        r1_src = "R_RB do fator de potência de partida menos R'2 de partida (Cp/Cn)"
        notes.append(
            "R1 pela partida tende a SUPERESTIMAR em rotores de barras profundas "
            "(a resistência de partida inclui o efeito pelicular); prefira R1 medida"
        )
    else:
        raise ValueError(
            "R1 indeterminada: informe r1 (ensaio CC), stator_copper_share "
            "ou o fator de potência de partida"
        )
    if r1 <= 0:
        raise ValueError(f"R1 resultou não positiva ({r1:.3f} Ω): confira os dados de partida")
    notes.append(f"R1 = {r1:.3f} Ω ({r1_src})")

    x_lr_sq = z_lr**2 - r_lr**2
    if x_lr_sq <= 0:
        raise ValueError("a corrente e o fator de potência de partida são incompatíveis")
    x_lr = math.sqrt(x_lr_sq)

    # --- balanço: perdas rotacionais (ferro + atrito e ventilação) ---
    phi = options.iron_share_of_rotational
    p_fe = 0.0
    for _ in range(100):
        i1 = i_line - p_fe / (3.0 * v_ph)
        p_cu1 = 3.0 * abs(i1) ** 2 * r1
        rhs = p_in - p_cu1 - conv_a / (1.0 - s)
        p_rot = rhs / (phi + conv_b * (1.0 - phi) / (1.0 - s))
        p_fe_new = phi * p_rot
        if abs(p_fe_new - p_fe) < 1e-9:
            p_fe = p_fe_new
            break
        p_fe = p_fe_new
    if p_rot <= 0:
        raise ValueError(
            f"balanço de potência inconsistente: perdas rotacionais {p_rot:.0f} W ≤ 0. "
            "Revise R1, as perdas suplementares assumidas ou o rendimento."
        )
    p_fw = (1.0 - phi) * p_rot
    i1 = i_line - p_fe / (3.0 * v_ph)
    p_conv = conv_a + conv_b * p_fw
    p_sup = p_conv - p_out - p_fw
    total = p_in - p_out
    notes.append(
        f"perdas rotacionais calculadas: {p_rot:.0f} W "
        f"({100 * p_rot / total:.0f} % das perdas totais); "
        f"cobre do estator {p_cu1:.0f} W; suplementares {p_sup:.0f} W"
    )

    # --- reatâncias ---
    x1 = options.x1_fraction * x_lr
    i_iron = p_fe / (3.0 * v_ph)
    x0 = _solve_x0(v_ph, r1, i_iron, data.no_load_current)
    xm = x0 - x1
    if xm <= 0:
        raise ValueError("Xm resultou não positiva: confira a corrente a vazio e a partida")
    v_gap = v_ph - i1 * complex(r1, x1)
    i_mag = v_gap / complex(0.0, xm)
    i2 = i1 - i_mag
    z2 = v_gap / i2
    r2 = s * z2.real
    x2 = z2.imag
    if r2 <= 0 or x2 <= 0:
        raise ValueError(
            f"R'2 = {r2:.3f} Ω ou X'2 = {x2:.3f} Ω não positivos: os dados nominais e a "
            "divisão de reatâncias são incompatíveis"
        )

    params = CircuitParameters(r1=r1, x1=x1, xm=xm, r2=r2, x2=x2)
    stray_fraction = p_sup / p_conv
    loss = LossAssumptions(iron=p_fe, friction_windage=p_fw, stray_fraction=stray_fraction)

    split_src = f"suposição: X1 = {options.x1_fraction:g}·X_RB; {X1_FRACTION_SOURCE}"
    cond = {"tensão de linha (V)": data.v_line, "frequência (Hz)": data.frequency}
    quantities = {
        "r1": Quantity(r1, "Ω", r1_origin, r1_src, cond),
        "x1": Quantity(x1, "Ω", Origin.ASSUMED, split_src, cond),
        "xm": Quantity(xm, "Ω", Origin.INFERRED, "X0 (corrente a vazio) − X1 (assumida)", cond),
        "r2": Quantity(
            r2,
            "Ω",
            Origin.INFERRED,
            "ponto nominal: parte real da impedância do ramo do rotor × s",
            cond,
        ),
        "x2": Quantity(
            x2,
            "Ω",
            Origin.INFERRED,
            "ponto nominal: parte imaginária da impedância do ramo do rotor",
            cond,
        ),
        "ferro": Quantity(
            p_fe,
            "W",
            Origin.ASSUMED,
            f"balanço de potência; {phi:g} das perdas rotacionais",
            cond,
        ),
        "atrito e ventilação": Quantity(
            p_fw,
            "W",
            Origin.ASSUMED,
            f"balanço de potência; {1 - phi:g} das perdas rotacionais",
            cond,
        ),
        "suplementares": Quantity(p_sup, "W", Origin.ASSUMED, stray_src, cond),
    }
    motor = InductionMotor(params, data.poles)
    supply = Supply(data.v_line, data.frequency)
    fit = evaluate_fit(motor, supply, loss, data)
    return CatalogEstimate(params, loss, quantities, tuple(fit), tuple(notes))


def evaluate_fit(
    motor: InductionMotor, supply: Supply, loss: LossAssumptions, data: CatalogInput
) -> list[FitRow]:
    """Compara o modelo com cada dado do catálogo (o que bate e o que não bate)."""
    rows = []
    nominal = balance_at_output(motor, supply, loss, data.rated_power)
    rows.append(FitRow("rotação nominal (rpm)", data.rated_speed_rpm, nominal.speed_rpm))
    rows.append(FitRow("corrente nominal (A)", data.rated_current, nominal.line_current_abs))
    rows.append(FitRow("rendimento 100 % (%)", 100 * data.efficiency_100, 100 * nominal.efficiency))
    if data.power_factor_100 is not None:
        rows.append(FitRow("cos φ 100 %", data.power_factor_100, nominal.power_factor))
    for pct in sorted(data.efficiency_partial, reverse=True):
        b = balance_at_output(motor, supply, loss, pct / 100.0 * data.rated_power)
        rows.append(
            FitRow(
                f"rendimento {pct} % (%)",
                100 * data.efficiency_partial[pct],
                100 * b.efficiency,
            )
        )
    for pct in sorted(data.power_factor_partial, reverse=True):
        b = balance_at_output(motor, supply, loss, pct / 100.0 * data.rated_power)
        rows.append(FitRow(f"cos φ {pct} %", data.power_factor_partial[pct], b.power_factor))
    no_load = balance_at_output(motor, supply, loss, 0.0)
    rows.append(FitRow("corrente a vazio (A)", data.no_load_current, no_load.line_current_abs))
    start = solve_point(motor, supply, 1.0)
    t_n = data.rated_power / rpm_to_rad_s(data.rated_speed_rpm)
    rows.append(FitRow("corrente de partida (A)", data.start_current, float(start.i1_abs)))
    rows.append(FitRow("Cp/Cn", data.start_torque_ratio, float(start.torque) / t_n))
    if data.max_torque_ratio is not None:
        rows.append(FitRow("Cmáx/Cn", data.max_torque_ratio, max_torque(motor, supply)[1] / t_n))
    return rows
