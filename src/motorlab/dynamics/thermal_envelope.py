"""Envelope termico de partida e exportacao para protecao (M21).

Compara a energia termica acumulada na partida (I2t e energia no rotor) dos
resultados do M19 (DynamicStartResult) e M20 (StartingMethodResult) contra os
limites de rotor bloqueado a frio e a quente declarados pelo fabricante,
gerando um payload estruturado para coordenacao de protecao (EngCalc 1.4).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from motorlab.dynamics.electromechanical import DynamicStartResult
from motorlab.dynamics.starting_methods import StartingMethodResult

StartResult = DynamicStartResult | StartingMethodResult


@dataclass(frozen=True)
class ThermalLimits:
    """Limites termicos de rotor bloqueado declarados para o motor."""

    rated_current_a: float
    locked_rotor_current_a: float
    t_locked_cold_s: float
    t_locked_hot_s: float
    rotor_thermal_capacity_j: float | None = None

    def __post_init__(self) -> None:
        if self.rated_current_a <= 0.0:
            raise ValueError("rated_current_a deve ser > 0.")
        if self.locked_rotor_current_a <= self.rated_current_a:
            raise ValueError("locked_rotor_current_a deve ser > rated_current_a.")
        if self.t_locked_cold_s <= 0.0 or self.t_locked_hot_s <= 0.0:
            raise ValueError("Tempos de rotor bloqueado devem ser > 0.")
        if self.t_locked_hot_s > self.t_locked_cold_s:
            raise ValueError("t_locked_hot_s deve ser <= t_locked_cold_s.")
        if self.rotor_thermal_capacity_j is not None and self.rotor_thermal_capacity_j <= 0.0:
            raise ValueError("rotor_thermal_capacity_j deve ser > 0.")

    @property
    def i2t_limit_cold_a2s(self) -> float:
        return (self.locked_rotor_current_a**2) * self.t_locked_cold_s

    @property
    def i2t_limit_hot_a2s(self) -> float:
        return (self.locked_rotor_current_a**2) * self.t_locked_hot_s

    def thermal_curve_time_s(self, current_a: float, *, state: str = "hot") -> float | None:
        """Tempo limite estimado via curva I2t = cte para corrente > I_n."""
        if state not in {"cold", "hot"}:
            raise ValueError("state deve ser 'cold' ou 'hot'.")
        if current_a <= self.rated_current_a:
            return None
        limit = self.i2t_limit_cold_a2s if state == "cold" else self.i2t_limit_hot_a2s
        return limit / (current_a**2)


@dataclass(frozen=True)
class ThermalEnvelopeAssessment:
    """Avaliacao termica consolidada de uma partida."""

    method_label: str
    converged: bool
    start_time_s: float | None
    peak_line_current_a: float
    i2t_start_a2s: float
    i2t_limit_cold_a2s: float
    i2t_limit_hot_a2s: float
    i2t_margin_cold_pct: float
    i2t_margin_hot_pct: float
    cold_ok: bool
    hot_ok: bool
    max_consecutive_cold_starts: int
    rotor_energy_j: float
    rotor_status: str
    status: str
    protection_payload: dict[str, object]


def _extract_fields(
    result: StartResult,
) -> tuple[str, bool, float | None, float, float, float, list[float], list[float]]:
    if isinstance(result, StartingMethodResult):
        return (
            result.method_label,
            result.converged,
            result.start_time_s,
            result.peak_line_current_a,
            result.i2t_line_a2s,
            result.rotor_energy_dissipated_j,
            [float(x) for x in result.time_s],
            [float(x) for x in result.i_line_a],
        )
    return (
        "DOL",
        result.converged,
        result.start_time_s,
        result.peak_current_a,
        result.i2t_integral_a2s,
        result.rotor_energy_dissipated_j,
        [float(x) for x in result.time_s],
        [float(x) for x in result.current_a],
    )


def _downsample_curve(
    time_s: list[float], current_a: list[float], max_points: int
) -> list[dict[str, float]]:
    n = len(time_s)
    if n <= max_points:
        idxs = list(range(n))
    else:
        idxs = [int(round(i * (n - 1) / (max_points - 1))) for i in range(max_points)]
    return [{"t_s": round(time_s[i], 5), "i_line_a": round(current_a[i], 4)} for i in idxs]


def assess_thermal_envelope(
    result: StartResult,
    limits: ThermalLimits,
    *,
    export_points: int = 25,
) -> ThermalEnvelopeAssessment:
    """Avalia uma partida M19/M20 frente aos limites termicos a frio e quente."""
    if export_points < 2:
        raise ValueError("export_points deve ser >= 2.")

    (
        label,
        converged,
        start_time,
        peak_i,
        i2t_start,
        e_rot,
        time_s,
        current_a,
    ) = _extract_fields(result)

    lim_cold = limits.i2t_limit_cold_a2s
    lim_hot = limits.i2t_limit_hot_a2s
    margin_cold = 100.0 * (1.0 - i2t_start / lim_cold)
    margin_hot = 100.0 * (1.0 - i2t_start / lim_hot)

    cold_ok = converged and (i2t_start <= lim_cold)
    hot_ok = converged and (i2t_start <= lim_hot)

    max_cold_starts = int(math.floor(lim_cold / i2t_start)) if converged and i2t_start > 0.0 else 0

    if limits.rotor_thermal_capacity_j is None:
        rotor_status = "sem_limite_declarado"
        rotor_ok = True
    elif e_rot <= limits.rotor_thermal_capacity_j:
        rotor_status = "ok"
        rotor_ok = True
    else:
        rotor_status = "excedido"
        rotor_ok = False

    if hot_ok and rotor_ok:
        status = "APROVADO"
    elif cold_ok and rotor_ok:
        status = "APROVADO_SO_FRIO"
    else:
        status = "REPROVADO"

    curve_pts = _downsample_curve(time_s, current_a, export_points)
    payload: dict[str, object] = {
        "schema": "motorlab.protection_export.v1",
        "method_label": label,
        "converged": converged,
        "status": status,
        "start_time_s": None if start_time is None else round(start_time, 5),
        "peak_line_current_a": round(peak_i, 4),
        "i2t_start_a2s": round(i2t_start, 3),
        "i2t_limit_cold_a2s": round(lim_cold, 3),
        "i2t_limit_hot_a2s": round(lim_hot, 3),
        "i2t_margin_cold_pct": round(margin_cold, 2),
        "i2t_margin_hot_pct": round(margin_hot, 2),
        "max_consecutive_cold_starts": max_cold_starts,
        "rotor_energy_j": round(e_rot, 2),
        "rotor_status": rotor_status,
        "curve_i_of_t": curve_pts,
    }

    return ThermalEnvelopeAssessment(
        method_label=label,
        converged=converged,
        start_time_s=start_time,
        peak_line_current_a=peak_i,
        i2t_start_a2s=i2t_start,
        i2t_limit_cold_a2s=lim_cold,
        i2t_limit_hot_a2s=lim_hot,
        i2t_margin_cold_pct=margin_cold,
        i2t_margin_hot_pct=margin_hot,
        cold_ok=cold_ok,
        hot_ok=hot_ok,
        max_consecutive_cold_starts=max_cold_starts,
        rotor_energy_j=e_rot,
        rotor_status=rotor_status,
        status=status,
        protection_payload=payload,
    )


def compare_thermal_envelopes(
    results: list[StartResult],
    limits: ThermalLimits,
    *,
    export_points: int = 25,
) -> list[ThermalEnvelopeAssessment]:
    """Avalia uma bateria de partidas no mesmo envelope termico."""
    return [assess_thermal_envelope(res, limits, export_points=export_points) for res in results]


def build_thermal_limit_curve(
    limits: ThermalLimits,
    *,
    i_min_multiple: float = 1.2,
    i_max_multiple: float = 8.0,
    n_points: int = 50,
) -> tuple[list[float], list[float], list[float]]:
    """Gera pontos ``(corrente_a, t_frio_s, t_quente_s)`` em escala log."""
    if i_min_multiple <= 1.0 or i_max_multiple <= i_min_multiple:
        raise ValueError("Multiplos de corrente invalidos.")
    if n_points < 2:
        raise ValueError("n_points deve ser >= 2.")

    i_arr = np.geomspace(
        limits.rated_current_a * i_min_multiple,
        limits.rated_current_a * i_max_multiple,
        n_points,
    )
    t_cold = [float(limits.i2t_limit_cold_a2s / (i**2)) for i in i_arr]
    t_hot = [float(limits.i2t_limit_hot_a2s / (i**2)) for i in i_arr]
    return [float(i) for i in i_arr], t_cold, t_hot


def export_protection_bundle(
    assessments: list[ThermalEnvelopeAssessment],
    limits: ThermalLimits,
) -> dict[str, object]:
    """Empacota avaliacoes e limites em dicionario pronto para JSON (EngCalc 1.4)."""
    return {
        "schema": "motorlab.protection_bundle.v1",
        "thermal_limits": {
            "rated_current_a": limits.rated_current_a,
            "locked_rotor_current_a": limits.locked_rotor_current_a,
            "t_locked_cold_s": limits.t_locked_cold_s,
            "t_locked_hot_s": limits.t_locked_hot_s,
            "i2t_limit_cold_a2s": round(limits.i2t_limit_cold_a2s, 3),
            "i2t_limit_hot_a2s": round(limits.i2t_limit_hot_a2s, 3),
            "rotor_thermal_capacity_j": limits.rotor_thermal_capacity_j,
        },
        "assessments": [a.protection_payload for a in assessments],
    }
