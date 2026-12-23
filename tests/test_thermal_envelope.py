"""Testes unitarios para o envelope termico e exportacao de protecao (M21)."""

from __future__ import annotations

import json
import math

from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    MotorDynamicSpec,
    quadratic_load,
)
from motorlab.dynamics.starting_methods import (
    AutotransformerConfig,
    DOLConfig,
    SoftStarterConfig,
    StarDeltaConfig,
    compare_starting_methods,
)
from motorlab.dynamics.thermal_envelope import (
    ThermalLimits,
    assess_thermal_envelope,
    build_thermal_limit_curve,
    compare_thermal_envelopes,
    export_protection_bundle,
)
from motorlab.machines.induction.rotor import SingleCage


def _sample_spec() -> MotorDynamicSpec:
    return MotorDynamicSpec(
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


def _sample_limits() -> ThermalLimits:
    # Limite apertado para evidenciar diferenca entre frio e quente.
    return ThermalLimits(
        rated_current_a=15.0,
        locked_rotor_current_a=75.0,
        t_locked_cold_s=1.0,
        t_locked_hot_s=0.70,
        rotor_thermal_capacity_j=8000.0,
    )


def test_thermal_limits_curve_and_inverse_square_law() -> None:
    limits = _sample_limits()
    assert math.isclose(limits.i2t_limit_cold_a2s, 5625.0)
    assert math.isclose(limits.i2t_limit_hot_a2s, 3937.5)
    assert limits.thermal_curve_time_s(10.0, state="hot") is None

    i_pts, t_cold, t_hot = build_thermal_limit_curve(limits, n_points=20)
    assert len(i_pts) == 20
    assert all(tc >= th for tc, th in zip(t_cold, t_hot, strict=True))


def test_assess_methods_flags_rotor_and_hot_thermal_margin() -> None:
    spec = _sample_spec()
    omega_r = 0.97 * spec.omega_s
    load = quadratic_load(40.0, omega_r)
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
            SoftStarterConfig(v_init_pu=0.35, ramp_time_s=2.5, current_limit_a=45.0),
        ],
        feeder=feeder,
    )
    assessments = compare_thermal_envelopes(results, _sample_limits())

    assert len(assessments) == 4
    # Y-Delta reduz I2t na linha, mas excede capacidade declarada do rotor (8000 J).
    assert assessments[1].rotor_status == "excedido"
    assert assessments[1].status == "REPROVADO"
    # Soft-starter excede limite quente (3937.5 A2s) mas passa a frio (5625 A2s).
    assert assessments[3].cold_ok
    assert not assessments[3].hot_ok
    assert assessments[3].status == "APROVADO_SO_FRIO"
    # Autotrafo passa tanto a frio quanto a quente e no rotor.
    assert assessments[2].status == "APROVADO"


def test_protection_bundle_is_json_serializable() -> None:
    spec = _sample_spec()
    omega_r = 0.97 * spec.omega_s
    load = quadratic_load(40.0, omega_r)
    results = compare_starting_methods(spec, load, [DOLConfig()])
    limits = ThermalLimits(
        rated_current_a=15.0,
        locked_rotor_current_a=75.0,
        t_locked_cold_s=10.0,
        t_locked_hot_s=6.0,
    )
    item = assess_thermal_envelope(results[0], limits, export_points=12)
    bundle = export_protection_bundle([item], limits)

    encoded = json.dumps(bundle)
    decoded = json.loads(encoded)
    assert decoded["schema"] == "motorlab.protection_bundle.v1"
    assert item.rotor_status == "sem_limite_declarado"
    assert len(decoded["assessments"][0]["curve_i_of_t"]) == 12
