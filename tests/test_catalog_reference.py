"""Coerência física dos dados de catálogo antes de usá-los como referência."""

import math

import pytest

from motorlab.validation.references_weg import WEG_11407291 as M75
from motorlab.validation.references_weg import WEG_11407736 as M55
from motorlab.validation.references_weg import Band

MOTORS = [M55, M75]
IDS = ["5,5 kW (11407736)", "7,5 kW (11407291)"]


def kloss(motor):
    """Pico e torque de partida de um modelo de parâmetros constantes (Kloss, Rs ≈ 0)
    ajustado a s_n e Cmáx/Cn."""
    cmax = motor.max_torque_ratio.mid
    s_max = motor.rated_slip * (cmax + math.sqrt(cmax**2 - 1))
    cp = cmax * 2 / (1 / s_max + s_max)
    return s_max, cp


def test_bands_are_well_formed():
    with pytest.raises(ValueError):
        Band(2.0, 1.0)
    assert Band(0.9, 1.1).contains(1.0)
    assert not Band(0.9, 1.1).contains(1.2)
    assert Band(0.9, 1.1).contains(1.15, rel_tol=0.05)


@pytest.mark.parametrize("motor", MOTORS, ids=IDS)
def test_rated_torque_matches_power_over_speed(motor):
    omega = 2 * math.pi * motor.rated_speed_rpm / 60
    assert motor.rated_power_w / omega == pytest.approx(motor.rated_torque_nm, rel=2e-3)


def test_rated_slip_and_sync_speed():
    for motor in MOTORS:
        assert motor.sync_speed_rpm == pytest.approx(1800)
    assert M55.rated_slip == pytest.approx(0.02778, abs=1e-5)
    assert M75.rated_slip == pytest.approx(0.01389, abs=1e-5)  # folha: 1,39 %


@pytest.mark.parametrize(
    "motor, current, pf",
    [(M55, 11.9, 0.77), (M55, 11.8, 0.78), (M75, 15.2, 0.82)],
    ids=["5,5 kW principal", "5,5 kW alternativa", "7,5 kW oficial"],
)
def test_nameplate_power_balance_closes_within_half_percent(motor, current, pf):
    """√3·V·I·cos φ·η reproduz a potência nominal (pares de uma MESMA revisão)."""
    assert motor.rated_current_a.contains(current) and motor.power_factor[100].contains(pf)
    p_out = math.sqrt(3) * motor.voltage_v * current * pf * motor.efficiency[100].mid
    assert p_out == pytest.approx(motor.rated_power_w, rel=0.005)


def test_mixing_revisions_breaks_the_balance_by_about_one_percent():
    mixed = math.sqrt(3) * M55.voltage_v * 11.8 * 0.77 * M55.efficiency[100].mid
    assert abs(mixed / M55.rated_power_w - 1.0) > 0.008


@pytest.mark.parametrize("motor", MOTORS, ids=IDS)
def test_start_current_ratio_is_consistent_with_catalog_currents(motor):
    assert motor.start_current_a / motor.rated_current_a.high == pytest.approx(
        motor.start_current_ratio, rel=0.01
    )


def test_official_sheet_is_consistent_across_the_three_voltages():
    """Folha WEG 11407291: 220/380/440 V. Ip/In ≈ 9,4 em todas; I0·V constante."""
    for ip, i_n in [(246, 26.2), (142, 15.2), (123, 13.1)]:
        assert ip / i_n == pytest.approx(9.4, rel=0.01)
    i0_times_v = [13.0 * 220, 7.53 * 380, 6.50 * 440]
    assert max(i0_times_v) / min(i0_times_v) == pytest.approx(1.0, abs=0.002)


@pytest.mark.parametrize("motor", MOTORS, ids=IDS)
def test_no_load_current_is_a_plausible_fraction_of_rated(motor):
    assert 0.4 < motor.no_load_current_a / motor.rated_current_a.mid < 0.7


@pytest.mark.parametrize("motor", MOTORS, ids=IDS)
def test_constant_parameter_model_cannot_reach_the_catalog_start_torque(motor):
    """Resíduo ESPERADO (efeito pelicular, v2): com s_n e Cmáx/Cn fixos, Kloss prevê um
    Cp/Cn muito abaixo do catálogo."""
    _, cp = kloss(motor)
    assert cp < 0.5 * motor.start_torque_ratio.low


def test_catalog_curve_puts_the_peak_far_from_where_constant_parameters_would():
    """Folha WEG 11407291: pico ≈ 75 % da síncrona (s ≈ 0,25). Parâmetros constantes
    ajustados a s_n e Cmáx/Cn colocariam o pico em s ≈ 0,095."""
    s_max, _ = kloss(M75)
    observed_s = 1.0 - M75.peak_speed_fraction.mid
    assert s_max == pytest.approx(0.095, abs=0.003)
    assert observed_s > 2.0 * s_max


def test_curve_points_agree_with_the_scalar_catalog_data():
    speeds, torques = zip(*M75.torque_curve_points, strict=True)
    assert torques[0] == pytest.approx(M75.start_torque_ratio.mid)  # Cp/Cn em 0 rpm
    assert min(torques) == pytest.approx(M75.min_torque_ratio, abs=0.1)  # Cmín/Cn
    assert max(torques) < M75.max_torque_ratio.mid  # o pico fica entre os pontos
    assert list(speeds) == sorted(speeds)
