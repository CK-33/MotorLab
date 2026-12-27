"""Adaptadores puros entre os schemas HTTP e o nucleo do MotorLab."""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from motorlab.api.schemas import (
    BenchTestsRequest,
    CatalogEstimateRequest,
    CustomPresetIn,
    DQTransientRequest,
    EngCalcContractRequest,
    FeederIn,
    LoadIn,
    LossAssumptionsIn,
    OperatingPointRequest,
    ReportMarkdownRequest,
    SaturationRequest,
    SimulateMotorRequest,
    StartingCompareRequest,
    ThermalEnvelopeRequest,
    ThermalLimitsIn,
    ThermalResistanceRequest,
    VFDriveRequest,
)
from motorlab.core.loads import (
    ConstantPower,
    ConstantTorque,
    QuadraticTorque,
    StaticHeadPump,
)
from motorlab.core.operating import analyze_load
from motorlab.core.provenance import ProcedureRecord
from motorlab.core.units import rpm_to_rad_s
from motorlab.dynamics.dq_transient import (
    DQMotorParams,
    simulate_dq_start,
    simulate_star_delta_transient,
)
from motorlab.dynamics.electromechanical import FeederImpedance, MotorDynamicSpec
from motorlab.dynamics.starting_methods import (
    AutotransformerConfig,
    DOLConfig,
    SoftStarterConfig,
    StarDeltaConfig,
    StartingMethodResult,
    compare_starting_methods,
)
from motorlab.dynamics.thermal_envelope import (
    ThermalLimits,
    build_thermal_limit_curve,
    compare_thermal_envelopes,
    export_protection_bundle,
)
from motorlab.integration.engcalc_contract import build_engcalc_handoff_dto
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.estimation.from_tests import (
    LockedRotorData,
    NoLoadData,
    estimate_from_tests,
    stator_resistance_from_dc,
)
from motorlab.machines.induction.losses import (
    LossAssumptions,
    balance_at_output,
    balance_at_speed,
)
from motorlab.machines.induction.operating_point import operate_at_speed
from motorlab.machines.induction.params import CircuitParameters, InductionMotor, Supply
from motorlab.machines.induction.rotor import SingleCage
from motorlab.machines.induction.saturation import (
    SaturationCurve,
    solve_saturated_operating_point,
    sweep_no_load_saturation,
)
from motorlab.machines.induction.estimation.double_cage_7c import DoubleCageTrainingTargets
from motorlab.machines.induction.estimation.double_cage_7d import (
    DoubleCage7dConfig,
    PartialLoadSpec,
    estimate_double_cage_7d,
)
from motorlab.machines.induction.thermal_resistance import (
    adjust_stator_rotor_resistances,
    compare_cold_vs_hot_start,
)
from motorlab.machines.induction.thevenin import max_torque, thevenin_torque
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed
from motorlab.machines.induction.vf_drive import (
    VFDriveConfig,
    VFMotorParams,
    sweep_vf_envelope,
)
from motorlab.report.report import UNKNOWN, Limits, build_report
from motorlab.ui.model import (
    MD1_DEFAULTS,
    build_start_method,
    comparison_table,
    estimate_catalog_for_ui,
    thevenin_summary,
)
from motorlab.validation.catalog_curves import BlindSplit, CatalogCurves
from motorlab.validation.catalog_inputs import weg_catalog
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736, CatalogMotor


def _clean_float(val: Any) -> float | None:
    if val is None:
        return None
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, 6)


def _to_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _to_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_clean_float(v) for v in obj.tolist()]
    if isinstance(obj, (np.floating, float)):
        return _clean_float(obj)
    if isinstance(obj, (np.integer, int)) and not isinstance(obj, bool):
        return int(obj)
    return obj


def _build_feeder(data: FeederIn) -> FeederImpedance:
    return FeederImpedance(
        r_grid_ohm=data.r_grid_ohm,
        x_grid_ohm=data.x_grid_ohm,
        r_xfmr_ohm=data.r_xfmr_ohm,
        x_xfmr_ohm=data.x_xfmr_ohm,
        r_cable_ohm=data.r_cable_ohm,
        x_cable_ohm=data.x_cable_ohm,
    )


def _build_load_obj(data: LoadIn):
    if data.kind == "none":
        return None
    if data.kind == "constant":
        return ConstantTorque(data.torque_nm)
    if data.kind == "quadratic":
        return QuadraticTorque(data.torque_nm, rpm_to_rad_s(data.speed_rpm))
    if data.kind == "static_head_pump":
        return StaticHeadPump(
            data.torque_static_nm,
            data.torque_nm,
            rpm_to_rad_s(data.speed_rpm),
        )
    if data.kind == "constant_power":
        return ConstantPower(data.power_w, rpm_to_rad_s(data.speed_min_rpm))
    raise ValueError(f"Tipo de carga desconhecido: {data.kind}")


def _build_load_fn(data: LoadIn):
    obj = _build_load_obj(data)
    if obj is None:
        return lambda _w: 0.0
    if data.kind == "quadratic" and data.base_fraction > 0:
        w_n = rpm_to_rad_s(data.speed_rpm)
        base = data.base_fraction * data.torque_nm
        return lambda w: base + (data.torque_nm - base) * (w / w_n) ** 2
    return obj


def _build_loss(data: LossAssumptionsIn) -> LossAssumptions:
    return LossAssumptions(
        iron=data.iron_w,
        friction_windage=data.friction_windage_w,
        stray_fraction=data.stray_fraction_pct / 100.0,
    )


def _build_dynamic_spec(
    *,
    v_line: float,
    freq_hz: float,
    poles: int,
    params: Any,
    j_total_kgm2: float,
    p_rot_w: float,
) -> MotorDynamicSpec:
    return MotorDynamicSpec(
        v_line_source_v=v_line,
        freq_hz=freq_hz,
        poles=poles,
        r1_ohm=params.r1,
        x1_ohm=params.x1,
        xm_ohm=params.xm,
        rotor=SingleCage(r2_ohm=params.r2, x2_ohm=params.x2),
        j_total_kgm2=j_total_kgm2,
        p_rot_w=p_rot_w,
    )


def _build_limits(data: ThermalLimitsIn) -> ThermalLimits:
    return ThermalLimits(
        rated_current_a=data.rated_current_a,
        locked_rotor_current_a=data.locked_rotor_current_a,
        t_locked_cold_s=data.t_locked_cold_s,
        t_locked_hot_s=data.t_locked_hot_s,
        rotor_thermal_capacity_j=data.rotor_thermal_capacity_j,
    )


def _run_starting_results(
    req: StartingCompareRequest,
) -> list[StartingMethodResult]:
    spec = _build_dynamic_spec(
        v_line=req.v_line,
        freq_hz=req.frequency,
        poles=req.poles,
        params=req.params,
        j_total_kgm2=req.j_total_kgm2,
        p_rot_w=req.p_rot_w,
    )
    feeder = _build_feeder(req.feeder)
    load_fn = _build_load_fn(req.load)
    configs = [
        DOLConfig(label="Partida direta"),
        StarDeltaConfig(
            switch_speed_ratio=req.star_delta_switch_ratio,
            label="Estrela–triângulo",
        ),
        AutotransformerConfig(
            tap=req.autotrafo_tap,
            switch_speed_ratio=req.star_delta_switch_ratio,
            label=f"Autotransformador {int(round(req.autotrafo_tap * 100))}%",
        ),
        SoftStarterConfig(
            v_init_pu=0.35,
            ramp_time_s=2.0,
            current_limit_a=req.soft_current_limit_a,
            label=f"Soft-starter ({req.soft_current_limit_a:.0f} A)",
        ),
    ]
    return compare_starting_methods(
        spec,
        load_fn,
        configs,
        feeder,
        target_speed_ratio=req.target_speed_ratio,
        t_max_s=req.t_max_s,
        n_points=req.n_points,
    )


def _weg_preset_payload(
    name: str,
    ref: CatalogMotor,
    *,
    catalog_code: str,
) -> dict[str, Any]:
    cat = weg_catalog(ref)
    rated_kw = float(cat.rated_power) / 1e3
    return {
        "name": name,
        "source": "catalog",
        "catalog_code": catalog_code,
        "poles": int(cat.poles),
        "v_line": float(cat.v_line),
        "frequency": float(cat.frequency),
        "rated_kw": rated_kw,
        "rated_rpm": float(cat.rated_speed_rpm),
        "rated_current": float(cat.rated_current),
        "no_load_current": float(cat.no_load_current),
        "ip_in": round(float(cat.start_current) / float(cat.rated_current), 2),
        "cp_cn": float(cat.start_torque_ratio),
        "cmax_cn": float(cat.max_torque_ratio or 0.0),
        "eff_100_pct": round(float(cat.efficiency_100) * 100.0, 2),
        "eff_75_pct": round(float(cat.efficiency_partial.get(75, 0.0)) * 100.0, 2),
        "eff_50_pct": round(float(cat.efficiency_partial.get(50, 0.0)) * 100.0, 2),
        "pf_100": float(cat.power_factor_100 or 0.0),
        "pf_75": float(cat.power_factor_partial.get(75, 0.0)),
        "pf_50": float(cat.power_factor_partial.get(50, 0.0)),
        "inertia_kgm2": float(ref.inertia_kgm2) if ref.inertia_kgm2 > 0 else 0.05,
        "rated_torque_nm": float(ref.rated_torque_nm),
        "loss_iron_w": float(MD1_LOSSES.iron),
        "loss_fw_w": float(MD1_LOSSES.friction_windage),
    }


_BENCHMARK_CATALOG_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "benchmark" / "catalog_motors.json"
)
_DESIGN_CLASS_BY_CATEGORY = {"N": "B", "H": "C"}
_CATALOG_ESTIMATION_FIELDS = (
    "rated_rpm",
    "rated_current",
    "no_load_current",
    "ip_in",
    "cp_cn",
    "cmax_cn",
    "eff_100_pct",
    "pf_100",
)


def _verified_benchmark_presets() -> list[dict[str, Any]]:
    catalog = json.loads(_BENCHMARK_CATALOG_PATH.read_text(encoding="utf-8"))
    presets: list[dict[str, Any]] = []
    for motor in catalog["motors"]:
        if motor.get("status") != "verified":
            continue
        nameplate = motor["nameplate"]
        efficiency = nameplate.get("efficiency_pct") or {}
        power_factor = nameplate.get("power_factor") or {}
        values = {
            "rated_rpm": nameplate.get("rated_speed_rpm"),
            "rated_current": nameplate.get("ref_rated_current_a"),
            "no_load_current": nameplate.get("ref_no_load_current_a"),
            "ip_in": nameplate.get("starting_current_ratio"),
            "cp_cn": nameplate.get("starting_torque_ratio"),
            "cmax_cn": nameplate.get("breakdown_torque_ratio"),
            "eff_100_pct": efficiency.get("100"),
            "pf_100": power_factor.get("100"),
        }
        required_metadata = (
            nameplate.get("power_kw"),
            nameplate.get("ref_voltage_v"),
            nameplate.get("frequency_hz"),
            nameplate.get("poles"),
        )
        if any(values[field] is None for field in _CATALOG_ESTIMATION_FIELDS):
            continue
        if any(value is None for value in required_metadata):
            continue

        category = motor.get("category")
        if category not in _DESIGN_CLASS_BY_CATEGORY:
            raise ValueError(
                f"Categoria ABNT/IEC desconhecida no catálogo: {category!r}"
            )

        code = str(motor["code"])
        presets.append(
            {
                "name": (
                    f"{motor['manufacturer']} {motor['family']} "
                    f"{nameplate['power_kw']:g} kW — Cód. {code}"
                ),
                "source": "catalog",
                "catalog_id": motor["id"],
                "catalog_code": code,
                "catalog_verified": True,
                "catalog_imported": True,
                "selectable_for_estimation": True,
                "manufacturer": motor["manufacturer"],
                "family": motor["family"],
                "design_class": _DESIGN_CLASS_BY_CATEGORY[category],
                "poles": nameplate["poles"],
                "v_line": nameplate["ref_voltage_v"],
                "frequency": nameplate["frequency_hz"],
                "rated_kw": nameplate["power_kw"],
                **values,
                "eff_75_pct": efficiency.get("75"),
                "eff_50_pct": efficiency.get("50"),
                "pf_75": power_factor.get("75"),
                "pf_50": power_factor.get("50"),
                "inertia_kgm2": nameplate.get("inertia_kgm2"),
                "rated_torque_nm": nameplate.get("rated_torque_nm"),
            }
        )
    return presets


_CUSTOM_PRESETS_PATH = Path(__file__).resolve().parents[3] / "presets_custom.json"


def _load_custom_presets() -> list[dict[str, Any]]:
    if not _CUSTOM_PRESETS_PATH.exists():
        return []
    try:
        raw = json.loads(_CUSTOM_PRESETS_PATH.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [dict(item, custom=True) for item in raw if isinstance(item, dict)]
    except (OSError, json.JSONDecodeError):
        return []
    return []


def _write_custom_presets(items: list[dict[str, Any]]) -> None:
    _CUSTOM_PRESETS_PATH.write_text(
        json.dumps(items, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def list_presets() -> dict[str, Any]:
    canonical = [
        _weg_preset_payload(
            "WEG W22 5.5 kW — Cód. 11407736 (Catálogo)",
            WEG_11407736,
            catalog_code="11407736",
        ),
        _weg_preset_payload(
            "WEG W22 7.5 kW — Cód. 11407291 (Catálogo)",
            WEG_11407291,
            catalog_code="11407291",
        ),
    ]
    benchmark = _verified_benchmark_presets()
    benchmark_by_code = {preset["catalog_code"]: preset for preset in benchmark}
    for preset in canonical:
        verified = benchmark_by_code.get(preset["catalog_code"])
        if verified:
            for key in (
                "catalog_id",
                "catalog_verified",
                "selectable_for_estimation",
                "manufacturer",
                "family",
                "design_class",
            ):
                preset[key] = verified[key]
    canonical_codes = {preset["catalog_code"] for preset in canonical}
    benchmark_additions = [
        preset for preset in benchmark if preset["catalog_code"] not in canonical_codes
    ]
    custom = [
        {**p, "machine_type": p.get("machine_type", "induction")}
        for p in _load_custom_presets()
    ]
    presets = canonical + benchmark_additions + custom
    return {"count": len(presets), "presets": presets}


def save_custom_preset(req: CustomPresetIn) -> dict[str, Any]:
    clean_name = req.name.strip()
    canonical_names = {
        "WEG W22 5.5 kW — Cód. 11407736 (Catálogo)",
        "WEG W22 7.5 kW — Cód. 11407291 (Catálogo)",
    }
    if clean_name in canonical_names:
        raise ValueError("Não é permitido sobrescrever um preset oficial de catálogo.")
    payload = req.model_dump()
    payload["name"] = clean_name
    payload["machine_type"] = req.machine_type
    payload["custom"] = True
    items = [p for p in _load_custom_presets() if p.get("name") != clean_name]
    items.append(payload)
    _write_custom_presets(items)
    return list_presets()


def delete_custom_preset(name: str) -> dict[str, Any]:
    items = _load_custom_presets()
    filtered = [p for p in items if p.get("name") != name]
    if len(filtered) == len(items):
        raise ValueError(f"Preset personalizado não encontrado: {name}")
    _write_custom_presets(filtered)
    return list_presets()


def simulate_motor(req: SimulateMotorRequest) -> dict[str, Any]:
    params = CircuitParameters(
        r1=req.params.r1,
        x1=req.params.x1,
        xm=req.params.xm,
        r2=req.params.r2,
        x2=req.params.x2,
    )
    motor = InductionMotor(params, req.poles)
    supply = Supply(req.v_line, req.frequency)
    ns = motor.sync_speed_rpm(supply)
    s_max, t_max = max_torque(motor, supply)
    n_tmax = (1.0 - s_max) * ns

    # Faixa completa (-0.5*ns a 1.5*ns) com regioes Frenagem / Motor / Gerador
    speeds = np.linspace(-0.5 * ns, 1.5 * ns, req.n_points)
    load_obj = _build_load_obj(req.load)
    curve = []
    for n in speeds:
        s = 1.0 - float(n) / ns
        pt = solve_point(motor, supply, s)
        load_t = None
        if load_obj is not None and 0.0 <= float(n) <= ns:
            raw_t = float(load_obj(rpm_to_rad_s(float(n))))
            if raw_t <= 1.25 * t_max:
                load_t = raw_t
        curve.append(
            {
                "slip": _clean_float(s),
                "speed_rpm": _clean_float(n),
                "torque_nm": _clean_float(pt.torque),
                "current_a": _clean_float(pt.i1_abs),
                "power_factor": _clean_float(pt.power_factor),
                "load_torque_nm": _clean_float(load_t),
            }
        )

    crossings = []
    stable_crossing = None
    starts = None
    if load_obj is not None:
        analysis = analyze_load(
            torque_of_speed(motor, supply),
            load_obj,
            sync_omega(motor, supply),
        )
        starts = bool(analysis.starts)
        if analysis.operating is not None:
            stable_crossing = {
                "speed_rpm": analysis.operating.speed_rpm,
                "torque_nm": analysis.operating.torque,
            }
        for c in analysis.crossings:
            crossings.append(
                {
                    "speed_rpm": c.speed_rpm,
                    "torque_nm": c.torque,
                    "stable": c == analysis.operating,
                }
            )

    return _to_json(
        {
            "sync_speed_rpm": ns,
            "s_max": s_max,
            "t_max_nm": t_max,
            "n_tmax_rpm": n_tmax,
            "thevenin": thevenin_summary(motor, supply),
            "starting_table": comparison_table(motor, supply, req.soft_k),
            "curve": curve,
            "starts": starts,
            "stable_crossing": stable_crossing,
            "crossings": crossings,
        }
    )


def compute_operating_point(req: OperatingPointRequest) -> dict[str, Any]:
    params = CircuitParameters(
        r1=req.params.r1,
        x1=req.params.x1,
        xm=req.params.xm,
        r2=req.params.r2,
        x2=req.params.x2,
    )
    motor = InductionMotor(params, req.poles)
    supply = Supply(req.v_line, req.frequency)
    loss = _build_loss(req.loss)
    op = operate_at_speed(motor, supply, float(req.speed_rpm))
    bal = balance_at_speed(motor, supply, loss, float(req.speed_rpm))
    s_max, t_max = max_torque(motor, supply)
    ns = op.sync_speed_rpm
    n_tmax = (1.0 - s_max) * ns

    nominal_rpm = round(0.97 * ns)
    if req.loss.rated_kw > 0:
        try:
            nominal_rpm = round(
                balance_at_output(motor, supply, loss, req.loss.rated_kw * 1e3).speed_rpm
            )
        except ValueError:
            pass

    p_in = float(bal.p_in)
    losses_rows = [
        {
            "label": "Cobre do estator",
            "watts": bal.p_cu1,
            "pct_input": (100.0 * bal.p_cu1 / p_in) if p_in > 0 else None,
            "origin": "calculada",
        },
        {
            "label": "Ferro",
            "watts": bal.p_iron,
            "pct_input": (100.0 * bal.p_iron / p_in) if p_in > 0 else None,
            "origin": "assumida",
        },
        {
            "label": "Cobre do rotor",
            "watts": bal.p_rcl,
            "pct_input": (100.0 * bal.p_rcl / p_in) if p_in > 0 else None,
            "origin": "calculada",
        },
        {
            "label": "Atrito e ventilação",
            "watts": bal.p_fw,
            "pct_input": (100.0 * bal.p_fw / p_in) if p_in > 0 else None,
            "origin": "assumida",
        },
        {
            "label": "Suplementares",
            "watts": bal.p_stray,
            "pct_input": (100.0 * bal.p_stray / p_in) if p_in > 0 else None,
            "origin": "assumida",
        },
    ]

    t_op = float(thevenin_torque(motor, supply, op.slip))
    return _to_json(
        {
            "speed_rpm": req.speed_rpm,
            "sync_speed_rpm": ns,
            "nominal_rpm": nominal_rpm,
            "n_tmax_rpm": n_tmax,
            "t_max_nm": t_max,
            "slip_pct": op.slip * 100.0,
            "rotor_frequency_hz": op.rotor_frequency,
            "region": op.region.value,
            "verdict": op.verdict(),
            "torque_em_nm": bal.torque_em,
            "torque_point_nm": t_op,
            "torque_shaft_nm": bal.torque_shaft,
            "p_in_kw": bal.p_in / 1e3,
            "p_out_kw": bal.p_out / 1e3,
            "efficiency_pct": bal.efficiency * 100.0,
            "power_factor": bal.power_factor,
            "line_current_a": bal.line_current_abs,
            "stator_current_a": bal.stator_current_abs,
            "losses": losses_rows,
        }
    )


def estimate_from_bench_tests(req: BenchTestsRequest) -> dict[str, Any]:
    dc_rec = ProcedureRecord(
        req.method_name,
        req.standard,
        req.edition,
        req.t_ref_c,
        req.f_ref_hz,
    )
    r1_q = stator_resistance_from_dc(
        req.r_term_ohm,
        req.connection,
        dc_rec,
        req.t_meas_c,
    )
    lr_rec = ProcedureRecord(
        req.method_name,
        req.standard,
        req.edition,
        req.t_ref_c,
        req.lr_freq_hz,
    )
    est = estimate_from_tests(
        r1_q,
        NoLoadData(req.nl_v_line_v, req.nl_current_a, req.nl_power_w, dc_rec),
        LockedRotorData(req.lr_v_line_v, req.lr_current_a, req.lr_power_w, lr_rec),
        rated_frequency=req.f_ref_hz,
        stator_reactance_fraction=req.x1_fraction,
    )
    q_map = {
        k: {
            "value": q.value,
            "unit": q.unit,
            "origin": q.origin.value,
            "source": q.source,
        }
        for k, q in est.quantities.items()
    }
    return _to_json(
        {
            "parameters": {k: est.quantities[k].value for k in ("r1", "x1", "xm", "r2", "x2")},
            "circuit_quantities": q_map,
        }
    )


def _estimate_catalog_double_cage(req: CatalogEstimateRequest) -> dict[str, Any]:
    if req.pf_100 is None or req.pf_100 <= 0.0:
        raise ValueError(
            "O estimador 7d (dupla gaiola) exige o fator de potência nominal (cos φ 100%)."
        )
    if req.cmax_cn is None or req.cmax_cn <= 0.0:
        raise ValueError(
            "O estimador 7d (dupla gaiola) exige o conjugado máximo (Cmáx/Cn)."
        )

    targets = DoubleCageTrainingTargets(
        v_line_v=req.v_line,
        freq_hz=req.frequency,
        poles=req.poles,
        rated_power_w=req.rated_kw * 1e3,
        rated_speed_rpm=req.rated_rpm,
        rated_current_a=req.rated_current,
        power_factor_rated=req.pf_100,
        efficiency_rated=req.eff_100_pct / 100.0,
        i0_a=req.no_load_current,
        ip_in=req.ip_in,
        cp_cn=req.cp_cn,
        cmax_cn=req.cmax_cn,
        r1_fixed_ohm=req.r1_measured,
    )

    partial_specs: list[PartialLoadSpec] = []
    if req.eff_75_pct and req.pf_75:
        partial_specs.append(
            PartialLoadSpec(
                load_fraction=0.75,
                efficiency=req.eff_75_pct / 100.0,
                power_factor=req.pf_75,
            )
        )
    if req.eff_50_pct and req.pf_50:
        partial_specs.append(
            PartialLoadSpec(
                load_fraction=0.50,
                efficiency=req.eff_50_pct / 100.0,
                power_factor=req.pf_50,
            )
        )

    res7d = estimate_double_cage_7d(
        targets,
        BlindSplit(
            test_curves=CatalogCurves(
                motor_id="api-catalog-estimate",
                label="Estimativa pela API sem curvas cegas",
            )
        ),
        DoubleCage7dConfig(),
        partial_loads=tuple(partial_specs),
    )

    # Equivalente paralelo em regime nominal (s = s_n) para compatibilidade com CircuitParameters
    s_n = targets.slip_rated
    z_o = complex(res7d.rotor.r_o_ohm / s_n, res7d.rotor.x_o_ohm)
    z_i = complex(res7d.rotor.r_i_ohm / s_n, res7d.rotor.x_i_ohm)
    z_eq = (z_o * z_i) / (z_o + z_i)
    r2_eq = max(float(z_eq.real * s_n), 1e-4)
    x2_eq = max(float(z_eq.imag), 1e-4)

    params_dict = {
        "r1": float(res7d.r1_ohm),
        "x1": float(res7d.x1_ohm),
        "xm": float(res7d.xm_ohm),
        "r2": r2_eq,
        "x2": x2_eq,
    }
    p_rot_w = float(res7d.p_rot_estimate.watts)
    loss_dict = {
        "iron_w": float(p_rot_w * req.iron_share),
        "friction_windage_w": float(p_rot_w * (1.0 - req.iron_share)),
        "stray_load_fraction": float(req.stray_fraction_pct / 100.0),
        "rated_kw": float(req.rated_kw),
    }

    errs = res7d.errors
    fit_rows = [
        {
            "metric": "Ip/In",
            "catalog": req.ip_in,
            "model": req.ip_in * (1.0 + errs["ip_err_pct"] / 100.0),
            "error_pct": errs["ip_err_pct"],
        },
        {
            "metric": "Cp/Cn",
            "catalog": req.cp_cn,
            "model": req.cp_cn * (1.0 + errs["cp_err_pct"] / 100.0),
            "error_pct": errs["cp_err_pct"],
        },
        {
            "metric": "Cmáx/Cn",
            "catalog": req.cmax_cn,
            "model": req.cmax_cn * (1.0 + errs["cmax_err_pct"] / 100.0),
            "error_pct": errs["cmax_err_pct"],
        },
        {
            "metric": "In (A)",
            "catalog": req.rated_current,
            "model": req.rated_current * (1.0 + errs["in_err_pct"] / 100.0),
            "error_pct": errs["in_err_pct"],
        },
        {
            "metric": "I0 (A)",
            "catalog": req.no_load_current,
            "model": req.no_load_current * (1.0 + errs["i0_err_pct"] / 100.0),
            "error_pct": errs["i0_err_pct"],
        },
        {
            "metric": "cos φ 100%",
            "catalog": req.pf_100,
            "model": req.pf_100 * (1.0 + errs["pf_err_pct"] / 100.0),
            "error_pct": errs["pf_err_pct"],
        },
        {
            "metric": "η 100% (%)",
            "catalog": req.eff_100_pct,
            "model": req.eff_100_pct * (1.0 + errs["eta_err_pct"] / 100.0),
            "error_pct": errs["eta_err_pct"],
        },
    ]

    notes = [
        "Estimador 7d (dupla gaiola) executado com parâmetros equivalentes em s_n.",
        f"Modo de calibração: {res7d.calibration_mode} · P_rot estimada = {p_rot_w:.1f} W.",
    ]

    return _to_json(
        {
            "parameters": params_dict,
            "loss": loss_dict,
            "circuit_quantities": {
                k: {
                    "value": v,
                    "unit": "Ω",
                    "origin": "inferida",
                    "source": "Estimador 7d (dupla gaiola)",
                }
                for k, v in params_dict.items()
            },
            "loss_quantities": {},
            "fit_rows": fit_rows,
            "notes": notes,
            "rotor_details": {
                "model": "double_cage",
                "r_o_ohm": float(res7d.rotor.r_o_ohm),
                "x_o_ohm": float(res7d.rotor.x_o_ohm),
                "r_i_ohm": float(res7d.rotor.r_i_ohm),
                "x_i_ohm": float(res7d.rotor.x_i_ohm),
            },
            "refined": True,
            "converged": True,
            "cost_initial": float(res7d.base_fit.cost),
            "cost_final": float(res7d.cost),
        }
    )


def estimate_catalog(req: CatalogEstimateRequest) -> dict[str, Any]:
    if req.rotor_model == "double_cage":
        return _estimate_catalog_double_cage(req)
    res = estimate_catalog_for_ui(
        poles=req.poles,
        frequency=req.frequency,
        v_line=req.v_line,
        rated_kw=req.rated_kw,
        rated_rpm=req.rated_rpm,
        rated_current=req.rated_current,
        no_load_current=req.no_load_current,
        ip_in=req.ip_in,
        cp_cn=req.cp_cn,
        eff_100_pct=req.eff_100_pct,
        pf_100=req.pf_100,
        cmax_cn=req.cmax_cn,
        eff_75_pct=req.eff_75_pct,
        eff_50_pct=req.eff_50_pct,
        pf_75=req.pf_75,
        pf_50=req.pf_50,
        design_class=req.design_class,
        stray_method=req.stray_method,
        stray_fraction_pct=req.stray_fraction_pct,
        iron_share=req.iron_share,
        r1_measured=req.r1_measured,
        use_refine=req.use_refine,
    )
    return _to_json(
        {
            "parameters": asdict(res.parameters),
            "loss": asdict(res.loss),
            "circuit_quantities": {
                k: {
                    "value": q.value,
                    "unit": q.unit,
                    "origin": q.origin.value,
                    "source": q.source,
                }
                for k, q in res.circuit_quantities.items()
            },
            "loss_quantities": {
                k: {
                    "value": q.value,
                    "unit": q.unit,
                    "origin": q.origin.value,
                    "source": q.source,
                }
                for k, q in res.loss_quantities.items()
            },
            "fit_rows": res.fit_rows,
            "notes": list(res.notes),
            "refined": res.refined,
            "converged": res.converged,
            "cost_initial": res.cost_initial,
            "cost_final": res.cost_final,
        }
    )


def compute_thermal_resistance(req: ThermalResistanceRequest) -> dict[str, Any]:
    pair = adjust_stator_rotor_resistances(
        req.params.r1,
        req.params.r2,
        t_ref_c=req.t_ref_c,
        t_stator_c=req.t_hot_c,
        t_rotor_c=req.t_hot_c,
        stator_material=req.stator_material,
        rotor_material=req.rotor_material,
    )
    base_spec = _build_dynamic_spec(
        v_line=req.v_line,
        freq_hz=req.frequency,
        poles=req.poles,
        params=req.params,
        j_total_kgm2=req.j_total_kgm2,
        p_rot_w=req.p_rot_w,
    )
    comp = compare_cold_vs_hot_start(
        base_spec,
        _build_load_fn(req.load),
        r2_ref_ohm=req.params.r2,
        x2_ohm=req.params.x2,
        feeder=_build_feeder(req.feeder),
        t_ref_c=req.t_ref_c,
        t_cold_c=req.t_cold_c,
        t_hot_c=req.t_hot_c,
        stator_material=req.stator_material,
        rotor_material=req.rotor_material,
    )
    return _to_json(
        {
            "pair": asdict(pair),
            "delta_start_time_pct": comp.delta_start_time_pct,
            "delta_peak_current_pct": comp.delta_peak_current_pct,
            "delta_i2t_pct": comp.delta_i2t_pct,
            "delta_rotor_energy_pct": comp.delta_rotor_energy_pct,
            "cold_summary": {
                "start_time_s": comp.cold_result.start_time_s,
                "peak_current_a": comp.cold_result.peak_current_a,
                "i2t_integral_a2s": comp.cold_result.i2t_integral_a2s,
                "rotor_energy_dissipated_j": comp.cold_result.rotor_energy_dissipated_j,
            },
            "hot_summary": {
                "start_time_s": comp.hot_result.start_time_s,
                "peak_current_a": comp.hot_result.peak_current_a,
                "i2t_integral_a2s": comp.hot_result.i2t_integral_a2s,
                "rotor_energy_dissipated_j": comp.hot_result.rotor_energy_dissipated_j,
            },
        }
    )


def compare_starting(req: StartingCompareRequest) -> dict[str, Any]:
    results = _run_starting_results(req)
    return _to_json(
        {
            "scenarios": [
                {
                    "method_label": r.method_label,
                    "method_kind": r.method_kind,
                    "converged": r.converged,
                    "stalled": r.stalled,
                    "start_time_s": r.start_time_s,
                    "switch_time_actual_s": r.switch_time_actual_s,
                    "max_voltage_drop_pct": r.max_voltage_drop_pct,
                    "peak_line_current_a": r.peak_line_current_a,
                    "peak_motor_current_a": r.peak_motor_current_a,
                    "min_accelerating_torque_nm": r.min_accelerating_torque_nm,
                    "i2t_line_a2s": r.i2t_line_a2s,
                    "rotor_energy_dissipated_j": r.rotor_energy_dissipated_j,
                    "time_s": r.time_s,
                    "speed_ratio": r.speed_ratio,
                    "v_bus_pu": r.v_bus_pu,
                    "v_motor_pu": r.v_motor_pu,
                    "i_line_a": r.i_line_a,
                    "torque_motor_nm": r.torque_motor_nm,
                    "torque_load_nm": r.torque_load_nm,
                }
                for r in results
            ]
        }
    )


def compute_thermal_envelope(req: ThermalEnvelopeRequest) -> dict[str, Any]:
    results = _run_starting_results(req.starting)
    limits = _build_limits(req.limits)
    assessments = compare_thermal_envelopes(
        results, limits, export_points=req.export_points
    )
    limit_curve = build_thermal_limit_curve(limits)
    bundle = export_protection_bundle(assessments, limits)
    return _to_json(
        {
            "assessments": [asdict(a) for a in assessments],
            "limit_curve": limit_curve,
            "protection_bundle": bundle,
        }
    )


def run_dq_transient(req: DQTransientRequest) -> dict[str, Any]:
    w_base = 2.0 * math.pi * req.freq_hz
    params = DQMotorParams(
        v_line_rms_v=req.v_line_rms_v,
        freq_hz=req.freq_hz,
        poles=req.poles,
        r1_ohm=req.params.r1,
        r2_ohm=req.params.r2,
        l1_sigma_h=req.params.x1 / w_base,
        l2_sigma_h=req.params.x2 / w_base,
        lm_h=req.params.xm / w_base,
        j_total_kgm2=req.j_total_kgm2,
        p_rot_w=req.p_rot_w,
    )
    load_fn = _build_load_fn(req.load)
    if req.mode == "star_delta":
        res = simulate_star_delta_transient(
            params,
            load_fn,
            switch_time_s=req.switch_time_s,
            dead_time_s=req.dead_time_s,
            t_end_s=req.t_end_s,
            max_step_s=req.max_step_s,
        )
    else:
        res = simulate_dq_start(
            params,
            load_fn,
            t_end_s=req.t_end_s,
            max_step_s=req.max_step_s,
        )
    step = max(1, len(res.time_s) // 400)
    return _to_json(
        {
            "mode": req.mode,
            "peak_phase_current_a": res.peak_phase_current_a,
            "peak_torque_nm": res.peak_torque_nm,
            "i2t_phase_a_a2s": res.i2t_phase_a_a2s,
            "reclosing_peak_current_a": res.reclosing_peak_current_a,
            "time_s": res.time_s[::step],
            "ia_a": res.ia_a[::step],
            "i_mag_a": res.i_mag_a[::step],
            "torque_em_nm": res.torque_em_nm[::step],
            "speed_ratio": res.speed_ratio[::step],
        }
    )


def run_vf_drive(req: VFDriveRequest) -> dict[str, Any]:
    drive = VFDriveConfig(
        v_rated_line_v=req.v_rated_line_v,
        f_rated_hz=req.f_rated_hz,
        v_boost_pct=req.v_boost_pct,
        f_min_hz=req.f_min_hz,
        f_max_hz=req.f_max_hz,
    )
    motor = VFMotorParams(
        poles=req.poles,
        f_rated_hz=req.f_rated_hz,
        r1_ohm=req.params.r1,
        x1_rated_ohm=req.params.x1,
        xm_rated_ohm=req.params.xm,
        r2_ohm=req.params.r2,
        x2_rated_ohm=req.params.x2,
    )
    freqs = np.linspace(req.f_min_hz, req.f_max_hz, req.n_freqs).tolist()
    envelope = sweep_vf_envelope(drive, motor, freqs, slip_freq_hz=req.slip_freq_hz)
    return _to_json({"envelope": [asdict(pt) for pt in envelope]})


def run_saturation(req: SaturationRequest) -> dict[str, Any]:
    curve = SaturationCurve(
        xm_unsat_ohm=req.params.xm,
        i_sat_a=req.i_sat_a,
        exponent=req.exponent,
    )
    v_lines = np.linspace(req.v_min_v, req.v_max_v, req.n_voltages).tolist()
    i0_linear, i0_sat = sweep_no_load_saturation(
        v_lines_v=v_lines,
        freq_hz=req.freq_hz,
        poles=req.poles,
        r1_ohm=req.params.r1,
        x1_ohm=req.params.x1,
        r2_ohm=req.params.r2,
        x2_ohm=req.params.x2,
        curve=curve,
    )
    op = solve_saturated_operating_point(
        v_line_v=req.operating_v_line_v,
        freq_hz=req.freq_hz,
        poles=req.poles,
        r1_ohm=req.params.r1,
        x1_ohm=req.params.x1,
        r2_ohm=req.params.r2,
        x2_ohm=req.params.x2,
        curve=curve,
        slip=req.operating_slip,
    )
    sweep = [
        {
            "v_line_v": v_l,
            "i0_linear_a": i_lin,
            "i0_sat_a": i_sat,
        }
        for v_l, i_lin, i_sat in zip(v_lines, i0_linear, i0_sat, strict=True)
    ]
    return _to_json({"operating_point": asdict(op), "no_load_sweep": sweep})


def build_engcalc_contract(req: EngCalcContractRequest) -> dict[str, Any]:
    results = _run_starting_results(req.starting)
    limits = _build_limits(req.limits)
    dto = build_engcalc_handoff_dto(
        motor_id=req.motor_id,
        motor_source=req.motor_source,
        v_line_source_v=req.starting.v_line,
        freq_hz=req.starting.frequency,
        limits=limits,
        results=results,
        export_points=req.export_points,
    )
    return _to_json(asdict(dto))


def generate_markdown_report(req: ReportMarkdownRequest) -> dict[str, Any]:
    params = CircuitParameters(
        r1=req.params.r1,
        x1=req.params.x1,
        xm=req.params.xm,
        r2=req.params.r2,
        x2=req.params.x2,
    )
    motor = InductionMotor(params, req.poles)
    supply = Supply(req.v_line, req.frequency)
    loss = _build_loss(req.loss)
    load = _build_load_obj(req.load)
    if load is None:
        raise ValueError("Selecione uma carga para gerar o relatório.")
    method = build_start_method(
        req.start_kind,
        switch_rpm=req.switch_rpm,
        k=req.soft_k,
        ramp_time=req.soft_ramp_time_s,
    )
    rated_w = req.loss.rated_kw * 1e3 if req.loss.rated_kw > 0 else None
    limits = (
        Limits(rated_w, req.limit_start_time_s, req.limit_start_current_a)
        if req.use_limits
        else Limits(rated_w)
    )
    report = build_report(
        motor,
        supply,
        loss,
        load,
        req.inertia_kgm2,
        method,
        limits,
        title=req.title,
    )
    unverified = [c.name for c in report.checks if c.status == UNKNOWN]
    return {
        "overall": report.overall,
        "unverified": unverified,
        "markdown": report.to_markdown(),
    }


def get_explanations() -> dict[str, Any]:
    """Exporta as secoes estruturadas de motorlab.ui.explicacoes."""
    from motorlab.ui.explicacoes import SECTIONS

    payload = []
    for sec in SECTIONS:
        payload.append(
            {
                "id": sec.id,
                "title": sec.title,
                "intro": sec.intro,
                "equations": [
                    {"label": eq.label, "latex": eq.latex, "note": eq.note}
                    for eq in sec.equations
                ],
                "assumptions": list(sec.assumptions),
                "limitations": list(sec.limitations),
                "source": sec.source,
                "code": list(sec.code),
                "tests": list(sec.tests),
            }
        )
    return {"count": len(payload), "sections": payload}
