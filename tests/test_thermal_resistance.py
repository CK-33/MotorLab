"""Testes unitarios para o acoplamento termico R(T) do M23."""

from __future__ import annotations

import math

from motorlab.dynamics.electromechanical import (
    FeederImpedance,
    MotorDynamicSpec,
    quadratic_load,
)
from motorlab.machines.induction.rotor import SingleCage
from motorlab.machines.induction.thermal_resistance import (
    T_K_ALUMINUM_C,
    T_K_COPPER_C,
    adjust_stator_rotor_resistances,
    compare_cold_vs_hot_start,
    reference_temp_for_class,
    scale_resistance,
)


def test_scale_resistance_ieee_constants() -> None:
    r_cu_115 = scale_resistance(1.0, 25.0, 115.0, material="copper")
    r_al_115 = scale_resistance(1.0, 25.0, 115.0, material="aluminum")

    assert math.isclose(r_cu_115, (T_K_COPPER_C + 115.0) / (T_K_COPPER_C + 25.0), rel_tol=1e-9)
    assert math.isclose(r_al_115, (T_K_ALUMINUM_C + 115.0) / (T_K_ALUMINUM_C + 25.0), rel_tol=1e-9)
    assert r_al_115 > r_cu_115
    assert reference_temp_for_class("f") == 115.0


def test_adjust_stator_rotor_independent_materials() -> None:
    adj = adjust_stator_rotor_resistances(
        0.75,
        0.55,
        t_ref_c=25.0,
        t_stator_c=115.0,
        t_rotor_c=130.0,
        stator_material="copper",
        rotor_material="aluminum",
    )
    assert adj.r1_ohm > 0.75
    assert adj.r2_ohm > 0.55
    assert adj.r2_factor > adj.r1_factor


def test_cold_vs_hot_start_shifts_current_and_time() -> None:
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
    load = quadratic_load(30.0, 0.97 * spec.omega_s)
    feeder = FeederImpedance(
        r_grid_ohm=0.05,
        x_grid_ohm=0.12,
        r_xfmr_ohm=0.04,
        x_xfmr_ohm=0.18,
        r_cable_ohm=0.18,
        x_cable_ohm=0.06,
    )

    cmp = compare_cold_vs_hot_start(
        spec,
        load,
        r2_ref_ohm=0.55,
        x2_ohm=1.40,
        feeder=feeder,
        t_cold_c=25.0,
        t_hot_c=115.0,
    )
    assert cmp.cold_result.converged
    assert cmp.hot_result.converged
    # Em temperatura maior, R1/R2 sobem -> corrente de pico cai.
    assert cmp.hot_result.peak_current_a < cmp.cold_result.peak_current_a
    assert cmp.delta_peak_current_pct < 0.0
    assert cmp.delta_start_time_pct is not None
