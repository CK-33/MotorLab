"""Testes unitarios para o contrato DTO EngCalc v1 (M26)."""

from __future__ import annotations

import json

from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    MotorDynamicSpec,
    quadratic_load,
)
from motorlab.dynamics.starting_methods import (
    AutotransformerConfig,
    DOLConfig,
    StarDeltaConfig,
    compare_starting_methods,
)
from motorlab.dynamics.thermal_envelope import ThermalLimits
from motorlab.integration.engcalc_contract import (
    CONTRACT_SCHEMA_VERSION,
    ProvenancedQuantity,
    build_engcalc_handoff_dto,
)
from motorlab.machines.induction.rotor import SingleCage


def _sample_bundle() -> tuple[list, ThermalLimits, MotorDynamicSpec]:
    spec = MotorDynamicSpec(
        v_line_source_v=380.0,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.75,
        x1_ohm=1.20,
        xm_ohm=32.0,
        rotor=SingleCage(r2_ohm=0.55, x2_ohm=1.40),
        j_total_kgm2=0.25,
        p_rot_w=95.0,
    )
    load = quadratic_load(40.0, 0.97 * spec.omega_s)
    feeder = FeederImpedance(
        r_grid_ohm=0.05,
        x_grid_ohm=0.12,
        r_xfmr_ohm=0.04,
        x_xfmr_ohm=0.18,
        r_cable_ohm=0.18,
        x_cable_ohm=0.06,
    )
    results = compare_starting_methods(
        spec,
        load,
        [
            DOLConfig(),
            StarDeltaConfig(switch_speed_ratio=0.80),
            AutotransformerConfig(tap=0.65, switch_speed_ratio=0.80),
        ],
        feeder=feeder,
    )
    limits = ThermalLimits(
        rated_current_a=15.0,
        locked_rotor_current_a=75.0,
        t_locked_cold_s=1.0,
        t_locked_hot_s=0.70,
        rotor_thermal_capacity_j=8000.0,
    )
    return results, limits, spec


def test_provenanced_quantity_validation() -> None:
    q = ProvenancedQuantity(
        value=12.5,
        unit="A",
        origin="catalog",
        source="WEG W22",
        status="ok",
        confidence="high",
    )
    assert q.unit == "A"
    assert q.origin == "catalog"


def test_build_engcalc_handoff_dto_serializes_cleanly() -> None:
    results, limits, spec = _sample_bundle()
    dto = build_engcalc_handoff_dto(
        motor_id="REF-7.5KW-4P",
        motor_source="WEG W22 synthetic ref",
        v_line_source_v=spec.v_line_source_v,
        freq_hz=spec.freq_hz,
        limits=limits,
        results=results,
        export_points=15,
    )
    parsed = json.loads(dto.to_json())
    assert parsed["schema"] == CONTRACT_SCHEMA_VERSION
    assert len(parsed["scenarios"]) == 3
    assert parsed["scenarios"][0]["max_voltage_drop_pct"]["status"] == "warning"
    assert parsed["scenarios"][1]["rotor_energy_j"]["status"] == "failed"
    assert parsed["scenarios"][2]["overall_status"] == "ok"
    assert len(parsed["scenarios"][2]["curve_i_of_t"]) == 15
