"""Testes unitários das curvas de catálogo, incertezas e split cego (M12)."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from motorlab.validation.catalog_curves import (
    DEFAULT_ACCEPTANCE_V2,
    FORBIDDEN_TEST_KEYS,
    MD1_CURVES,
    REFERENCE_CATALOG_CURVES,
    WEG_11407291_CURVES,
    WEG_11407736_CURVES,
    BlindSplit,
    CatalogCurves,
    CurrentSpeedPoint,
    CurveUncertainty,
    TorqueSpeedPoint,
)


def test_weg_11407291_reference_values() -> None:
    c = WEG_11407291_CURVES
    assert c.motor_id == "11407291"
    assert c.has_torque_curve
    assert c.has_current_curve
    assert not c.is_underdetermined_for_double_cage
    assert c.c_min_pu == pytest.approx(2.05)
    assert c.peak_speed_ratio_range == (0.72, 0.78)
    s_lo, s_hi = c.peak_slip_range  # type: ignore[misc]
    assert np.isclose(s_lo, 0.22, atol=1e-12)
    assert np.isclose(s_hi, 0.28, atol=1e-12)
    assert np.isclose(c.peak_slip_center, 0.25, atol=1e-12)  # type: ignore[arg-type]
    assert c.uncertainty == CurveUncertainty(torque_pu=0.05, current_pu=0.20, speed_pct=3.0)


def test_reference_registry_contains_exactly_three_motors() -> None:
    assert set(REFERENCE_CATALOG_CURVES.keys()) == {"11407291", "11407736", "MD-1"}


def test_underdetermined_flags_for_5k5_and_md1() -> None:
    assert not WEG_11407736_CURVES.has_torque_curve
    assert WEG_11407736_CURVES.is_underdetermined_for_double_cage
    assert not MD1_CURVES.has_torque_curve
    assert MD1_CURVES.is_underdetermined_for_double_cage


def test_arrays_sorted_by_ascending_slip_and_float64() -> None:
    slips_t, torques = WEG_11407291_CURVES.torque_arrays()
    slips_i, currents = WEG_11407291_CURVES.current_arrays()
    assert slips_t.dtype == np.float64
    assert torques.dtype == np.float64
    assert slips_i.dtype == np.float64
    assert currents.dtype == np.float64
    assert np.all(np.diff(slips_t) > 0.0)
    assert np.all(np.diff(slips_i) > 0.0)
    # Em s = 1 (n/n_s = 0), partida: torque 2,60 pu e corrente 9,40 pu.
    assert np.isclose(slips_t[-1], 1.0)
    assert np.isclose(torques[-1], 2.60)
    assert np.isclose(currents[-1], 9.40)


def test_empty_arrays_for_underdetermined_motor() -> None:
    slips_t, torques = WEG_11407736_CURVES.torque_arrays()
    slips_i, currents = WEG_11407736_CURVES.current_arrays()
    assert slips_t.size == 0
    assert torques.size == 0
    assert slips_i.size == 0
    assert currents.size == 0


def test_immutability_of_catalog_curves() -> None:
    with pytest.raises(FrozenInstanceError):
        WEG_11407291_CURVES.c_min_pu = 1.90  # type: ignore[misc]


@pytest.mark.parametrize(
    ("speed_ratio", "torque_pu"),
    [(-0.01, 2.0), (1.01, 2.0), (math.nan, 2.0), (0.5, math.inf)],
)
def test_torque_point_validation(speed_ratio: float, torque_pu: float) -> None:
    with pytest.raises(ValueError):
        TorqueSpeedPoint(speed_ratio=speed_ratio, torque_pu=torque_pu)


@pytest.mark.parametrize(
    ("speed_ratio", "current_pu"),
    [(-0.05, 5.0), (1.2, 5.0), (0.5, 0.0), (0.5, -1.0), (0.5, math.nan)],
)
def test_current_point_validation(speed_ratio: float, current_pu: float) -> None:
    with pytest.raises(ValueError):
        CurrentSpeedPoint(speed_ratio=speed_ratio, current_pu=current_pu)


@pytest.mark.parametrize(
    ("torque_pu", "current_pu", "speed_pct"),
    [(-0.01, 0.2, 3.0), (0.05, -0.1, 3.0), (0.05, 0.2, -1.0), (math.inf, 0.2, 3.0)],
)
def test_uncertainty_validation(torque_pu: float, current_pu: float, speed_pct: float) -> None:
    with pytest.raises(ValueError):
        CurveUncertainty(torque_pu=torque_pu, current_pu=current_pu, speed_pct=speed_pct)


def test_catalog_curves_validation() -> None:
    with pytest.raises(ValueError):
        CatalogCurves(motor_id="   ", label="vazio")
    with pytest.raises(ValueError):
        CatalogCurves(motor_id="X", label="cmin negativo", c_min_pu=-0.1)
    with pytest.raises(ValueError):
        CatalogCurves(motor_id="X", label="faixa invertida", peak_speed_ratio_range=(0.8, 0.7))
    with pytest.raises(ValueError):
        CatalogCurves(motor_id="X", label="faixa fora", peak_speed_ratio_range=(0.7, 1.1))


def test_blind_split_blocks_leakage_in_init_and_check() -> None:
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    # Escalares permitidos de treino não geram erro.
    split.assert_no_leakage({"rated_power_w", "i0_a", "ip_in", "cp_cn", "cmax_cn"})

    # Qualquer chave de teste cego deve falhar imediatamente.
    for key in sorted(FORBIDDEN_TEST_KEYS):
        with pytest.raises(ValueError):
            split.assert_no_leakage({"ip_in", key})

    with pytest.raises(ValueError):
        BlindSplit(
            test_curves=WEG_11407291_CURVES,
            train_keys=frozenset({"ip_in", "c_min_pu"}),
        )


def test_acceptance_thresholds_v2_match_approved_values() -> None:
    t = DEFAULT_ACCEPTANCE_V2
    assert t.ip_in_rel_tol == pytest.approx(0.10)
    assert t.cp_cn_rel_tol == pytest.approx(0.10)
    assert t.cmax_cn_rel_tol == pytest.approx(0.05)
    assert t.s_max_speed_pp_tol == pytest.approx(5.0)
    assert t.curve_torque_pu_tol == pytest.approx(0.20)
    assert t.c_min_pu_tol == pytest.approx(0.20)
    assert t.nominal_degradation_pp_tol == pytest.approx(1.0)


def test_extensibility_for_future_motor_battery() -> None:
    """Confirma que novos motores podem ser instanciados sem alterar o módulo."""
    synthetic = CatalogCurves(
        motor_id="SYN-TEST-01",
        label="Motor sintético futuro",
        torque_points=(
            TorqueSpeedPoint(0.0, 2.2),
            TorqueSpeedPoint(0.3, 1.9),
            TorqueSpeedPoint(0.6, 2.6),
            TorqueSpeedPoint(0.85, 2.9),
        ),
    )
    assert synthetic.has_torque_curve
    assert not synthetic.has_current_curve
    assert not synthetic.is_underdetermined_for_double_cage
