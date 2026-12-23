"""Testes unitarios do estimador 7d (M17)."""

from __future__ import annotations

import pytest

from motorlab.machines.induction.estimation.double_cage_7c import (
    DoubleCageTrainingTargets,
)
from motorlab.machines.induction.estimation.double_cage_7d import (
    DoubleCage7dConfig,
    PartialLoadSpec,
    ValleyAnchor,
    build_partial_load_points,
    estimate_double_cage_7d,
)
from motorlab.validation.catalog_curves import BlindSplit, CatalogCurves


def _weg_075_2p() -> DoubleCageTrainingTargets:
    return DoubleCageTrainingTargets(
        v_line_v=380.0,
        freq_hz=60.0,
        poles=2,
        rated_power_w=750.0,
        rated_speed_rpm=3440.0,
        rated_current_a=1.73,
        power_factor_rated=0.82,
        efficiency_rated=0.805,
        i0_a=1.02,
        ip_in=6.6,
        cp_cn=3.0,
        cmax_cn=3.3,
    )


def _abb_75_4p_50hz() -> DoubleCageTrainingTargets:
    return DoubleCageTrainingTargets(
        v_line_v=400.0,
        freq_hz=50.0,
        poles=4,
        rated_power_w=75000.0,
        rated_speed_rpm=1486.0,
        rated_current_a=133.0,
        power_factor_rated=0.85,
        efficiency_rated=0.957,
        i0_a=50.0,
        ip_in=7.4,
        cp_cn=2.5,
        cmax_cn=2.8,
    )


def test_build_partial_load_points_computes_current() -> None:
    t = _abb_75_4p_50hz()
    pts = build_partial_load_points(
        t,
        (
            PartialLoadSpec(0.75, 0.958, 0.81),
            PartialLoadSpec(0.50, 0.953, 0.73),
        ),
    )
    assert len(pts) == 2
    assert pts[0][0] == pytest.approx(0.75 * t.slip_rated)
    assert 80.0 < pts[0][1] < 120.0
    assert pts[1][2] == pytest.approx(0.73)


def test_estimate_7d_prot_auto_reduces_small_2p_eta_error() -> None:
    t = _weg_075_2p()
    split = BlindSplit(test_curves=CatalogCurves(motor_id="W075", label="W075"))
    res_zero = estimate_double_cage_7d(
        t, split, DoubleCage7dConfig(p_rot_mode="zero", n_starts=4, max_nfev=150)
    )
    res_auto = estimate_double_cage_7d(
        t, split, DoubleCage7dConfig(p_rot_mode="auto", n_starts=4, max_nfev=150)
    )
    assert res_zero.calibration_mode == "plate_only"
    assert res_auto.p_rot_estimate.watts > 20.0
    assert abs(res_auto.errors["eta_err_pct"]) < abs(res_zero.errors["eta_err_pct"])


def test_estimate_7d_valley_anchor_calibrates_cmin() -> None:
    t = _abb_75_4p_50hz()
    split = BlindSplit(test_curves=CatalogCurves(motor_id="ABB75", label="ABB75"))
    anchor = ValleyAnchor(c_min_pu=2.30, s_min=0.20, weight=2.0)
    res = estimate_double_cage_7d(
        t,
        split,
        DoubleCage7dConfig(p_rot_mode="auto", n_starts=4, max_nfev=150),
        valley_anchor=anchor,
    )
    assert res.calibration_mode == "calibrated_with_cmin"
    assert res.c_min_pred is not None
    assert abs(res.c_min_pred - 2.30) < 0.25
    assert res.rotor.r_o_ohm > res.rotor.r_i_ohm
    assert res.rotor.x_i_ohm > res.rotor.x_o_ohm
