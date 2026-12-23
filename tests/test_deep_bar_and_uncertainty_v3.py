"""Testes unitarios de barra profunda continua e incerteza SVD (M18)."""

from __future__ import annotations

import numpy as np
import pytest

from motorlab.machines.induction.deep_bar import DeepBarContinuous
from motorlab.machines.induction.estimation.uncertainty_v3 import (
    compute_jacobian_uncertainty,
)


def test_deep_bar_skin_effect_increases_resistance_and_lowers_reactance() -> None:
    rotor = DeepBarContinuous(r2_dc_ohm=0.25, x2_slot_ohm=0.90, xi_ref=2.6, x2_end_ohm=0.15)
    r_run, x_run = rotor.effective_parameters(0.02)
    r_st, x_st = rotor.effective_parameters(1.0)

    # Em regime nominal xi e pequeno -> proximo de DC
    assert abs(r_run - 0.25) < 0.02
    assert abs(x_run - 1.05) < 0.02
    # Em rotor bloqueado -> R_2 sobe muito e X_2 cai pelo efeito pelicular
    assert r_st > 2.2 * r_run
    assert x_st < x_run
    assert x_st > 0.15


def test_deep_bar_admittance_handles_zero_slip_and_arrays() -> None:
    rotor = DeepBarContinuous(r2_dc_ohm=0.3, x2_slot_ohm=0.8, xi_ref=2.0)
    assert rotor.admittance(0.0) == 0j
    s_arr = np.array([0.0, 0.02, 0.2, 1.0])
    y_arr = rotor.admittance(s_arr)
    assert y_arr.shape == (4,)
    assert y_arr[0] == 0j
    assert np.all(np.isfinite(y_arr[1:]))
    assert np.all(y_arr[1:].real > 0.0)


def test_jacobian_uncertainty_well_conditioned_linear_fit() -> None:
    t = np.linspace(0.0, 5.0, 20)
    true_x = np.array([2.0, 3.0])
    y = true_x[0] * t + true_x[1]

    def res(x: np.ndarray) -> np.ndarray:
        return (x[0] * t + x[1]) - y

    rep = compute_jacobian_uncertainty(res, true_x, ("a", "b"))
    assert rep.effective_rank == 2
    assert rep.collinear_warning is None
    assert rep.condition_number < 100.0
    assert rep.std_errors[0] == pytest.approx(0.0, abs=1e-9)


def test_jacobian_uncertainty_flags_collinear_parameters() -> None:
    # Modelo depende apenas de (x0 + x1): direcao nao identificavel
    def res(x: np.ndarray) -> np.ndarray:
        return np.array([(x[0] + x[1]) - 5.0, 2.0 * (x[0] + x[1]) - 10.0])

    rep = compute_jacobian_uncertainty(res, np.array([2.0, 3.0]), ("p1", "p2"))
    assert rep.effective_rank == 1
    assert rep.collinear_warning is not None
    assert "posto deficiente" in rep.collinear_warning.lower()
