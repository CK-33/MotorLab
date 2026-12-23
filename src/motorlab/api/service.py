"""Adaptadores puros entre os schemas HTTP e o nucleo do MotorLab."""

from __future__ import annotations

import math
from dataclasses import asdict
from typing import Any

import numpy as np

from motorlab.api.schemas import (
    CatalogEstimateRequest,
    DQTransientRequest,
    EngCalcContractRequest,
    FeederIn,
    LoadIn,
    SaturationRequest,
    SimulateMotorRequest,
    StartingCompareRequest,
    ThermalEnvelopeRequest,
    ThermalLimitsIn,
    ThermalResistanceRequest,
    VFDriveRequest,
)
from motorlab.core.units import rpm_to_rad_s
from motorlab.dynamics.dq_transient import (
    DQMotorParams,
    simulate_dq_start,
    simulate_star_delta_transient,
)
from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    MotorDynamicSpec,
    constant_load,
    quadratic_load,
)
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
from motorlab.machines.induction.params import CircuitParameters, InductionMotor, Supply
from motorlab.machines.induction.rotor import SingleCage
from motorlab.machines.induction.saturation import (
    SaturationCurve,
    solve_saturated_operating_point,
    sweep_no_load_saturation,
)
from motorlab.machines.induction.thermal_resistance import (
    adjust_stator_rotor_resistances,
    compare_cold_vs_hot_start,
)
from motorlab.machines.induction.vf_drive import (
    VFDriveConfig,
    VFMotorParams,
    sweep_vf_envelope,
)
from motorlab.ui.model import (
    MD1_DEFAULTS,
    comparison_table,
    estimate_catalog_for_ui,
    thevenin_summary,
)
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


def _build_load_fn(data: LoadIn):
    if data.kind == "constant":
        return constant_load(data.torque_nm)
    return quadratic_load(
        data.torque_nm,
        rpm_to_rad_s(data.speed_rpm),
        base_fraction=data.base_fraction,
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
        DOLConfig(label="DOL"),
        StarDeltaConfig(
            switch_speed_ratio=req.star_delta_switch_ratio,
            label="Y-Delta",
        ),
        AutotransformerConfig(
            tap=req.autotrafo_tap,
            switch_speed_ratio=req.star_delta_switch_ratio,
            label=f"Autotrafo {int(round(req.autotrafo_tap * 100))}%",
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


def _weg_preset_payload(name: str, ref: CatalogMotor) -> dict[str, Any]:
    cat = weg_catalog(ref)
    rated_kw = float(cat.rated_power) / 1e3
    return {
        "name": name,
        "source": "catalog",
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
    }


def list_presets() -> dict[str, Any]:
    md1_base = {
        "poles": int(MD1.poles),
        "v_line": float(MD1_SUPPLY.v_line),
        "frequency": float(MD1_SUPPLY.frequency),
        "rated_kw": float(MD1_RATED_OUTPUT_W / 1e3),
        "params": dict(MD1_DEFAULTS),
        "loss_iron_w": float(MD1_LOSSES.iron),
        "loss_fw_w": float(MD1_LOSSES.friction_windage),
        "inertia_kgm2": 0.5,
        "rated_torque_nm": 44.0,
    }
    presets = [
        {"name": "MD-1 (Apostila)", "source": "manual", **md1_base},
        {
            "name": "MD-1 — Sobrecarga (60 N·m)",
            "source": "manual",
            **md1_base,
            "rated_torque_nm": 60.0,
        },
        {
            "name": "MD-1 — Partida Y–Δ",
            "source": "manual",
            **md1_base,
            "start_kind": "Estrela–triângulo",
        },
        {
            "name": "MD-1 — Ensaios (IEEE Std 112)",
            "source": "tests",
            **md1_base,
        },
        _weg_preset_payload("WEG W22 5.5 kW — Cód. 11407736 (Catálogo)", WEG_11407736),
        _weg_preset_payload("WEG W22 7.5 kW — Cód. 11407291 (Catálogo)", WEG_11407291),
    ]
    return {"count": len(presets), "presets": presets}


def simulate_motor(req: SimulateMotorRequest) -> dict[str, Any]:
    params = CircuitParameters(
        r1=req.params.r1,
        x1=req.params.x1,
        xm=req.params.xm,
        r2=req.params.r2,
        x2=req.params.x2,
    )
    motor = InductionMotor(poles=req.poles, params=params)
    supply = Supply(v_line=req.v_line, frequency=req.frequency)
    n_sync = motor.sync_speed_rpm(supply)

    slips = np.linspace(1.0, 0.002, req.n_points)
    curve = []
    for s in slips:
        pt = solve_point(motor, supply, float(s))
        speed_rpm = (1.0 - float(s)) * n_sync
        load_t = None
        if req.rated_torque_nm is not None:
            ratio = speed_rpm / n_sync if n_sync > 0 else 0.0
            load_t = req.rated_torque_nm * (ratio**2)
        curve.append(
            {
                "slip": _clean_float(s),
                "speed_rpm": _clean_float(speed_rpm),
                "torque_nm": _clean_float(pt.torque),
                "current_a": _clean_float(pt.i1_abs),
                "power_factor": _clean_float(pt.power_factor),
                "load_torque_nm": _clean_float(load_t),
            }
        )

    return _to_json(
        {
            "sync_speed_rpm": n_sync,
            "thevenin": thevenin_summary(motor, supply),
            "starting_table": comparison_table(motor, supply, req.soft_k),
            "curve": curve,
        }
    )


def estimate_catalog(req: CatalogEstimateRequest) -> dict[str, Any]:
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
    assessments = compare_thermal_envelopes(results, limits, export_points=req.export_points)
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
    sweep = sweep_no_load_saturation(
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
    return _to_json(
        {
            "operating_point": asdict(op),
            "no_load_sweep": [
                {"i0_linear_a": i_linear, "i0_saturated_a": i_saturated}
                for i_linear, i_saturated in zip(*sweep, strict=True)
            ],
        }
    )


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


def get_explanations() -> dict[str, Any]:
    """Exporta textos metodologicos de motorlab.ui.explicacoes de forma segura."""
    sections: list[dict[str, str]] = []
    try:
        from motorlab.ui import explicacoes

        for name in sorted(dir(explicacoes)):
            if name.startswith("_"):
                continue
            val = getattr(explicacoes, name)
            if isinstance(val, str) and len(val.strip()) > 0:
                sections.append({"key": name, "text": val.strip()})
            elif isinstance(val, dict):
                for k, v in val.items():
                    if isinstance(v, str) and len(v.strip()) > 0:
                        sections.append({"key": f"{name}.{k}", "text": v.strip()})
    except Exception:
        pass
    if not sections:
        sections = [
            {
                "key": "metodologia",
                "text": (
                    "O MotorLab combina circuito equivalente monofasico por fase, "
                    "estimacao com proveniencia (A8), dinamica eletromecanica "
                    "acoplada ao alimentador (M19-M22), fisica operacional R(T), "
                    "V/f e Xm(Im) (M23-M25) e contrato SI para EngCalc v1 (M26)."
                ),
            }
        ]
    return {"sections": sections}
