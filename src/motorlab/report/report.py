"""Relatório "o motor atende ou não esta carga, e por quê" (Apostila, Seção 1 do Tópico 6).

Junta os módulos anteriores em um veredito rastreável. Os CRITÉRIOS (limites) são
do usuário e não têm valor padrão: sem um limite informado, o item aparece como
"não verificado" em vez de ser aprovado em silêncio.

Modelo: regime permanente, parâmetros constantes, sem efeito pelicular nem
saturação; perdas de ferro, atrito e suplementares assumidas (v1).
"""

from __future__ import annotations

from dataclasses import dataclass

from motorlab.core.operating import LoadAnalysis, analyze_load
from motorlab.machines.induction.losses import (
    LossAssumptions,
    PowerBalance,
    balance_at_speed,
)
from motorlab.machines.induction.operating_point import OperatingPoint, operate_at_speed
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.machines.induction.starting import (
    StartingMethod,
    StartResult,
    simulate_start,
)
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed

OK = "atende"
FAIL = "não atende"
UNKNOWN = "não verificado"


def _n(x: float, digits: int = 1) -> str:
    return f"{x:.{digits}f}".replace(".", ",")


@dataclass(frozen=True)
class Limits:
    """Critérios definidos por quem usa o relatório. Todos opcionais."""

    rated_output: float | None = None  # potência nominal no eixo, W
    max_start_time: float | None = None  # s
    max_start_current: float | None = None  # A (corrente de linha)


@dataclass(frozen=True)
class Check:
    name: str
    status: str  # "atende", "não atende" ou "não verificado"
    reason: str


@dataclass(frozen=True)
class MotorReport:
    title: str
    load_analysis: LoadAnalysis
    operating: OperatingPoint | None
    balance: PowerBalance | None
    start: StartResult
    checks: tuple[Check, ...]

    @property
    def overall(self) -> str:
        """NÃO ATENDE se algum item falha; ATENDE se os itens essenciais passam."""
        if any(c.status == FAIL for c in self.checks):
            return "NÃO ATENDE"
        essential = [c for c in self.checks[:2]]
        if all(c.status == OK for c in essential):
            return "ATENDE"
        return "INDETERMINADO"

    def to_markdown(self) -> str:
        lines = [f"# {self.title}", ""]
        unverified = [c.name for c in self.checks if c.status == UNKNOWN]
        head = f"**Veredito: {self.overall}.**"
        if unverified:
            head += (
                " Itens não verificados (sem critério informado): " + ", ".join(unverified) + "."
            )
        lines += [
            head,
            "",
            "## Verificações",
            "",
            "| Critério | Resultado | Motivo |",
            "|---|---|---|",
        ]
        lines += [f"| {c.name} | {c.status} | {c.reason} |" for c in self.checks]

        lines += ["", "## Ponto de operação", ""]
        if self.operating is None or self.balance is None:
            lines.append("Sem ponto de operação: o motor não se instala nesta carga.")
        else:
            op, b = self.operating, self.balance
            lines += [
                op.verdict(),
                "",
                "| Grandeza | Valor |",
                "|---|---|",
                f"| Velocidade síncrona | {_n(op.sync_speed_rpm, 0)} rpm "
                f"({op.poles} polos, {_n(op.frequency, 0)} Hz) |",
                f"| Escorregamento | {_n(op.slip * 100, 2)} % |",
                f"| Frequência do rotor | {_n(op.rotor_frequency, 2)} Hz |",
                f"| Torque eletromagnético | {_n(b.torque_em)} N·m |",
                f"| Torque de eixo | {_n(b.torque_shaft)} N·m |",
                f"| Potência no eixo | {_n(b.p_out / 1e3, 2)} kW |",
                f"| Potência de entrada | {_n(b.p_in / 1e3, 2)} kW |",
                f"| Rendimento | {_n(b.efficiency * 100)} % |",
                f"| Fator de potência | {_n(b.power_factor, 3)} |",
                f"| Corrente de linha | {_n(b.line_current_abs)} A |",
                "",
                "### Perdas",
                "",
                "| Perda | Potência (W) | % da entrada | Origem |",
                "|---|---|---|---|",
            ]
            for name, watts, pct, origin in b.breakdown():
                lines.append(f"| {name} | {_n(watts, 0)} | {_n(pct)} | {origin} |")

        lines += [
            "",
            "## Carga",
            "",
            self.load_analysis.verdict(),
            "",
            "## Partida",
            "",
            self.start.verdict(),
        ]
        lines += [
            "",
            "## Limitações deste relatório",
            "",
            (
                "- Modelo de regime permanente com parâmetros constantes; sem efeito pelicular nem "
                "saturação (o torque de partida real pode ser maior que o calculado)."
            ),
            "- Perdas no ferro, de atrito e ventilação e suplementares são **assumidas**.",
            (
                "- A partida usa o torque de regime permanente; o pico assimétrico de corrente e o "
                "transitório de comutação Y→Δ não aparecem."
            ),
            "- Os critérios acima foram informados pelo usuário; o relatório não inventa limites.",
        ]
        return "\n".join(lines) + "\n"


def _checks(
    analysis: LoadAnalysis,
    balance: PowerBalance | None,
    start: StartResult,
    limits: Limits,
) -> tuple[Check, ...]:
    checks = []

    if analysis.starts:
        checks.append(
            Check(
                "Parte com a carga",
                OK,
                f"margem de {_n(analysis.starting_margin)} N·m com o rotor parado",
            )
        )
    else:
        checks.append(
            Check(
                "Parte com a carga",
                FAIL,
                f"faltam {_n(-analysis.starting_margin)} N·m com o rotor parado",
            )
        )

    op = analysis.operating
    if op is None:
        why = (
            "o motor não parte"
            if not analysis.starts
            else "não há cruzamento até a velocidade síncrona"
        )
        checks.append(Check("Ponto de operação estável e alcançável", FAIL, why))
    elif op.stable and op.reachable:
        checks.append(
            Check(
                "Ponto de operação estável e alcançável",
                OK,
                f"{_n(op.speed_rpm, 0)} rpm, {_n(op.torque)} N·m",
            )
        )
    else:
        checks.append(
            Check(
                "Ponto de operação estável e alcançável",
                FAIL,
                f"cruzamento em {_n(op.speed_rpm, 0)} rpm não é estável ou alcançável",
            )
        )

    if limits.rated_output is None:
        checks.append(
            Check(
                "Potência no eixo dentro da nominal",
                UNKNOWN,
                "potência nominal não informada",
            )
        )
    elif balance is None:
        checks.append(Check("Potência no eixo dentro da nominal", UNKNOWN, "sem ponto de operação"))
    else:
        load_pct = 100.0 * balance.p_out / limits.rated_output
        status = OK if balance.p_out <= limits.rated_output * (1 + 1e-9) else FAIL
        word = "dentro da" if status == OK else "acima da"
        checks.append(
            Check(
                "Potência no eixo dentro da nominal",
                status,
                f"{_n(balance.p_out / 1e3, 2)} kW, {_n(load_pct, 0)} % da nominal ({word} nominal)",
            )
        )

    if limits.max_start_time is None:
        checks.append(Check("Tempo de partida", UNKNOWN, "limite não informado"))
    elif not start.reached:
        checks.append(Check("Tempo de partida", FAIL, "o motor não completa a partida"))
    else:
        status = OK if start.time_to_target <= limits.max_start_time else FAIL
        checks.append(
            Check(
                "Tempo de partida",
                status,
                f"{_n(start.time_to_target, 2)} s contra limite de "
                f"{_n(limits.max_start_time, 2)} s",
            )
        )

    if limits.max_start_current is None:
        checks.append(Check("Corrente de partida", UNKNOWN, "limite não informado"))
    else:
        peak = start.peak_current
        status = OK if peak <= limits.max_start_current else FAIL
        checks.append(
            Check(
                "Corrente de partida",
                status,
                f"pico de {_n(peak)} A contra limite de {_n(limits.max_start_current)} A",
            )
        )
    return tuple(checks)


def build_report(
    motor: InductionMotor,
    supply: Supply,
    loss: LossAssumptions,
    load,
    inertia: float,
    method: StartingMethod,
    limits: Limits | None = None,
    title: str = "Relatório do motor",
) -> MotorReport:
    """Analisa o motor com a carga, o método de partida e os critérios dados."""
    limits = limits or Limits()
    analysis = analyze_load(torque_of_speed(motor, supply), load, sync_omega(motor, supply))
    operating = balance = None
    if analysis.operating is not None:
        rpm = analysis.operating.speed_rpm
        operating = operate_at_speed(motor, supply, rpm)
        balance = balance_at_speed(motor, supply, loss, rpm)
    start = simulate_start(motor, supply, load, inertia, method)
    return MotorReport(
        title,
        analysis,
        operating,
        balance,
        start,
        _checks(analysis, balance, start, limits),
    )
