"""Testes unitarios para o transitorio eletromagnetico dq de 5a ordem (M22)."""

from __future__ import annotations

import math

import numpy as np

from motorlab.dynamics.dq_transient import (
    DQMotorParams,
    simulate_dq_start,
    simulate_star_delta_transient,
)
from motorlab.dynamics.electromechanical import MotorDynamicSpec, constant_load
from motorlab.machines.induction.rotor import SingleCage


def _sample_dq_params() -> DQMotorParams:
    spec = MotorDynamicSpec(
        v_line_source_v=380.0,
        freq_hz=60.0,
        poles=4,
        r1_ohm=0.75,
        x1_ohm=1.20,
        xm_ohm=32.0,
        rotor=SingleCage(r2_ohm=0.55, x2_ohm=1.40),
        j_total_kgm2=0.18,
        p_rot_w=95.0,
    )
    return DQMotorParams.from_dynamic_spec(spec, r2_ohm=0.55, x2_ohm=1.40)


def test_dq_balanced_three_phase_currents_sum_to_zero() -> None:
    params = _sample_dq_params()
    res = simulate_dq_start(params, constant_load(25.0), t_end_s=0.12)

    residual = np.max(np.abs(res.ia_a + res.ib_a + res.ic_a))
    assert residual < 1e-10
    assert res.peak_phase_current_a > 100.0
    assert res.peak_torque_nm > 60.0


def test_dq_matches_phasor_steady_state_no_load_speed() -> None:
    params = _sample_dq_params()
    res = simulate_dq_start(params, constant_load(0.0), t_end_s=0.80)

    # Em vazio apos aceleracao, velocidade tende a proxima de sincronismo.
    assert res.speed_ratio[-1] > 0.96
    assert res.i2t_phase_a_a2s > 0.0
    assert math.isfinite(res.torque_em_nm[-1])


def test_dq_star_delta_dead_time_captures_reclosing_transient() -> None:
    params = _sample_dq_params()
    res = simulate_star_delta_transient(
        params,
        constant_load(15.0),
        switch_time_s=0.20,
        dead_time_s=0.05,
        t_end_s=0.40,
    )

    assert res.reclosing_peak_current_a is not None
    # Durante o tempo morto, corrente cai exatamente a zero.
    mask_dead = (res.time_s > 0.205) & (res.time_s < 0.245)
    assert np.any(mask_dead)
    assert float(np.max(np.abs(res.ia_a[mask_dead]))) == 0.0
    # Pico de religamento supera claramente a corrente inicial reduzida em Y.
    mask_y = res.time_s <= 0.20
    y_peak = float(np.max(np.abs(res.ia_a[mask_y])))
    assert res.reclosing_peak_current_a > y_peak
