"""Contrato DTO puro em SI entre MotorLab v3.1 e EngCalc v1 (M26).

Empacota resultados da camada dinamica (M19-M21) com proveniencia explicita
(valor, unidade, origem, fonte, status, confianca) e sem qualquer acoplamento
com interface grafica.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from motorlab.dynamics.electromechanical import DynamicStartResult
from motorlab.dynamics.starting_methods import StartingMethodResult
from motorlab.dynamics.thermal_envelope import (
    ThermalEnvelopeAssessment,
    ThermalLimits,
    assess_thermal_envelope,
)

CONTRACT_SCHEMA_VERSION = "motorlab.engcalc_contract.v1"
ALLOWED_ORIGINS = frozenset({"catalog", "estimated", "simulated", "declared"})
ALLOWED_STATUSES = frozenset({"ok", "warning", "failed", "pending"})
StartResult = DynamicStartResult | StartingMethodResult


@dataclass(frozen=True)
class ProvenancedQuantity:
    """Grandeza escalar em SI com rastreabilidade de origem e confianca."""

    value: float | None
    unit: str
    origin: str
    source: str
    status: str
    confidence: str

    def __post_init__(self) -> None:
        if self.origin not in ALLOWED_ORIGINS:
            raise ValueError(f"origin invalida: {self.origin!r}.")
        if self.status not in ALLOWED_STATUSES:
            raise ValueError(f"status invalido: {self.status!r}.")
        if not self.unit.strip():
            raise ValueError("unit nao pode ser vazia.")


@dataclass(frozen=True)
class StartingScenarioDTO:
    """DTO consolidado de um metodo de partida para EngCalc 1.3 e 1.4."""

    method_label: str
    overall_status: str
    start_time_s: ProvenancedQuantity
    peak_line_current_a: ProvenancedQuantity
    max_voltage_drop_pct: ProvenancedQuantity
    i2t_start_a2s: ProvenancedQuantity
    rotor_energy_j: ProvenancedQuantity
    i2t_margin_hot_pct: ProvenancedQuantity
    max_consecutive_cold_starts: int
    curve_i_of_t: tuple[dict[str, float], ...]


@dataclass(frozen=True)
class EngCalcHandoffDTO:
    """Payload raiz versionado e JSON-serializavel para consumo pelo EngCalc v1."""

    schema: str
    motor_id: str
    motor_source: str
    v_line_source_v: ProvenancedQuantity
    freq_hz: ProvenancedQuantity
    rated_current_a: ProvenancedQuantity
    locked_rotor_current_a: ProvenancedQuantity
    t_locked_cold_s: ProvenancedQuantity
    t_locked_hot_s: ProvenancedQuantity
    scenarios: tuple[StartingScenarioDTO, ...]

    def to_dict(self) -> dict[str, object]:
        return asdict(self)

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)


def _status_from_thermal(assessment: ThermalEnvelopeAssessment) -> str:
    if assessment.status == "APROVADO":
        return "ok"
    if assessment.status == "APROVADO_SO_FRIO":
        return "warning"
    return "failed"


def _scenario_from_pair(
    res: StartResult,
    th: ThermalEnvelopeAssessment,
    *,
    source_tag: str,
) -> StartingScenarioDTO:
    if isinstance(res, StartingMethodResult):
        dv_max = res.max_voltage_drop_pct
        label = res.method_label
    else:
        dv_max = res.max_voltage_drop_pct
        label = "DOL"

    dv_status = "ok" if dv_max <= 10.0 else "warning"
    tp_status = "ok" if th.start_time_s is not None else "failed"
    th_status = _status_from_thermal(th)
    curve = tuple(th.protection_payload["curve_i_of_t"])  # type: ignore[arg-type]

    return StartingScenarioDTO(
        method_label=label,
        overall_status=th_status,
        start_time_s=ProvenancedQuantity(
            value=None if th.start_time_s is None else round(th.start_time_s, 5),
            unit="s",
            origin="simulated",
            source=source_tag,
            status=tp_status,
            confidence="medium",
        ),
        peak_line_current_a=ProvenancedQuantity(
            value=round(th.peak_line_current_a, 4),
            unit="A",
            origin="simulated",
            source=source_tag,
            status="ok",
            confidence="medium",
        ),
        max_voltage_drop_pct=ProvenancedQuantity(
            value=round(dv_max, 3),
            unit="%",
            origin="simulated",
            source=source_tag,
            status=dv_status,
            confidence="medium",
        ),
        i2t_start_a2s=ProvenancedQuantity(
            value=round(th.i2t_start_a2s, 3),
            unit="A2s",
            origin="simulated",
            source=source_tag,
            status=th_status,
            confidence="medium",
        ),
        rotor_energy_j=ProvenancedQuantity(
            value=round(th.rotor_energy_j, 2),
            unit="J",
            origin="simulated",
            source=source_tag,
            status="failed" if th.rotor_status == "excedido" else "ok",
            confidence="medium",
        ),
        i2t_margin_hot_pct=ProvenancedQuantity(
            value=round(th.i2t_margin_hot_pct, 2),
            unit="%",
            origin="simulated",
            source=source_tag,
            status="ok" if th.hot_ok else "failed",
            confidence="medium",
        ),
        max_consecutive_cold_starts=th.max_consecutive_cold_starts,
        curve_i_of_t=curve,
    )


def build_engcalc_handoff_dto(
    *,
    motor_id: str,
    motor_source: str,
    v_line_source_v: float,
    freq_hz: float,
    limits: ThermalLimits,
    results: list[StartResult],
    export_points: int = 20,
    source_tag: str = "motorlab-v3.1",
) -> EngCalcHandoffDTO:
    """Constroi o contrato DTO completo pronto para serializacao JSON."""
    if not motor_id.strip():
        raise ValueError("motor_id nao pode ser vazio.")
    if not results:
        raise ValueError("Informe ao menos um resultado de partida.")

    scenarios: list[StartingScenarioDTO] = []
    for res in results:
        th = assess_thermal_envelope(res, limits, export_points=export_points)
        scenarios.append(_scenario_from_pair(res, th, source_tag=source_tag))

    return EngCalcHandoffDTO(
        schema=CONTRACT_SCHEMA_VERSION,
        motor_id=motor_id,
        motor_source=motor_source,
        v_line_source_v=ProvenancedQuantity(
            value=v_line_source_v,
            unit="V",
            origin="declared",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        freq_hz=ProvenancedQuantity(
            value=freq_hz,
            unit="Hz",
            origin="declared",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        rated_current_a=ProvenancedQuantity(
            value=limits.rated_current_a,
            unit="A",
            origin="catalog",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        locked_rotor_current_a=ProvenancedQuantity(
            value=limits.locked_rotor_current_a,
            unit="A",
            origin="catalog",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        t_locked_cold_s=ProvenancedQuantity(
            value=limits.t_locked_cold_s,
            unit="s",
            origin="catalog",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        t_locked_hot_s=ProvenancedQuantity(
            value=limits.t_locked_hot_s,
            unit="s",
            origin="catalog",
            source=motor_source,
            status="ok",
            confidence="high",
        ),
        scenarios=tuple(scenarios),
    )
