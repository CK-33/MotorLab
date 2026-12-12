"""Propriedades físicas que o modelo precisa satisfazer, para qualquer motor."""

import dataclasses

import numpy as np
import pytest

from motorlab.core.units import rad_s_to_rpm, rpm_to_rad_s
from motorlab.machines.induction.circuit import (
    rotor_frequency,
    slip_from_speed,
    solve_point,
    speed_from_slip,
)
from motorlab.machines.induction.params import (
    CircuitParameters,
    InductionMotor,
    Supply,
)
from motorlab.machines.induction.thevenin import max_torque, thevenin_torque
from motorlab.validation.references import MD1, MD1_PARAMS, MD1_SUPPLY

# --- Tópico 1: velocidades e escorregamento -----------------------------------


@pytest.mark.parametrize(
    "poles, f, ns",
    [
        (2, 60, 3600),
        (4, 60, 1800),
        (6, 60, 1200),
        (8, 60, 900),
        (2, 50, 3000),
        (4, 50, 1500),
        (6, 50, 1000),
        (8, 50, 750),
    ],
)
def test_sync_speed_table_1_1(poles, f, ns):
    motor = InductionMotor(MD1_PARAMS, poles)
    assert motor.sync_speed_rpm(Supply(380.0, f)) == pytest.approx(ns)


def test_slip_example_section_1_6():
    # 4 polos, 60 Hz, eixo a 1746 rpm
    s = slip_from_speed(1746, 1800)
    assert s == pytest.approx(0.030)
    assert rotor_frequency(s, 60.0) == pytest.approx(1.8)
    # Na partida
    assert slip_from_speed(0, 1800) == pytest.approx(1.0)
    assert rotor_frequency(1.0, 60.0) == pytest.approx(60.0)


def test_slip_prediction_6_poles_1170_rpm():
    # Previsão da Seção 1.2: 6 polos, 60 Hz, 1170 rpm
    s = slip_from_speed(1170, 1200)
    assert s == pytest.approx(0.025)
    assert rotor_frequency(s, 60.0) == pytest.approx(1.5)


def test_speed_slip_roundtrip_and_negative_speed():
    assert speed_from_slip(slip_from_speed(1500, 1800), 1800) == pytest.approx(1500)
    # Eixo girando contra o campo: s > 1 (frenagem por contracorrente)
    assert slip_from_speed(-300, 1800) > 1.0
    # Eixo acima da síncrona: s < 0 (gerador)
    assert slip_from_speed(1850, 1800) < 0.0


def test_units_roundtrip():
    assert rad_s_to_rpm(rpm_to_rad_s(1746.0)) == pytest.approx(1746.0)
    assert rpm_to_rad_s(1800.0) == pytest.approx(188.50, rel=1e-3)


# --- Tópico 2: circuito e Thévenin ---------------------------------------------

S_GRID = np.linspace(-0.6, 1.6, 221)


def test_circuit_and_thevenin_torque_agree_for_all_slips():
    """Duas rotas independentes para o mesmo torque (inclusive s<0 e s>1)."""
    via_circuit = solve_point(MD1, MD1_SUPPLY, S_GRID).torque
    via_thevenin = thevenin_torque(MD1, MD1_SUPPLY, S_GRID)
    np.testing.assert_allclose(via_circuit, via_thevenin, rtol=1e-9, atol=1e-9)


def test_no_torque_at_synchronous_speed():
    pt = solve_point(MD1, MD1_SUPPLY, 0.0)
    assert pt.torque == pytest.approx(0.0, abs=1e-9)
    assert thevenin_torque(MD1, MD1_SUPPLY, 0.0) == pytest.approx(0.0, abs=1e-9)
    # A vazio ideal só circula corrente de magnetização
    v = MD1_SUPPLY.phase_voltage
    expected = v / abs(MD1_PARAMS.r1 + 1j * (MD1_PARAMS.x1 + MD1_PARAMS.xm))
    assert pt.i1_abs == pytest.approx(expected)


def test_torque_sign_follows_region():
    assert solve_point(MD1, MD1_SUPPLY, -0.05).torque < 0  # gerador
    assert solve_point(MD1, MD1_SUPPLY, 0.05).torque > 0  # motor
    assert solve_point(MD1, MD1_SUPPLY, 1.20).torque > 0  # contracorrente
    assert solve_point(MD1, MD1_SUPPLY, -0.05).p_in < 0  # devolve potência à rede


def test_rotor_loss_is_slip_times_air_gap_power():
    """Eq. 2.2, conferida com a corrente do rotor (rota independente de s·Pag)."""
    s = np.linspace(0.01, 1.0, 50)
    pt = solve_point(MD1, MD1_SUPPLY, s)
    joule_in_rotor = 3.0 * np.abs(pt.i2) ** 2 * MD1_PARAMS.r2
    np.testing.assert_allclose(joule_in_rotor, pt.p_rcl, rtol=1e-9)
    np.testing.assert_allclose(pt.p_conv + pt.p_rcl, pt.p_ag, rtol=1e-12)


def test_max_torque_is_the_true_maximum():
    s_max, t_max = max_torque(MD1, MD1_SUPPLY)
    s = np.linspace(0.001, 1.0, 20001)
    torque = thevenin_torque(MD1, MD1_SUPPLY, s)
    assert t_max >= torque.max() - 1e-9
    assert s[np.argmax(torque)] == pytest.approx(s_max, abs=1e-3)


def test_max_torque_independent_of_rotor_resistance():
    """Eq. 2.9: T_max não depende de R'2; s_max é proporcional a R'2."""
    s1, t1 = max_torque(MD1, MD1_SUPPLY)
    doubled = InductionMotor(dataclasses.replace(MD1_PARAMS, r2=2 * MD1_PARAMS.r2), 4)
    s2, t2 = max_torque(doubled, MD1_SUPPLY)
    assert t2 == pytest.approx(t1, rel=1e-12)
    assert s2 == pytest.approx(2 * s1, rel=1e-12)


def test_max_torque_scales_with_voltage_squared():
    """Eq. 2.9: queda de 10 % na tensão reduz T_max em 19 %."""
    _, t_nominal = max_torque(MD1, MD1_SUPPLY)
    _, t_low = max_torque(MD1, Supply(0.9 * 380.0, 60.0))
    assert t_low / t_nominal == pytest.approx(0.81, rel=1e-12)


def test_starting_torque_peaks_when_r2_equals_source_impedance():
    """Seção 2.5.1: τ_part cresce com R'2 até R'2 = |RTh + j(XTh + X'2)|."""
    from motorlab.machines.induction.thevenin import (
        starting_torque,
        thevenin_equivalent,
    )

    _, z_th = thevenin_equivalent(MD1, MD1_SUPPLY)
    r2_best = abs(complex(z_th.real, z_th.imag + MD1_PARAMS.x2))
    assert r2_best == pytest.approx(2.2, abs=0.05)  # "cerca de 2,2 Ω" na Apostila

    def tau_start(r2):
        m = InductionMotor(dataclasses.replace(MD1_PARAMS, r2=r2), 4)
        return starting_torque(m, MD1_SUPPLY)

    assert tau_start(r2_best) > tau_start(0.8 * r2_best)
    assert tau_start(r2_best) > tau_start(1.2 * r2_best)


# --- Validação de entrada ------------------------------------------------------


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValueError):
        CircuitParameters(r1=0.5, x1=1.0, xm=-30.0, r2=0.4, x2=1.2)
    with pytest.raises(ValueError):
        InductionMotor(MD1_PARAMS, poles=3)
    with pytest.raises(ValueError):
        Supply(v_line=0.0, frequency=60.0)
