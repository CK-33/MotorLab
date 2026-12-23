"""Testes unitarios para saturacao magnetica Xm(Im) (M25)."""

from __future__ import annotations

import math

from motorlab.machines.induction.saturation import (
    SaturationCurve,
    solve_saturated_operating_point,
    sweep_no_load_saturation,
)


def test_saturation_curve_calibration_is_exact() -> None:
    curve = SaturationCurve.from_rated_point(
        xm_rated_ohm=32.0,
        i_mag_rated_a=6.8,
        sat_factor_at_rated=0.88,
        exponent=2.0,
    )
    assert math.isclose(curve.xm_ohm(6.8), 32.0, rel_tol=1e-6)
    assert curve.xm_ohm(0.0) > 32.0
    assert curve.xm_ohm(15.0) < 32.0


def test_saturated_solver_converges_and_increases_no_load_current() -> None:
    curve = SaturationCurve.from_rated_point(
        xm_rated_ohm=32.0,
        i_mag_rated_a=6.8,
        sat_factor_at_rated=0.85,
        exponent=2.0,
    )
    linear = SaturationCurve(xm_unsat_ohm=curve.xm_unsat_ohm, i_sat_a=1e12, exponent=2.0)

    pt_lin = solve_saturated_operating_point(
        v_line_v=418.0,  # +10% sobretensao
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.75,
        x1_ohm=1.20,
        r2_ohm=0.55,
        x2_ohm=1.40,
        curve=linear,
        slip=0.002,
    )
    pt_sat = solve_saturated_operating_point(
        v_line_v=418.0,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.75,
        x1_ohm=1.20,
        r2_ohm=0.55,
        x2_ohm=1.40,
        curve=curve,
        slip=0.002,
    )
    assert pt_lin.converged
    assert pt_sat.converged
    assert pt_sat.xm_ratio < 0.88
    assert pt_sat.current_a > pt_lin.current_a


def test_sweep_no_load_saturation_is_superlinear() -> None:
    curve = SaturationCurve.from_rated_point(
        xm_rated_ohm=32.0,
        i_mag_rated_a=6.8,
        sat_factor_at_rated=0.85,
        exponent=2.0,
    )
    v_list = [200.0, 380.0, 440.0]
    i_lin, i_sat = sweep_no_load_saturation(
        v_lines_v=v_list,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.75,
        x1_ohm=1.20,
        r2_ohm=0.55,
        x2_ohm=1.40,
        curve=curve,
    )
    assert len(i_lin) == 3 and len(i_sat) == 3
    assert i_sat[-1] / i_lin[-1] > i_sat[0] / i_lin[0]
