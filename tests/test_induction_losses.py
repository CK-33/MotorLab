"""Balanço de potência do MD-1 (Tópico 4) e propriedades de conservação."""

import math

import numpy as np
import pytest

from motorlab.machines.induction.losses import (
    LossAssumptions,
    balance_at_output,
    balance_at_slip,
    balance_at_speed,
    load_curve,
    peak_efficiency,
    slip_for_output_power,
)
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import (
    MD1_FIG_4_1,
    MD1_LOSSES,
    MD1_RATED_OUTPUT_W,
    MD1_TABLE_4_1,
)

REL = 5e-3


def test_figure_4_1_power_flow():
    b = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W)
    ref = MD1_FIG_4_1
    assert b.slip == pytest.approx(ref["slip"], rel=REL)
    assert b.speed_rpm == pytest.approx(ref["speed_rpm"], abs=1)
    assert b.stator_current_abs == pytest.approx(ref["i_stator"], rel=REL)
    assert b.p_in == pytest.approx(ref["p_in"], rel=REL)
    assert b.p_cu1 == pytest.approx(ref["p_cu1"], rel=REL)
    assert b.p_iron == pytest.approx(ref["p_iron"])
    assert b.p_rcl == pytest.approx(ref["p_rcl"], rel=REL)
    assert b.p_fw == pytest.approx(ref["p_fw"])
    assert b.p_stray == pytest.approx(ref["p_stray"], abs=0.5)  # valor impresso é inteiro
    assert b.p_out == pytest.approx(ref["p_out"])
    assert b.efficiency == pytest.approx(ref["efficiency"], abs=1e-3)
    assert b.torque_em == pytest.approx(ref["torque_em"], rel=REL)
    assert b.torque_shaft == pytest.approx(ref["torque_shaft"], rel=REL)


@pytest.mark.parametrize("row", MD1_TABLE_4_1, ids=lambda r: f"{r[0]}%")
def test_table_4_1_partial_load(row):
    pct, s, i1, eta_pct, pf = row
    b = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, pct / 100 * MD1_RATED_OUTPUT_W)
    assert b.slip == pytest.approx(s, rel=REL)
    assert b.stator_current_abs == pytest.approx(i1, rel=REL)
    assert 100 * b.efficiency == pytest.approx(eta_pct, abs=0.1)
    assert b.power_factor == pytest.approx(pf, rel=REL)


def test_power_is_conserved_everywhere():
    """Pent = soma das perdas + Psai, inclusive nas regiões de gerador e frenagem."""
    s = np.linspace(-0.3, 1.5, 181)
    b = balance_at_slip(MD1, MD1_SUPPLY, MD1_LOSSES, s)
    total = b.p_cu1 + b.p_iron + b.p_rcl + b.p_fw + b.p_stray + b.p_out
    np.testing.assert_allclose(b.p_in, total, rtol=1e-12, atol=1e-9)


def test_breakdown_labels_assumed_losses():
    b = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W)
    rows = {name: (watts, pct, origin) for name, watts, pct, origin in b.breakdown()}
    assert rows["Ferro"][2] == "assumida"
    assert rows["Atrito e ventilação"][2] == "assumida"
    assert rows["Suplementares"][2] == "assumida"
    assert rows["Cobre do estator"][2] == "calculada"
    assert rows["Cobre do rotor"][2] == "calculada"
    assert rows["Cobre do estator"][1] == pytest.approx(4.4, abs=0.1)  # % de Pent


def test_efficiency_peaks_at_partial_load():
    """Seção 4.3.1: pico entre carga intermediária e plena; cai muito abaixo de 50 %."""
    fraction, eta = peak_efficiency(MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W)
    assert 0.6 <= fraction <= 0.9
    assert eta == pytest.approx(0.905, abs=0.005)
    low = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.25 * MD1_RATED_OUTPUT_W)
    assert low.efficiency < eta - 0.04


def test_power_factor_rises_with_load():
    curve = load_curve(
        MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W, [0.25, 0.5, 0.75, 1.0, 1.25]
    )
    pf = [b.power_factor for b in curve]
    assert pf == sorted(pf)


def test_no_load_power_factor_is_very_low_and_efficiency_undefined():
    b = balance_at_speed(MD1, MD1_SUPPLY, MD1_LOSSES, 1800)
    assert b.power_factor < 0.1
    assert b.p_out == pytest.approx(-MD1_LOSSES.friction_windage)
    assert math.isnan(b.efficiency)
    # a corrente a vazio é quase toda de magnetização (~7,3 A)
    assert b.line_current_abs == pytest.approx(7.1, abs=0.3)


def test_efficiency_undefined_outside_motor_region_and_standstill_torque():
    assert math.isnan(balance_at_speed(MD1, MD1_SUPPLY, MD1_LOSSES, 1890).efficiency)
    assert math.isnan(balance_at_speed(MD1, MD1_SUPPLY, MD1_LOSSES, -300).efficiency)
    assert math.isnan(balance_at_speed(MD1, MD1_SUPPLY, MD1_LOSSES, 0).torque_shaft)


def test_shaft_torque_is_smaller_than_electromagnetic_torque():
    b = balance_at_speed(MD1, MD1_SUPPLY, MD1_LOSSES, 1746)
    assert b.torque_shaft < b.torque_em


def test_output_power_out_of_reach_is_rejected():
    with pytest.raises(ValueError):
        slip_for_output_power(MD1, MD1_SUPPLY, MD1_LOSSES, 200e3)
    with pytest.raises(ValueError):
        slip_for_output_power(MD1, MD1_SUPPLY, MD1_LOSSES, -5000.0)


def test_loss_assumptions_validation():
    with pytest.raises(ValueError):
        LossAssumptions(iron=-1.0, friction_windage=100.0, stray_fraction=0.005)
    with pytest.raises(ValueError):
        LossAssumptions(iron=150.0, friction_windage=100.0, stray_fraction=1.0)
