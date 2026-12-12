"""O modelo tem que reproduzir os números da Apostila para o MD-1."""

import pytest

from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.thevenin import (
    max_torque,
    starting_torque,
    thevenin_equivalent,
)
from motorlab.validation.references import (
    MD1,
    MD1_SUPPLY,
    MD1_TABLE_2_1,
    MD1_THEVENIN,
)

REL = 5e-3  # arredondamento dos números impressos na Apostila


def test_phase_voltage():
    assert MD1_SUPPLY.phase_voltage == pytest.approx(MD1_THEVENIN["v_phase"], rel=REL)


def test_thevenin_equivalent():
    v_th, z_th = thevenin_equivalent(MD1, MD1_SUPPLY)
    assert abs(v_th) == pytest.approx(MD1_THEVENIN["v_th_abs"], rel=REL)
    assert z_th.real == pytest.approx(MD1_THEVENIN["r_th"], rel=REL)
    assert z_th.imag == pytest.approx(MD1_THEVENIN["x_th"], rel=REL)


def test_max_torque_point():
    s_max, t_max = max_torque(MD1, MD1_SUPPLY)
    assert s_max == pytest.approx(MD1_THEVENIN["s_max"], rel=REL)
    assert t_max == pytest.approx(MD1_THEVENIN["t_max"], rel=REL)


def test_starting_point():
    assert starting_torque(MD1, MD1_SUPPLY) == pytest.approx(MD1_THEVENIN["t_start"], rel=REL)
    start = solve_point(MD1, MD1_SUPPLY, 1.0)
    assert start.i1_abs == pytest.approx(MD1_THEVENIN["i_start"], rel=REL)


@pytest.mark.parametrize("row", MD1_TABLE_2_1, ids=lambda r: f"s={r[0]}")
def test_table_2_1(row):
    s, n_rpm, i1, pf, p_in_kw, p_ag_kw, p_conv_kw, torque = row
    pt = solve_point(MD1, MD1_SUPPLY, s)
    assert pt.speed_rpm == pytest.approx(n_rpm, abs=1)
    assert pt.i1_abs == pytest.approx(i1, rel=REL)
    assert pt.power_factor == pytest.approx(pf, rel=REL)
    assert pt.p_in / 1e3 == pytest.approx(p_in_kw, rel=REL)
    assert pt.p_ag / 1e3 == pytest.approx(p_ag_kw, rel=REL)
    assert pt.p_conv / 1e3 == pytest.approx(p_conv_kw, rel=REL)
    assert pt.torque == pytest.approx(torque, rel=REL)
