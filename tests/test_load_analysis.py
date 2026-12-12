"""Carga, ponto de operação, estabilidade e alcançabilidade (Tópico 6)."""

import numpy as np
import pytest

from motorlab.core.loads import (
    ConstantPower,
    ConstantTorque,
    QuadraticTorque,
    StaticHeadPump,
)
from motorlab.core.operating import analyze_load, min_net_torque
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.params import Supply
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed
from motorlab.validation.references import MD1, MD1_SUPPLY

W_SYNC = sync_omega(MD1, MD1_SUPPLY)
MOTOR = torque_of_speed(MD1, MD1_SUPPLY)
FAN = QuadraticTorque(torque_rated=60.0, omega_rated=rpm_to_rad_s(1750))  # Seção 6.3.2


# --- Perfis de carga ------------------------------------------------------------


def test_load_profiles_shapes():
    w = np.array([0.0, 50.0, 100.0])
    np.testing.assert_allclose(ConstantTorque(55.0)(w), [55, 55, 55])
    np.testing.assert_allclose(QuadraticTorque(60.0, 100.0)(w), [0, 15, 60])
    np.testing.assert_allclose(StaticHeadPump(10.0, 60.0, 100.0)(w), [10, 22.5, 60])
    p = ConstantPower(power=1000.0, omega_min=10.0)
    np.testing.assert_allclose(p(np.array([1.0, 10.0, 20.0, 100.0])), [100, 100, 50, 10])


def test_load_validation():
    with pytest.raises(ValueError):
        ConstantTorque(-1.0)
    with pytest.raises(ValueError):
        QuadraticTorque(60.0, 0.0)
    with pytest.raises(ValueError):
        StaticHeadPump(torque_static=50.0, torque_rated=40.0, omega_rated=100.0)
    with pytest.raises(ValueError):
        ConstantPower(power=0.0, omega_min=1.0)


# --- Figura 6.4: carga constante de 55 N·m --------------------------------------


def test_constant_load_above_starting_torque_does_not_start():
    a = analyze_load(MOTOR, ConstantTorque(55.0), W_SYNC)
    assert not a.starts
    assert a.starting_motor_torque == pytest.approx(52.3, rel=5e-3)
    assert a.starting_margin < 0
    assert a.operating is None
    low, high = a.crossings
    assert low.speed_rpm == pytest.approx(101, abs=1)
    assert high.speed_rpm == pytest.approx(1738, abs=1)
    assert not low.stable and high.stable
    # estável (1738 rpm) mas inalcançável: estabilidade local não basta
    assert not high.reachable and not low.reachable
    assert "NÃO parte" in a.verdict()


# --- Exemplo do ventilador (Seção 6.3.2) ----------------------------------------


def test_fan_starts_and_settles_where_the_apostila_says():
    a = analyze_load(MOTOR, FAN, W_SYNC)
    assert a.starts
    op = a.operating
    assert op.reachable and op.stable
    assert op.speed_rpm == pytest.approx(1733, abs=1)
    assert op.torque == pytest.approx(58.9, rel=5e-3)
    assert a.starting_margin == pytest.approx(52.3, rel=5e-3)
    assert len(a.crossings) == 1
    assert "estabiliza em 1733 rpm" in a.verdict()


def test_fan_with_sagging_voltage_settles_slower():
    weak = Supply(0.88 * 380.0, 60.0)
    a = analyze_load(torque_of_speed(MD1, weak), FAN, W_SYNC)
    assert a.operating.speed_rpm == pytest.approx(1711, abs=1)  # Seção 6.3.2


def test_minimum_margin_quoted_in_the_apostila_is_just_the_margin_at_1700_rpm():
    """A margem só diminui até zero no ponto de operação; o 24,7 N·m da Apostila é
    o valor em 1700 rpm, não um mínimo intermediário."""
    w, margin = min_net_torque(MOTOR, FAN, 0.0, rpm_to_rad_s(1700))
    assert margin == pytest.approx(24.7, abs=0.3)
    assert w == pytest.approx(rpm_to_rad_s(1700), rel=1e-6)


# --- Estabilidade: a regra "esquerda do pico é sempre instável" é falsa ----------


def test_stable_crossing_on_the_rising_branch_of_the_motor_curve():
    """Carga quadrática cruzando a curva à esquerda do pico (1476 rpm): estável."""
    rpm = 1000.0
    w0 = rpm_to_rad_s(rpm)
    load = QuadraticTorque(torque_rated=float(MOTOR(w0)), omega_rated=w0)
    a = analyze_load(MOTOR, load, W_SYNC)
    op = a.operating
    assert op.speed_rpm == pytest.approx(rpm, abs=1)
    assert op.speed_rpm < 1476  # à esquerda do pico
    assert op.motor_slope > 0  # motor ainda com inclinação positiva
    assert op.stable  # mesmo assim: dτm/dω < dτL/dω
    assert op.load_slope > op.motor_slope


def test_operating_point_satisfies_torque_balance():
    for load in (FAN, ConstantTorque(30.0), StaticHeadPump(15.0, 55.0, rpm_to_rad_s(1750))):
        op = analyze_load(MOTOR, load, W_SYNC).operating
        assert op is not None
        assert float(MOTOR(op.omega)) == pytest.approx(float(load(op.omega)), abs=1e-6)


def test_no_load_settles_at_synchronous_speed():
    op = analyze_load(MOTOR, ConstantTorque(0.0), W_SYNC).operating
    assert op.speed_rpm == pytest.approx(1800, abs=0.1)
    assert op.stable


def test_only_the_first_crossing_is_reachable():
    a = analyze_load(MOTOR, ConstantTorque(30.0), W_SYNC)
    assert [c.reachable for c in a.crossings] == [True] + [False] * (len(a.crossings) - 1)
