"""Testes unitários do Módulo 10 — Admitância de rotor Y_r(s) e extremos de conjugado."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pytest

from motorlab.machines.induction import (
    InductionCircuitParams,
    RotorModel,
    SingleCage,
    breakdown_torque,
    build_hybrid_slip_grid,
    compute_thevenin,
    find_stationary_extrema,
    quotient_rule_derivative_numerator,
    solve_equivalent_circuit_v1,
    solve_operating_point,
    solve_sweep,
    starting_torque,
    torque_speed_curve,
    verify_power_balance,
)


def _classic_chapman_motor() -> InductionCircuitParams:
    """Motor clássico de referência (4 polos, 60 Hz, 460 V linha Y, 265.58 V fase).

    Parâmetros equivalentes típicos (Chapman / IEEE):
    R1 = 0.641 ohm, X1 = 1.106 ohm, R2' = 0.332 ohm, X2' = 0.464 ohm, Xm = 26.3 ohm.
    """
    return InductionCircuitParams(
        v_phase_v=460.0 / math.sqrt(3.0),
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.641,
        x1_ohm=1.106,
        xm_ohm=26.3,
        rotor=SingleCage(r2_ohm=0.332, x2_ohm=0.464),
        p_rot_w=1100.0,
    )


def _analytical_single_cage_breakdown(
    params: InductionCircuitParams, regime: str = "motoring"
) -> tuple[float, float]:
    """Fórmula analítica exata de Thévenin para rotor de gaiola simples."""
    assert isinstance(params.rotor, SingleCage)
    th = params.thevenin
    r_th, x_th = th.r_th, th.x_th
    r2, x2 = params.rotor.r2_ohm, params.rotor.x2_ohm
    hyp = math.hypot(r_th, x_th + x2)
    if regime == "motoring":
        s_max = r2 / hyp
        t_max = (params.phases * th.v_th_mag**2) / (2.0 * params.omega_s * (r_th + hyp))
    else:
        s_max = -r2 / hyp
        t_max = (params.phases * th.v_th_mag**2) / (2.0 * params.omega_s * (r_th - hyp))
    return s_max, t_max


def _legacy_v1_impedance_solver(
    params: InductionCircuitParams, s: float
) -> tuple[complex, float, float]:
    """Implementação de referência v1 baseada em impedância Z_r(s) = R2'/s + j X2'."""
    assert isinstance(params.rotor, SingleCage)
    z1 = complex(params.r1_ohm, params.x1_ohm)
    if params.rc_ohm is None:
        zm = complex(0.0, params.xm_ohm)
    else:
        zm = 1.0 / (1.0 / params.rc_ohm + 1.0 / complex(0.0, params.xm_ohm))
    zr = complex(params.rotor.r2_ohm / s, params.rotor.x2_ohm)
    z_eq = z1 + (zm * zr) / (zm + zr)
    i1 = params.v_phase_v / z_eq
    i2 = i1 * zm / (zm + zr)
    p_ag = params.phases * (abs(i2) ** 2) * (params.rotor.r2_ohm / s)
    t_em = p_ag / params.omega_s
    return i1, p_ag, t_em


def test_single_cage_satisfies_protocol() -> None:
    rotor = SingleCage(r2_ohm=0.332, x2_ohm=0.464)
    assert isinstance(rotor, RotorModel)


def test_single_cage_validation() -> None:
    with pytest.raises(ValueError):
        SingleCage(r2_ohm=0.0, x2_ohm=0.5)
    with pytest.raises(ValueError):
        SingleCage(r2_ohm=-0.1, x2_ohm=0.5)
    with pytest.raises(ValueError):
        SingleCage(r2_ohm=0.2, x2_ohm=-0.01)
    with pytest.raises(ValueError):
        SingleCage(r2_ohm=float("nan"), x2_ohm=0.5)


def test_admittance_zero_and_negative_zero_no_singularity() -> None:
    rotor = SingleCage(r2_ohm=0.332, x2_ohm=0.464)
    assert rotor.admittance(0.0) == 0.0 + 0.0j
    assert rotor.admittance(-0.0) == 0.0 + 0.0j
    assert rotor.admittance_derivative(0.0) == pytest.approx(1.0 / 0.332)
    with pytest.raises(ValueError):
        rotor.impedance(0.0)


def test_admittance_sign_and_reciprocal_identity() -> None:
    rotor = SingleCage(r2_ohm=0.4, x2_ohm=0.9)
    for s in (-1.0, -0.1, -1e-5, 1e-5, 0.03, 0.2, 1.0, 2.5):
        y_r = rotor.admittance(s)
        z_r = rotor.impedance(s)
        assert y_r == pytest.approx(1.0 / z_r, rel=1e-13, abs=1e-15)
        assert y_r.imag <= 0.0
        if s > 0.0:
            assert y_r.real > 0.0
        else:
            assert y_r.real < 0.0


def test_admittance_derivative_matches_central_difference() -> None:
    rotor = SingleCage(r2_ohm=0.332, x2_ohm=0.464)
    h = 1e-6
    for s in (-0.5, -0.02, 0.0, 0.02, 0.25, 1.0):
        num = (rotor.admittance(s + h) - rotor.admittance(s - h)) / (2.0 * h)
        ana = rotor.admittance_derivative(s)
        assert num == pytest.approx(ana, rel=1e-9, abs=1e-11)


def test_admittance_vectorized_matches_scalar() -> None:
    rotor = SingleCage(r2_ohm=0.332, x2_ohm=0.464)
    slips = np.array([-0.5, -0.0, 0.0, 1e-6, 0.02, 1.0, 2.0])
    y_vec = rotor.admittance(slips)
    assert isinstance(y_vec, np.ndarray)
    assert y_vec.dtype == np.complex128
    for idx, s in enumerate(slips):
        assert y_vec[idx] == pytest.approx(rotor.admittance(float(s)), rel=1e-14, abs=1e-15)
    assert y_vec[1] == 0.0 + 0.0j
    assert y_vec[2] == 0.0 + 0.0j


def test_thevenin_handles_infinite_xm_and_core_loss() -> None:
    th_open = compute_thevenin(r1_ohm=0.5, x1_ohm=1.2, xm_ohm=math.inf, v_phase_v=220.0)
    assert th_open.v_th == pytest.approx(220.0 + 0.0j)
    assert th_open.z_th == pytest.approx(0.5 + 1.2j)

    r1, x1, xm, rc, v_ph = 0.641, 1.106, 26.3, 180.0, 460.0 / math.sqrt(3.0)
    th_rc = compute_thevenin(r1, x1, xm, v_ph, rc_ohm=rc)
    z1 = complex(r1, x1)
    zm = 1.0 / (1.0 / rc + 1.0 / complex(0.0, xm))
    assert th_rc.v_th == pytest.approx(v_ph * zm / (z1 + zm), rel=1e-13)
    assert th_rc.z_th == pytest.approx((z1 * zm) / (z1 + zm), rel=1e-13)


def test_circuit_matches_legacy_v1_impedance_and_power_balance() -> None:
    params = _classic_chapman_motor()
    for s in (-0.3, -0.02, 1e-4, 0.02, 0.15, 1.0, 1.5):
        op = solve_operating_point(params, s)
        i1_ref, pag_ref, tem_ref = _legacy_v1_impedance_solver(params, s)
        assert op.i_1 == pytest.approx(i1_ref, rel=1e-12, abs=1e-12)
        assert op.p_ag == pytest.approx(pag_ref, rel=1e-12, abs=1e-10)
        assert op.torque_em == pytest.approx(tem_ref, rel=1e-12, abs=1e-10)

        res = verify_power_balance(params, op)
        assert res["kcl_abs_error_a"] < 1e-12
        assert res["kvl_abs_error_v"] < 1e-12
        assert abs(res["stator_power_residual_w"]) < 1e-9
        assert abs(res["rotor_power_residual_w"]) < 1e-9
        assert abs(res["shaft_power_residual_w"]) < 1e-9


def test_circuit_synchronous_point_s_zero() -> None:
    params = _classic_chapman_motor()
    op = solve_operating_point(params, 0.0)
    assert op.y_r == 0.0 + 0.0j
    assert op.i_2 == 0.0 + 0.0j
    assert op.p_ag == 0.0
    assert op.p_cu2 == 0.0
    assert op.p_conv == 0.0
    assert op.torque_em == 0.0
    assert op.speed_rpm == pytest.approx(1800.0)
    assert op.efficiency is None
    assert math.isfinite(abs(op.i_1))
    assert op.i_1 == pytest.approx(op.i_m, rel=1e-14, abs=1e-14)


def test_circuit_v1_adapter_backward_compatibility() -> None:
    params = _classic_chapman_motor()
    op_v2 = solve_operating_point(params, 0.02)
    op_v1 = solve_equivalent_circuit_v1(
        v_phase_v=params.v_phase_v,
        freq_hz=params.freq_hz,
        poles=params.poles,
        r1_ohm=params.r1_ohm,
        x1_ohm=params.x1_ohm,
        r2_ohm=0.332,
        x2_ohm=0.464,
        xm_ohm=params.xm_ohm,
        slip=0.02,
        p_rot_w=params.p_rot_w,
    )
    assert op_v1 == op_v2


def test_sweep_matches_scalar_solver() -> None:
    params = _classic_chapman_motor()
    slips = np.array([0.0, 1e-4, 0.02, 0.2, 1.0])
    sweep = solve_sweep(params, slips)
    for idx, s in enumerate(slips):
        op = solve_operating_point(params, float(s))
        assert sweep["i_1"][idx] == pytest.approx(op.i_1, rel=1e-13, abs=1e-13)
        assert sweep["torque_em"][idx] == pytest.approx(op.torque_em, rel=1e-13, abs=1e-12)
        assert sweep["p_ag"][idx] == pytest.approx(op.p_ag, rel=1e-13, abs=1e-10)


def test_hybrid_grid_properties() -> None:
    grid = build_hybrid_slip_grid(s_min=1e-5, s_split=0.1, s_max=2.0, n_log=100, n_lin=200)
    assert len(grid) == 300
    assert grid[0] == pytest.approx(1e-5)
    assert grid[-1] == pytest.approx(2.0)
    assert np.all(np.diff(grid) > 0.0)


@pytest.mark.parametrize("regime", ["motoring", "generating"])
def test_breakdown_torque_matches_analytical_chapman(regime: str) -> None:
    params = _classic_chapman_motor()
    s_ref, t_ref = _analytical_single_cage_breakdown(params, regime=regime)
    ext = breakdown_torque(params, regime=regime)
    assert ext.converged
    assert ext.is_interior
    assert ext.slip == pytest.approx(s_ref, rel=1e-9, abs=1e-10)
    assert ext.torque_em == pytest.approx(t_ref, rel=1e-12, abs=1e-10)


def test_breakdown_torque_low_slip_ie4_and_high_slip_nema_d() -> None:
    # Motor IE4 de baixo escorregamento (pico estreito em baixo s)
    ie4 = InductionCircuitParams(
        v_phase_v=380.0 / math.sqrt(3.0),
        freq_hz=60.0,
        poles=2,
        r1_ohm=0.05,
        x1_ohm=0.45,
        xm_ohm=32.0,
        rotor=SingleCage(r2_ohm=0.025, x2_ohm=0.35),
    )
    s_ie4, t_ie4 = _analytical_single_cage_breakdown(ie4)
    ext_ie4 = breakdown_torque(ie4)
    assert ext_ie4.slip == pytest.approx(s_ie4, rel=1e-8)
    assert ext_ie4.torque_em == pytest.approx(t_ie4, rel=1e-11)

    # Motor NEMA D / rotor bobinado com resistência alta (s_max > 1.0)
    nema_d = InductionCircuitParams(
        v_phase_v=460.0 / math.sqrt(3.0),
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.4,
        x1_ohm=0.8,
        xm_ohm=22.0,
        rotor=SingleCage(r2_ohm=2.4, x2_ohm=0.5),
    )
    s_nd, t_nd = _analytical_single_cage_breakdown(nema_d)
    assert s_nd > 1.0
    ext_nd = breakdown_torque(nema_d)
    assert ext_nd.is_interior
    assert ext_nd.slip == pytest.approx(s_nd, rel=1e-9)
    assert ext_nd.torque_em == pytest.approx(t_nd, rel=1e-12)

    # Restrito a [0, 1], o maior conjugado ocorre na partida (s = 1.0)
    ext_clamped = breakdown_torque(nema_d, restrict_to_unit_slip=True)
    assert not ext_clamped.is_interior
    assert ext_clamped.slip == pytest.approx(1.0)
    assert ext_clamped.torque_em == pytest.approx(starting_torque(nema_d))


def test_custom_parallel_rotor_model_finds_multiple_extrema() -> None:
    """Prova de extensibilidade: dois ramos em paralelo (prévia estrutural de M11).

    Sem alterar torque_speed.py, o solver encontra máximo local, mínimo (sela)
    e máximo global usando grade híbrida + regra do quociente + brentq.
    """

    @dataclass(frozen=True)
    class SyntheticTwoBranchRotor:
        r_inner: float
        x_inner: float
        r_outer: float
        x_outer: float

        def admittance(self, s: float | np.ndarray) -> complex | np.ndarray:
            if np.ndim(s) == 0:
                sv = float(s)
                if sv == 0.0:
                    return 0.0 + 0.0j
                y1 = sv / complex(self.r_inner, sv * self.x_inner)
                y2 = sv / complex(self.r_outer, sv * self.x_outer)
                return y1 + y2
            sa = np.asarray(s, dtype=np.float64)
            y1 = sa / (self.r_inner + 1j * sa * self.x_inner)
            y2 = sa / (self.r_outer + 1j * sa * self.x_outer)
            return np.where(sa == 0.0, 0.0 + 0.0j, y1 + y2)

    params = InductionCircuitParams(
        v_phase_v=220.0,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.25,
        x1_ohm=0.60,
        xm_ohm=30.0,
        rotor=SyntheticTwoBranchRotor(r_inner=0.10, x_inner=3.00, r_outer=2.20, x_outer=0.25),
    )
    assert isinstance(params.rotor, RotorModel)
    extrema = find_stationary_extrema(params, s_max=3.0, n_log=200, n_lin=400)
    kinds = [e.kind for e in extrema]
    assert kinds.count("max") >= 2
    assert "min" in kinds
    for ext in extrema:
        assert ext.converged
        assert abs(quotient_rule_derivative_numerator(params, ext.slip)) < 1e-8


def test_torque_speed_curve_includes_zero_safely() -> None:
    params = _classic_chapman_motor()
    curve = torque_speed_curve(params, s_min=0.0, s_max=1.0)
    assert curve["slip"][0] == 0.0
    assert curve["torque_em"][0] == 0.0
    assert np.all(np.isfinite(curve["torque_em"]))
