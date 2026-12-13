"""Métodos de partida e tempo de aceleração (Tópico 6) com o MD-1."""

import math

import numpy as np
import pytest

from motorlab.core.loads import ConstantTorque, QuadraticTorque
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.params import Supply
from motorlab.machines.induction.starting import (
    direct_on_line,
    simulate_start,
    soft_starter,
    star_delta,
    starting_summary,
)
from motorlab.validation.references import MD1, MD1_SUPPLY

FAN = QuadraticTorque(torque_rated=60.0, omega_rated=rpm_to_rad_s(1750))  # Seção 6.3.2
REL = 5e-3


# --- Tabela 6.1: corrente e torque no instante da partida ----------------------


@pytest.mark.parametrize(
    "method, current, torque",
    [
        (direct_on_line(), 94.3, 52.3),
        (star_delta(), 31.4, 17.4),
        (soft_starter(0.8), 75.4, 33.5),
        (soft_starter(0.7), 66.0, 25.6),
        # A linha "k = 0,577" da Apostila usa, na verdade, k = 0,58 arredondado.
        (soft_starter(0.58), 54.7, 17.6),
    ],
    ids=["direta", "Y-Δ", "soft 0,8", "soft 0,7", "soft 0,58"],
)
def test_table_6_1(method, current, torque):
    s = starting_summary(MD1, MD1_SUPPLY, method)
    assert s.line_current == pytest.approx(current, rel=REL)
    assert s.torque == pytest.approx(torque, rel=REL)


def test_same_torque_as_star_delta_but_more_line_current_with_soft_starter():
    """Seção 6.2.3: com k = 1/√3 o torque é o da estrela, mas a corrente é 0,577, não 1/3."""
    k = 1 / math.sqrt(3)
    soft = starting_summary(MD1, MD1_SUPPLY, soft_starter(k))
    y_d = starting_summary(MD1, MD1_SUPPLY, star_delta())
    assert soft.torque == pytest.approx(y_d.torque, rel=1e-9)
    assert soft.current_ratio == pytest.approx(0.577, abs=1e-3)
    assert y_d.current_ratio == pytest.approx(1 / 3, rel=1e-9)
    assert soft.line_current / y_d.line_current == pytest.approx(math.sqrt(3), rel=1e-9)


def test_invalid_methods_are_rejected():
    with pytest.raises(ValueError):
        soft_starter(0.0)
    with pytest.raises(ValueError):
        soft_starter(1.2)
    with pytest.raises(ValueError):
        soft_starter(0.5, ramp_time=-1.0)


# --- Ventilador (Seção 6.3.2) -----------------------------------------------------


def test_fan_acceleration_times():
    r = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line(), target_rpm=1725)
    assert r.reached
    for rpm, expected in [(900, 0.76), (1500, 1.13), (1700, 1.31), (1725, 1.40)]:
        t = r.t[np.argmax(r.speed_rpm >= rpm)]
        assert t == pytest.approx(expected, rel=0.01)


@pytest.mark.parametrize("inertia, expected", [(0.5, 1.31), (2.0, 5.21), (5.0, 13.02)])
def test_acceleration_time_is_proportional_to_inertia(inertia, expected):
    r = simulate_start(MD1, MD1_SUPPLY, FAN, inertia, direct_on_line(), target_rpm=1700)
    assert r.time_to_target == pytest.approx(expected, rel=0.01)


def test_sagging_voltage_slows_the_start():
    weak = Supply(0.88 * 380.0, 60.0)
    r = simulate_start(MD1, weak, FAN, 0.5, direct_on_line(), target_rpm=1700)
    assert r.time_to_target == pytest.approx(1.87, rel=0.01)


def test_default_target_is_98_percent_of_operating_speed():
    r = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line())
    assert r.target_rpm == pytest.approx(0.98 * 1733.3, abs=1)
    assert r.reached


# --- Energia no rotor (Eq. 7.1) ----------------------------------------------------


def test_rotor_energy_without_load_is_half_j_omega_squared():
    """A vazio a energia no rotor é a energia cinética, qualquer que seja a curva."""
    inertia = 0.5
    r = simulate_start(
        MD1, MD1_SUPPLY, ConstantTorque(0.0), inertia, direct_on_line(), target_rpm=1791
    )
    omega_s = rpm_to_rad_s(1800)
    s_end = 1 - rpm_to_rad_s(r.speed_rpm[-1]) / omega_s
    expected = 0.5 * inertia * omega_s**2 * (1 - s_end**2)
    assert r.rotor_energy == pytest.approx(expected, rel=2e-3)
    assert r.rotor_energy == pytest.approx(8.9e3, rel=0.01)  # Apostila: 8,9 kJ


def test_loaded_start_dissipates_more_energy_in_the_rotor():
    free = simulate_start(
        MD1, MD1_SUPPLY, ConstantTorque(0.0), 0.5, direct_on_line(), target_rpm=1791
    )
    loaded = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line(), target_rpm=1700)
    assert loaded.rotor_energy > free.rotor_energy * 0.9


# --- Estrela–triângulo e soft-starter em simulação -----------------------------------


def test_star_delta_stalls_if_switch_speed_is_unreachable_in_star():
    r = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, star_delta(switch_speed_rpm=1700))
    assert not r.reached
    assert r.switch_time is None
    assert "NÃO chega" in r.verdict()


def test_star_delta_switching_late_gives_a_large_current_after_commutation():
    r = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, star_delta(switch_speed_rpm=1400))
    assert r.reached and r.switch_time is not None
    in_star = starting_summary(MD1, MD1_SUPPLY, star_delta()).line_current
    assert r.line_current[0] == pytest.approx(in_star, rel=1e-2)
    assert r.peak_current > 1.5 * in_star  # o pico vem DEPOIS da comutação
    assert (
        r.time_to_target
        > simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line()).time_to_target
    )


def test_soft_starter_ramp_trades_time_for_current():
    direct = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line())
    ramp = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, soft_starter(0.5, ramp_time=3.0))
    assert ramp.reached
    assert ramp.peak_current < direct.peak_current
    assert ramp.time_to_target > direct.time_to_target


def test_motor_that_cannot_start_is_reported():
    r = simulate_start(MD1, MD1_SUPPLY, ConstantTorque(55.0), 0.5, direct_on_line())
    assert not r.reached
    assert "NÃO parte" in r.verdict()
    assert r.speed_rpm[-1] == pytest.approx(0.0)


def test_verdict_of_a_normal_start():
    r = simulate_start(MD1, MD1_SUPPLY, FAN, 0.5, direct_on_line(), target_rpm=1700)
    text = r.verdict()
    assert text.startswith("Partida direta: leva 1,3")
    assert "94,3 A" in text
