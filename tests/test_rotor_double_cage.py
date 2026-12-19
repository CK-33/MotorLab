"""Testes unitários e invariantes físicos do rotor de dupla gaiola (M11)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from motorlab.machines.induction.rotor import DoubleCage, RotorModel, SingleCage


def _sample_double_cage() -> DoubleCage:
    """Parâmetros típicos de dupla gaiola (R_o > R_i > 0, X_i > X_o >= 0)."""
    return DoubleCage(r_o_ohm=1.80, x_o_ohm=0.45, r_i_ohm=0.35, x_i_ohm=1.60)


def test_double_cage_satisfies_protocol() -> None:
    dc = _sample_double_cage()
    assert isinstance(dc, RotorModel)


@pytest.mark.parametrize(
    ("r_o", "x_o", "r_i", "x_i"),
    [
        (0.0, 0.4, 0.3, 1.5),
        (1.0, 0.4, 0.0, 1.5),
        (1.0, 0.4, -0.2, 1.5),
        (0.35, 0.4, 0.35, 1.5),  # R_o == R_i viola quebra de simetria
        (0.25, 0.4, 0.35, 1.5),  # R_o < R_i viola quebra de simetria
        (1.8, -0.1, 0.35, 1.5),  # X_o < 0
        (1.8, 1.6, 0.35, 1.6),  # X_i == X_o viola quebra de simetria
        (1.8, 2.0, 0.35, 1.6),  # X_i < X_o viola quebra de simetria
        (math.inf, 0.4, 0.35, 1.6),
        (1.8, math.nan, 0.35, 1.6),
    ],
)
def test_double_cage_symmetry_breaking_and_validation(
    r_o: float, x_o: float, r_i: float, x_i: float
) -> None:
    with pytest.raises(ValueError):
        DoubleCage(r_o_ohm=r_o, x_o_ohm=x_o, r_i_ohm=r_i, x_i_ohm=x_i)


def test_admittance_zero_and_negative_zero_no_singularity() -> None:
    dc = _sample_double_cage()
    for s_val in (0.0, -0.0):
        y_o, y_i = dc.branch_admittances(s_val)
        y_r = dc.admittance(s_val)
        assert y_o == 0.0 + 0.0j
        assert y_i == 0.0 + 0.0j
        assert y_r == 0.0 + 0.0j
        assert not math.copysign(1.0, y_r.real) < 0.0
        assert not math.copysign(1.0, y_r.imag) < 0.0


def test_admittance_matches_analytical_reference_points() -> None:
    dc = _sample_double_cage()
    for s_val in (-0.05, 0.02, 0.25, 1.0, 2.0):
        expected_o = s_val / (dc.r_o_ohm + 1j * s_val * dc.x_o_ohm)
        expected_i = s_val / (dc.r_i_ohm + 1j * s_val * dc.x_i_ohm)
        y_o, y_i = dc.branch_admittances(s_val)
        y_r = dc.admittance(s_val)
        assert np.isclose(y_o, expected_o, rtol=1e-13, atol=1e-15)
        assert np.isclose(y_i, expected_i, rtol=1e-13, atol=1e-15)
        assert np.isclose(y_r, expected_o + expected_i, rtol=1e-13, atol=1e-15)


def test_admittance_sign_motor_and_generator() -> None:
    dc = _sample_double_cage()
    s_pos = np.array([1e-5, 0.01, 0.05, 0.3, 1.0, 1.8])
    y_pos = dc.admittance(s_pos)
    y_neg = dc.admittance(-s_pos)
    assert np.all(y_pos.real > 0.0)
    assert np.all(y_pos.imag < 0.0)
    assert np.all(y_neg.real < 0.0)
    assert np.all(y_neg.imag < 0.0)
    # Simetria par/ímpar: Re(Y_r(-s)) = -Re(Y_r(s)), Im(Y_r(-s)) = Im(Y_r(s)).
    assert np.allclose(y_neg.real, -y_pos.real, rtol=1e-13, atol=1e-15)
    assert np.allclose(y_neg.imag, y_pos.imag, rtol=1e-13, atol=1e-15)


def test_admittance_derivative_matches_central_difference() -> None:
    dc = _sample_double_cage()
    h = 1e-6
    for s_val in (-0.5, 0.0, 0.02, 0.25, 1.0, 1.8):
        dy_exact = dc.admittance_derivative(s_val)
        dy_num = (dc.admittance(s_val + h) - dc.admittance(s_val - h)) / (2.0 * h)
        assert np.isclose(dy_exact, dy_num, rtol=1e-7, atol=1e-9)


def test_admittance_vectorized_matches_scalar() -> None:
    dc = _sample_double_cage()
    slips = np.array([-0.5, -0.0, 0.0, 1e-4, 0.03, 0.4, 1.0, 2.0])
    y_vec = dc.admittance(slips)
    dy_vec = dc.admittance_derivative(slips)
    assert y_vec.dtype == np.complex128
    assert dy_vec.dtype == np.complex128
    for idx, s_val in enumerate(slips):
        assert np.isclose(y_vec[idx], dc.admittance(float(s_val)), rtol=1e-14, atol=1e-15)
        assert np.isclose(
            dy_vec[idx], dc.admittance_derivative(float(s_val)), rtol=1e-14, atol=1e-15
        )


def test_effective_parameters_limit_and_skin_effect() -> None:
    dc = _sample_double_cage()
    r0, x0 = dc.effective_parameters(0.0)
    r_sum = dc.r_o_ohm + dc.r_i_ohm
    r0_expected = (dc.r_o_ohm * dc.r_i_ohm) / r_sum
    x0_expected = (dc.r_i_ohm**2 * dc.x_o_ohm + dc.r_o_ohm**2 * dc.x_i_ohm) / (r_sum**2)
    assert np.isclose(r0, r0_expected, rtol=1e-13)
    assert np.isclose(x0, x0_expected, rtol=1e-13)

    # Continuidade quando s -> 0.
    r_eps, x_eps = dc.effective_parameters(1e-7)
    assert np.isclose(r_eps, r0, rtol=1e-10)
    assert np.isclose(x_eps, x0, rtol=1e-10)

    # Identidade s / Y_r(s) = R_eff(s) + j * s * X_eff(s) para s != 0.
    slips = np.array([1e-3, 0.02, 0.1, 0.5, 1.0, 2.0])
    r_eff, x_eff = dc.effective_parameters(slips)
    z_scaled = slips / dc.admittance(slips)
    assert np.allclose(z_scaled.real, r_eff, rtol=1e-13, atol=1e-15)
    assert np.allclose(z_scaled.imag, slips * x_eff, rtol=1e-13, atol=1e-15)

    # Efeito pelicular: em s = 1, R_eff sobe e X_eff cai em relação a s = 0.
    r1, x1 = dc.effective_parameters(1.0)
    assert r1 > r0
    assert x1 < x0


def test_current_redistribution_toward_outer_cage_with_slip() -> None:
    dc = _sample_double_cage()
    v_gap = 200.0 + 0.0j
    slips = np.array([1e-3, 0.02, 0.08, 0.25, 0.6, 1.0])
    i_o, i_i = dc.branch_currents(v_gap, slips)
    ratio = np.abs(i_o) / np.abs(i_i)
    # Razão |I_o| / |I_i| deve crescer estritamente com o escorregamento.
    assert np.all(np.diff(ratio) > 0.0)


def test_branch_copper_losses_match_slip_times_airgap_power() -> None:
    dc = _sample_double_cage()
    v_gap = 210.0 - 15.0j
    slips = np.array([-0.2, 0.0, 1e-4, 0.03, 0.25, 1.0, 1.5])
    p_o, p_i = dc.branch_copper_losses(v_gap, slips, phases=3)
    p_ag = 3.0 * (abs(v_gap) ** 2) * dc.admittance(slips).real
    assert np.all(p_o >= 0.0)
    assert np.all(p_i >= 0.0)
    assert np.allclose(p_o + p_i, slips * p_ag, rtol=1e-12, atol=1e-12)


def test_branch_copper_losses_rejects_nonpositive_phases() -> None:
    dc = _sample_double_cage()
    with pytest.raises(ValueError):
        dc.branch_copper_losses(200.0, 0.05, phases=0)


def test_impedance_scalar_zero_raises_and_nonzero_is_reciprocal() -> None:
    dc = _sample_double_cage()
    with pytest.raises(ValueError):
        dc.impedance(0.0)
    s_val = 0.04
    assert np.isclose(dc.impedance(s_val) * dc.admittance(s_val), 1.0 + 0.0j, rtol=1e-13)
    z_arr = dc.impedance(np.array([0.0, 0.04, 1.0]))
    assert np.isinf(z_arr[0].real) or np.isnan(z_arr[0].real)
    assert np.isclose(z_arr[1] * dc.admittance(0.04), 1.0 + 0.0j, rtol=1e-13)


def test_asymptotic_reduction_to_single_cage() -> None:
    """No limite R_o -> inf, X_o = 0, DoubleCage reduz-se a SingleCage(R_i, X_i).

    A perturbação residual em R_eff escala com s^2 * X_i^2 / R_o (~1e-11 em s=2, R_o=1e12).
    """
    sc = SingleCage(r2_ohm=0.35, x2_ohm=1.60)
    dc_lim = DoubleCage(r_o_ohm=1e12, x_o_ohm=0.0, r_i_ohm=0.35, x_i_ohm=1.60)
    slips = np.array([-0.5, 0.0, 1e-4, 0.02, 0.2, 1.0, 2.0])
    assert np.allclose(dc_lim.admittance(slips), sc.admittance(slips), rtol=1e-11, atol=1e-12)
    assert np.allclose(
        dc_lim.admittance_derivative(slips),
        sc.admittance_derivative(slips),
        rtol=1e-11,
        atol=1e-12,
    )
    r_dc, x_dc = dc_lim.effective_parameters(slips)
    r_sc, x_sc = sc.effective_parameters(slips)
    assert np.allclose(r_dc, r_sc, rtol=1e-10, atol=1e-11)
    assert np.allclose(x_dc, x_sc, rtol=1e-11, atol=1e-12)
