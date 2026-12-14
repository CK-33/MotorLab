"""Lógica da interface, separada do Streamlit para poder ser testada.

Nada aqui desenha tela: só converte o que o usuário digitou em objetos do
MotorLab (carga, método de partida, parâmetros com origem) e prepara tabelas.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from motorlab.core.loads import (
    ConstantPower,
    ConstantTorque,
    QuadraticTorque,
    StaticHeadPump,
)
from motorlab.core.provenance import Origin, Quantity
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.estimation.assumptions import x1_fraction_for_class
from motorlab.machines.induction.estimation.from_catalog import (
    CatalogInput,
    EstimationOptions,
    estimate_from_catalog,
)
from motorlab.machines.induction.estimation.refine import (
    RefinedEstimate,
    WeightedRow,
    refine_from_catalog,
)
from motorlab.machines.induction.losses import LossAssumptions
from motorlab.machines.induction.params import CircuitParameters, InductionMotor, Supply
from motorlab.machines.induction.starting import (
    StartingMethod,
    direct_on_line,
    soft_starter,
    star_delta,
    starting_summary,
)
from motorlab.machines.induction.thevenin import max_torque, thevenin_equivalent

# Valores do motor didático MD-1 (Apostila, Seção 2.5): hipotéticos, não são de fabricante.
MD1_DEFAULTS = {"r1": 0.50, "x1": 1.00, "xm": 30.0, "r2": 0.40, "x2": 1.20}
PARAMETER_LABELS = {
    "r1": "R1 (resistência do estator)",
    "x1": "X1 (dispersão do estator)",
    "xm": "Xm (magnetização)",
    "r2": "R'2 (resistência do rotor, referida)",
    "x2": "X'2 (dispersão do rotor, referida)",
}
ORIGIN_CHOICES = {
    "assumida": Origin.ASSUMED,
    "inferida": Origin.INFERRED,
    "medida": Origin.MEASURED,
}

LOAD_KINDS = (
    "Sem carga definida",
    "Torque constante",
    "Quadrática (ventilador, bomba)",
    "Bomba com altura estática",
    "Potência constante",
)
START_KINDS = ("Direta", "Estrela–triângulo", "Soft-starter")


def manual_quantities(values: dict, origins: dict) -> dict:
    """Parâmetros digitados, cada um com a origem DECLARADA pelo usuário (A8)."""
    quantities = {}
    for name in PARAMETER_LABELS:
        if origins[name] not in ORIGIN_CHOICES:
            raise ValueError(f"origem inválida para {name}: {origins[name]!r}")
        quantities[name] = Quantity(
            float(values[name]),
            "Ω",
            ORIGIN_CHOICES[origins[name]],
            "informada pelo usuário",
            {},
        )
    return quantities


def circuit_parameters(quantities: dict) -> CircuitParameters:
    return CircuitParameters(**{name: q.value for name, q in quantities.items()})


def parameter_table(quantities: dict) -> list[dict]:
    """Linhas para exibir os parâmetros com origem e fonte."""
    rows = []
    for name, q in quantities.items():
        rows.append(
            {
                "Parâmetro": PARAMETER_LABELS.get(name, name),
                "Valor": round(q.value, 4),
                "Unidade": q.unit,
                "Origem": q.origin.value,
                "Fonte": q.source,
            }
        )
    return rows


def build_load(kind: str, **kw):
    """Constrói a carga escolhida. Devolve None se não houver carga definida."""
    if kind == LOAD_KINDS[0]:
        return None
    if kind == LOAD_KINDS[1]:
        return ConstantTorque(kw["torque"])
    if kind == LOAD_KINDS[2]:
        return QuadraticTorque(kw["torque"], rpm_to_rad_s(kw["speed_rpm"]))
    if kind == LOAD_KINDS[3]:
        return StaticHeadPump(kw["torque_static"], kw["torque"], rpm_to_rad_s(kw["speed_rpm"]))
    if kind == LOAD_KINDS[4]:
        return ConstantPower(kw["power"], rpm_to_rad_s(kw["speed_min_rpm"]))
    raise ValueError(f"tipo de carga desconhecido: {kind!r}")


def build_start_method(kind: str, **kw) -> StartingMethod:
    if kind == START_KINDS[0]:
        return direct_on_line()
    if kind == START_KINDS[1]:
        return star_delta(switch_speed_rpm=kw.get("switch_rpm"))
    if kind == START_KINDS[2]:
        return soft_starter(kw["k"], kw.get("ramp_time", 0.0))
    raise ValueError(f"método de partida desconhecido: {kind!r}")


def thevenin_summary(motor: InductionMotor, supply: Supply) -> dict:
    """Números do equivalente de Thévenin e da partida (Seção 2.4)."""
    v_th, z_th = thevenin_equivalent(motor, supply)
    s_max, t_max = max_torque(motor, supply)
    start = solve_point(motor, supply, 1.0)
    return {
        "|VTh| (V)": abs(v_th),
        "RTh (Ω)": z_th.real,
        "XTh (Ω)": z_th.imag,
        "s_max": s_max,
        "n em s_max (rpm)": (1.0 - s_max) * motor.sync_speed_rpm(supply),
        "T_max (N·m)": t_max,
        "Torque de partida (N·m)": float(start.torque),
        "Corrente de partida (A)": float(start.i1_abs),
    }


def comparison_table(motor: InductionMotor, supply: Supply, soft_k: float) -> list[dict]:
    """Corrente e torque na partida para cada método (modelo da Tabela 6.1)."""
    methods = [direct_on_line(), star_delta(), soft_starter(0.8), soft_starter(0.7)]
    if all(abs(soft_k - m.voltage_factor) > 1e-9 for m in methods[2:]):
        methods.append(soft_starter(soft_k))
    rows = []
    for m in methods:
        s = starting_summary(motor, supply, m)
        rows.append(
            {
                "Método": m.name,
                "Corrente de linha (A)": round(s.line_current, 1),
                "Torque (N·m)": round(s.torque, 1),
                "Corrente (rel. à direta)": round(s.current_ratio, 3),
                "Torque (rel. à direta)": round(s.torque_ratio, 3),
            }
        )
    return rows


def fmt(x: float, digits: int = 1, suffix: str = "") -> str:
    """Formata com vírgula decimal; NaN vira traço (grandeza indefinida)."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "—"
    return f"{x:.{digits}f}".replace(".", ",") + suffix


CIRCUIT_KEYS = ("r1", "x1", "xm", "r2", "x2")
LOSS_KEYS = ("ferro", "atrito e ventilação", "suplementares")


@dataclass(frozen=True)
class CatalogUIResult:
    circuit_quantities: dict[str, Quantity]
    loss_quantities: dict[str, Quantity]
    parameters: CircuitParameters
    loss: LossAssumptions
    fit_rows: list[dict[str, Any]]
    notes: tuple[str, ...]
    refined: bool
    converged: bool | None
    cost_initial: float | None
    cost_final: float | None


def estimate_catalog_for_ui(
    *,
    poles: int,
    frequency: float,
    v_line: float,
    rated_kw: float,
    rated_rpm: float,
    rated_current: float,
    no_load_current: float,
    ip_in: float,
    cp_cn: float,
    eff_100_pct: float,
    pf_100: float | None = None,
    cmax_cn: float | None = None,
    eff_75_pct: float | None = None,
    eff_50_pct: float | None = None,
    pf_75: float | None = None,
    pf_50: float | None = None,
    design_class: str = "B",
    stray_method: str = "iec",
    stray_fraction_pct: float = 0.5,
    iron_share: float = 0.6,
    r1_measured: float | None = None,
    use_refine: bool = True,
) -> CatalogUIResult:
    """Orquestra a estimação por placa/catálogo (7a e opcionalmente 7b) para a UI."""
    eff_partial: dict[int, float] = {}
    if eff_75_pct is not None and eff_75_pct > 0:
        eff_partial[75] = float(eff_75_pct) / 100.0
    if eff_50_pct is not None and eff_50_pct > 0:
        eff_partial[50] = float(eff_50_pct) / 100.0

    pf_partial: dict[int, float] = {}
    if pf_75 is not None and pf_75 > 0:
        pf_partial[75] = float(pf_75)
    if pf_50 is not None and pf_50 > 0:
        pf_partial[50] = float(pf_50)

    data = CatalogInput(
        poles=int(poles),
        frequency=float(frequency),
        v_line=float(v_line),
        rated_power=float(rated_kw) * 1e3,
        rated_speed_rpm=float(rated_rpm),
        rated_current=float(rated_current),
        efficiency_100=float(eff_100_pct) / 100.0,
        no_load_current=float(no_load_current),
        start_current=float(ip_in) * float(rated_current),
        start_torque_ratio=float(cp_cn),
        max_torque_ratio=float(cmax_cn) if cmax_cn is not None and cmax_cn > 0 else None,
        power_factor_100=float(pf_100) if pf_100 is not None and pf_100 > 0 else None,
        efficiency_partial=eff_partial,
        power_factor_partial=pf_partial,
    )

    r1_opt = float(r1_measured) if r1_measured is not None and r1_measured > 0 else None
    options = EstimationOptions(
        x1_fraction=x1_fraction_for_class(design_class),
        stray_method=stray_method,
        stray_fraction=float(stray_fraction_pct) / 100.0 if stray_method == "fracao" else None,
        r1=r1_opt,
        stator_copper_share=0.35 if r1_opt is None else None,
        iron_share_of_rotational=float(iron_share),
    )

    initial = estimate_from_catalog(data, options)
    est = refine_from_catalog(data, options, initial=initial) if use_refine else initial

    circuit_quantities = {k: est.quantities[k] for k in CIRCUIT_KEYS}
    loss_quantities = {k: est.quantities[k] for k in LOSS_KEYS}

    fit_rows: list[dict[str, Any]] = []
    for row in est.fit:
        item: dict[str, Any] = {
            "name": row.name,
            "catalog": float(row.catalog),
            "model": float(row.model),
            "error_pct": 100.0 * float(row.error),
        }
        if isinstance(row, WeightedRow):
            item["weight"] = float(row.weight)
        fit_rows.append(item)

    is_refined = isinstance(est, RefinedEstimate)
    return CatalogUIResult(
        circuit_quantities=circuit_quantities,
        loss_quantities=loss_quantities,
        parameters=est.parameters,
        loss=est.loss,
        fit_rows=fit_rows,
        notes=est.notes,
        refined=is_refined,
        converged=est.converged if is_refined else None,
        cost_initial=est.cost_initial if is_refined else None,
        cost_final=est.cost_final if is_refined else None,
    )
