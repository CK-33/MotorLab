"""Testes unitarios para acionamento escalar V/f (M24)."""

from __future__ import annotations

import math

from motorlab.machines.induction.vf_drive import (
    VFDriveConfig,
    VFMotorParams,
    evaluate_vf_point,
    find_breakdown_torque,
    sweep_vf_envelope,
)


def _sample_motor() -> VFMotorParams:
    return VFMotorParams(
        poles=4,
        f_rated_hz=60.0,
        r1_ohm=0.75,
        x1_rated_ohm=1.20,
        xm_rated_ohm=32.0,
        r2_ohm=0.55,
        x2_rated_ohm=1.40,
    )


def test_vf_law_constant_torque_and_field_weakening() -> None:
    drive = VFDriveConfig(v_rated_line_v=380.0, f_rated_hz=60.0, v_boost_pct=5.0)
    assert math.isclose(drive.line_voltage_v(60.0), 380.0)
    assert math.isclose(drive.line_voltage_v(120.0), 380.0)
    assert drive.line_voltage_v(10.0) > 380.0 * (10.0 / 60.0)
    assert drive.region(30.0) == "torque_constante"
    assert drive.region(90.0) == "enfraquecimento_campo"
    assert math.isclose(drive.flux_pu(120.0), 0.5, rel_tol=1e-6)


def test_low_freq_boost_recovers_breakdown_torque() -> None:
    motor = _sample_motor()
    d_no_boost = VFDriveConfig(v_rated_line_v=380.0, f_rated_hz=60.0, v_boost_pct=0.0)
    d_boost = VFDriveConfig(v_rated_line_v=380.0, f_rated_hz=60.0, v_boost_pct=6.0)
    bd_no = find_breakdown_torque(d_no_boost, motor, 10.0)
    bd_yes = find_breakdown_torque(d_boost, motor, 10.0)
    assert bd_yes.torque_nm > bd_no.torque_nm


def test_field_weakening_reduces_breakdown_torque_above_base_freq() -> None:
    motor = _sample_motor()
    drive = VFDriveConfig(v_rated_line_v=380.0, f_rated_hz=60.0, v_boost_pct=4.0)
    env = sweep_vf_envelope(drive, motor, [30.0, 60.0, 90.0, 120.0])
    assert len(env) == 4
    # Acima de 60 Hz, conjugado maximo cai fortemente (~1/f^2).
    assert env[2].t_max_nm < env[1].t_max_nm
    assert env[3].t_max_nm < 0.35 * env[1].t_max_nm
    # Ponto nominal em 60 Hz produz conjugado e potencia positivos.
    pt60 = evaluate_vf_point(drive, motor, 60.0, 0.03)
    assert pt60.torque_nm > 0.0
    assert pt60.power_mech_w > 0.0
