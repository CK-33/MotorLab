"""Testes unitários e de round-trip do estimador 7c de dupla gaiola (M13)."""

from __future__ import annotations

import numpy as np
import pytest

from motorlab.machines.induction.estimation.double_cage_7c import (
    DoubleCageFitConfig,
    DoubleCageTrainingTargets,
    _compute_breakdown_torque_fast,
    _eval_nodal,
    estimate_double_cage_7c,
)
from motorlab.machines.induction.rotor import DoubleCage
from motorlab.validation.catalog_curves import (
    FORBIDDEN_TEST_KEYS,
    WEG_11407291_CURVES,
    BlindSplit,
)


def _synthetic_double_cage_targets() -> tuple[DoubleCageTrainingTargets, DoubleCage]:
    """Gera alvos escalares exatos a partir de um motor sintético de dupla gaiola."""
    v_line = 380.0
    freq = 60.0
    poles = 4
    r1, x1, xm = 0.65, 1.35, 36.0
    rotor_true = DoubleCage(r_o_ohm=2.40, x_o_ohm=0.45, r_i_ohm=0.55, x_i_ohm=1.80)
    s_n = 0.028
    p_rot = 120.0

    v_ph = v_line / np.sqrt(3.0)
    n_s = 120.0 * freq / poles
    omega_s = 2.0 * np.pi * n_s / 60.0

    i1_n, pf_n, t_em_n, eta_n = _eval_nodal(r1, x1, xm, rotor_true, v_ph, omega_s, s_n, p_rot)
    i0, _, _, _ = _eval_nodal(r1, x1, xm, rotor_true, v_ph, omega_s, 0.0, 0.0)
    ip, _, tp, _ = _eval_nodal(r1, x1, xm, rotor_true, v_ph, omega_s, 1.0, 0.0)
    t_max = _compute_breakdown_torque_fast(r1, x1, xm, rotor_true, v_ph, omega_s)
    p_out_n = float(t_em_n[0] * omega_s * (1.0 - s_n) - p_rot)
    t_n = p_out_n / (omega_s * (1.0 - s_n))

    targets = DoubleCageTrainingTargets(
        v_line_v=v_line,
        freq_hz=freq,
        poles=poles,
        rated_power_w=p_out_n,
        rated_speed_rpm=n_s * (1.0 - s_n),
        rated_current_a=float(i1_n[0]),
        power_factor_rated=float(pf_n[0]),
        efficiency_rated=float(eta_n[0]),
        i0_a=float(i0[0]),
        ip_in=float(ip[0] / i1_n[0]),
        cp_cn=float(tp[0] / t_n),
        cmax_cn=float(t_max / t_n),
        p_rot_w=p_rot,
    )
    return targets, rotor_true


def test_round_trip_reproduces_training_scalars_and_symmetry() -> None:
    targets, _ = _synthetic_double_cage_targets()
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    cfg = DoubleCageFitConfig(n_starts=6, seed=7, max_nfev=250, run_sensitivity=True)
    res = estimate_double_cage_7c(targets, split, cfg)

    assert res.rotor.r_o_ohm > res.rotor.r_i_ohm > 0.0
    assert res.rotor.x_i_ohm > res.rotor.x_o_ohm >= cfg.x_o_min_ohm
    assert res.n_starts_run == 6
    assert res.n_starts_accepted >= 1
    assert not (res.used_train_keys & FORBIDDEN_TEST_KEYS)

    # Todos os escalares de treino devem convergir com folga dentro das metas da v2.0
    assert abs(res.residuals["rated_current_a"]) < 0.05
    assert abs(res.residuals["power_factor_rated"]) < 0.05
    assert abs(res.residuals["efficiency_rated"]) < 0.05
    assert abs(res.residuals["i0_a"]) < 0.05
    assert abs(res.residuals["ip_in"]) < 0.05
    assert abs(res.residuals["cp_cn"]) < 0.05
    assert abs(res.residuals["cmax_cn"]) < 0.05

    # Envelope deve conter o valor pontual ótimo para todos os 7 parâmetros
    point_map = {
        "r1_ohm": res.r1_ohm,
        "x1_ohm": res.x1_ohm,
        "xm_ohm": res.xm_ohm,
        "r_o_ohm": res.rotor.r_o_ohm,
        "x_o_ohm": res.rotor.x_o_ohm,
        "r_i_ohm": res.rotor.r_i_ohm,
        "x_i_ohm": res.rotor.x_i_ohm,
    }
    for key, val in point_map.items():
        lo, hi = res.param_envelope[key]
        assert lo <= val <= hi


def test_deterministic_seed_reproducibility() -> None:
    targets, _ = _synthetic_double_cage_targets()
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    cfg = DoubleCageFitConfig(n_starts=3, seed=123, max_nfev=120, run_sensitivity=False)
    r1 = estimate_double_cage_7c(targets, split, cfg)
    r2 = estimate_double_cage_7c(targets, split, cfg)
    assert r1.cost == pytest.approx(r2.cost, rel=1e-12, abs=1e-12)
    assert r1.rotor == r2.rotor
    assert r1.r1_ohm == pytest.approx(r2.r1_ohm, rel=1e-12)


def test_fixed_r1_is_kept_exact() -> None:
    base_targets, _ = _synthetic_double_cage_targets()
    targets = DoubleCageTrainingTargets(
        v_line_v=base_targets.v_line_v,
        freq_hz=base_targets.freq_hz,
        poles=base_targets.poles,
        rated_power_w=base_targets.rated_power_w,
        rated_speed_rpm=base_targets.rated_speed_rpm,
        rated_current_a=base_targets.rated_current_a,
        power_factor_rated=base_targets.power_factor_rated,
        efficiency_rated=base_targets.efficiency_rated,
        i0_a=base_targets.i0_a,
        ip_in=base_targets.ip_in,
        cp_cn=base_targets.cp_cn,
        cmax_cn=base_targets.cmax_cn,
        p_rot_w=base_targets.p_rot_w,
        r1_fixed_ohm=0.65,
    )
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    cfg = DoubleCageFitConfig(n_starts=2, seed=11, max_nfev=120, run_sensitivity=False)
    res = estimate_double_cage_7c(targets, split, cfg)
    assert res.r1_ohm == pytest.approx(0.65, rel=1e-15)


def test_prior_residual_toggle() -> None:
    targets, _ = _synthetic_double_cage_targets()
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    cfg_on = DoubleCageFitConfig(
        n_starts=1, seed=1, max_nfev=60, run_sensitivity=False, x_ratio_prior_weight=0.05
    )
    cfg_off = DoubleCageFitConfig(
        n_starts=1, seed=1, max_nfev=60, run_sensitivity=False, x_ratio_prior_weight=0.0
    )
    res_on = estimate_double_cage_7c(targets, split, cfg_on)
    res_off = estimate_double_cage_7c(targets, split, cfg_off)
    assert "prior_x1_xeff0" in res_on.residuals
    assert "prior_x1_xeff0" not in res_off.residuals


def test_validation_rejects_invalid_config_and_targets() -> None:
    with pytest.raises(ValueError):
        DoubleCageFitConfig(loss="invalid")
    with pytest.raises(ValueError):
        DoubleCageFitConfig(x_o_min_ohm=0.0)
    with pytest.raises(ValueError):
        DoubleCageFitConfig(n_starts=0)
    with pytest.raises(ValueError):
        DoubleCageFitConfig(accepted_cost_ratio=0.9)
    with pytest.raises(ValueError):
        DoubleCageFitConfig(x_ratio_prior_weight=-0.1)

    with pytest.raises(ValueError):
        DoubleCageTrainingTargets(
            v_line_v=380.0,
            freq_hz=60.0,
            poles=3,  # ímpar inválido
            rated_power_w=7500.0,
            rated_speed_rpm=1750.0,
            rated_current_a=15.0,
            power_factor_rated=0.85,
            efficiency_rated=0.90,
            i0_a=6.0,
            ip_in=7.0,
            cp_cn=2.5,
            cmax_cn=3.0,
        )
