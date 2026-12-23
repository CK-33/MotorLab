"""Testes unitarios para os metodos de partida do M20."""

from __future__ import annotations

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
    simulate_starting_method,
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


def _weak_feeder() -> FeederImpedance:
    return FeederImpedance(
        r_grid_ohm=0.05,
        x_grid_ohm=0.12,
        r_xfmr_ohm=0.04,
        x_xfmr_ohm=0.18,
        r_cable_ohm=0.18,
        x_cable_ohm=0.06,
    )


def test_star_delta_reduces_initial_current_and_voltage_drop() -> None:
    spec = _sample_spec()
    omega_r = 0.97 * spec.omega_s
    load = quadratic_load(40.0, omega_r)
    feeder = _weak_feeder()

    res_dol = simulate_starting_method(spec, load, DOLConfig(), feeder=feeder)
    res_yd = simulate_starting_method(
        spec, load, StarDeltaConfig(switch_speed_ratio=0.80), feeder=feeder
    )

    assert res_dol.converged
    assert res_yd.converged
    assert res_yd.switch_time_actual_s is not None
    assert res_yd.peak_line_current_a < res_dol.peak_line_current_a
    assert res_yd.i_line_a[0] < 0.40 * res_dol.i_line_a[0]
    assert res_yd.start_time_s is not None
    assert res_dol.start_time_s is not None
    assert res_yd.start_time_s > res_dol.start_time_s


def test_autotransformer_tap_scales_initial_line_current() -> None:
    spec = _sample_spec()
    omega_r = 0.97 * spec.omega_s
    load = quadratic_load(40.0, omega_r)
    rigid = FeederImpedance()

    res_dol = simulate_starting_method(spec, load, DOLConfig(), feeder=rigid)
    res_at = simulate_starting_method(
        spec,
        load,
        AutotransformerConfig(tap=0.65, switch_speed_ratio=0.80),
        feeder=rigid,
    )

    assert res_dol.converged
    assert res_at.converged
    assert res_at.v_bus_pu[0] == 1.0
    assert math.isclose(res_at.i_line_a[0] / res_dol.i_line_a[0], 0.65**2, rel_tol=1e-4)
    assert math.isclose(res_at.i_motor_a[0] / res_dol.i_motor_a[0], 0.65, rel_tol=1e-4)


def test_soft_starter_enforces_current_limit_and_compares_all() -> None:
    spec = _sample_spec()
    omega_r = 0.97 * spec.omega_s
    load = quadratic_load(40.0, omega_r)
    feeder = _weak_feeder()

    i_lim = 45.0
    results = compare_starting_methods(
        spec,
        load,
        [
            DOLConfig(),
            StarDeltaConfig(switch_speed_ratio=0.80),
            AutotransformerConfig(tap=0.65, switch_speed_ratio=0.80),
            SoftStarterConfig(v_init_pu=0.35, ramp_time_s=2.5, current_limit_a=i_lim),
        ],
        feeder=feeder,
    )

    assert len(results) == 4
    res_ss = results[3]
    assert res_ss.converged
    assert res_ss.peak_line_current_a <= i_lim * 1.005
    assert res_ss.max_voltage_drop_pct < results[0].max_voltage_drop_pct
