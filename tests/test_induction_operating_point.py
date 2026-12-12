"""Ponto de operação por velocidade: região, frequências e potências."""

import numpy as np
import pytest

from motorlab.machines.induction.operating_point import operate_at_speed
from motorlab.machines.induction.params import InductionMotor
from motorlab.machines.induction.regions import Region, classify_slip
from motorlab.validation.references import MD1, MD1_PARAMS, MD1_SUPPLY


def test_motor_region_at_1746_rpm():
    op = operate_at_speed(MD1, MD1_SUPPLY, 1746)
    assert op.region is Region.MOTOR
    assert op.sync_speed_rpm == pytest.approx(1800)
    assert op.pole_pairs == 2
    assert op.slip == pytest.approx(0.030)
    assert op.rotor_frequency == pytest.approx(1.8)
    assert op.omega_sync == pytest.approx(188.50, rel=1e-3)
    assert op.omega_mech == pytest.approx(182.84, rel=1e-3)
    assert op.circuit.torque == pytest.approx(49.0, rel=5e-3)
    assert op.q_var > 0  # absorve reativo


def test_generator_region_above_sync_speed():
    op = operate_at_speed(MD1, MD1_SUPPLY, 1710 + 2 * 90)  # s = -0,05 (1890 rpm)
    assert op.slip == pytest.approx(-0.05)
    assert op.region is Region.GENERATOR
    assert op.circuit.torque < 0
    assert op.circuit.p_in < 0  # devolve potência ativa à rede
    assert op.circuit.p_conv < 0  # recebe potência mecânica
    assert op.q_var > 0  # mas continua absorvendo reativo


def test_braking_region_shaft_against_field():
    op = operate_at_speed(MD1, MD1_SUPPLY, -300)
    assert op.slip > 1.0
    assert op.region is Region.BRAKING
    assert op.circuit.p_in > 0  # absorve elétrica
    assert op.circuit.p_conv < 0  # e mecânica
    assert op.circuit.p_rcl > op.circuit.p_ag  # tudo vira calor no rotor


def test_standstill_and_synchronous_special_cases():
    start = operate_at_speed(MD1, MD1_SUPPLY, 0)
    assert start.region is Region.STANDSTILL
    assert start.rotor_frequency == pytest.approx(60.0)
    assert start.circuit.i1_abs == pytest.approx(94.3, rel=5e-3)
    sync = operate_at_speed(MD1, MD1_SUPPLY, 1800)
    assert sync.region is Region.SYNCHRONOUS
    assert sync.circuit.torque == pytest.approx(0.0, abs=1e-9)


def test_region_sequence_over_a_speed_sweep():
    order = {
        -400: Region.BRAKING,
        0: Region.STANDSTILL,
        900: Region.MOTOR,
        1800: Region.SYNCHRONOUS,
        1900: Region.GENERATOR,
    }
    for rpm, region in order.items():
        assert operate_at_speed(MD1, MD1_SUPPLY, rpm).region is region


def test_reactive_power_matches_apparent_power_relation():
    op = operate_at_speed(MD1, MD1_SUPPLY, 1890)
    s_app = 3 * MD1_SUPPLY.phase_voltage * op.circuit.i1_abs
    assert op.q_var == pytest.approx(np.sqrt(s_app**2 - op.circuit.p_in**2), rel=1e-9)


def test_six_pole_prediction_from_section_1_2():
    motor6 = InductionMotor(MD1_PARAMS, poles=6)
    op = operate_at_speed(motor6, MD1_SUPPLY, 1170)
    assert op.sync_speed_rpm == pytest.approx(1200)
    assert op.slip == pytest.approx(0.025)
    assert op.rotor_frequency == pytest.approx(1.5)


def test_generator_region_has_a_narrow_band_with_net_power_absorbed():
    """Logo abaixo de s = 0 o torque já é negativo, mas p_in ainda é positiva
    (a energia convertida não cobre as perdas no cobre do estator)."""
    op = operate_at_speed(MD1, MD1_SUPPLY, 1800.2)  # s ≈ -0,00011
    assert op.region is Region.GENERATOR
    assert op.circuit.torque < 0
    assert op.circuit.p_in > 0
    assert "GERADOR no limite" in op.verdict()


@pytest.mark.parametrize(
    "rpm, word",
    [
        (1746, "MOTOR"),
        (1890, "GERADOR."),
        (-300, "FRENAGEM"),
        (0, "ROTOR PARADO"),
        (1800, "SÍNCRONA"),
    ],
)
def test_verdict_names_the_region(rpm, word):
    assert word in operate_at_speed(MD1, MD1_SUPPLY, rpm).verdict()


def test_classify_slip_boundaries():
    assert classify_slip(-1e-3) is Region.GENERATOR
    assert classify_slip(0.0) is Region.SYNCHRONOUS
    assert classify_slip(0.5) is Region.MOTOR
    assert classify_slip(1.0) is Region.STANDSTILL
    assert classify_slip(1.0001) is Region.BRAKING
