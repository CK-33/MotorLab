"""Proveniência e estimação de parâmetros a partir dos ensaios (Tópico 3)."""

import math

import pytest

from motorlab.core.provenance import Origin, ProcedureRecord
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.estimation.from_tests import (
    LockedRotorData,
    NoLoadData,
    estimate_from_tests,
    locked_rotor_impedance,
    no_load_reactance,
    separate_no_load_losses,
    stator_resistance_from_dc,
)
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.machines.induction.thevenin import max_torque, starting_torque
from motorlab.validation.references import MD1, MD1_SUPPLY

REC = ProcedureRecord(
    method="sintético a partir do MD-1",
    standard="didático",
    edition="n/a",
    reference_temperature_c=25.0,
    frequency=60.0,
)


def locked_data(v_line: float = 69.3) -> LockedRotorData:
    pt = solve_point(MD1, Supply(v_line, 60.0), 1.0)
    return LockedRotorData(v_line, float(pt.i1_abs), float(pt.p_in), REC)


def no_load_data(slip: float, v_line: float = 380.0) -> NoLoadData:
    pt = solve_point(MD1, Supply(v_line, 60.0), slip)
    return NoLoadData(v_line, float(pt.i1_abs), float(pt.p_in), REC)


# --- Proveniência --------------------------------------------------------------


def test_procedure_record_requires_explicit_fields():
    with pytest.raises(ValueError):
        ProcedureRecord("", "IEEE Std 112", "2017", 25.0, 60.0)
    with pytest.raises(ValueError):
        ProcedureRecord("método A", "  ", "2017", 25.0, 60.0)
    with pytest.raises(ValueError):
        ProcedureRecord("método A", "IEEE Std 112", "2017", 25.0, 0.0)
    # desconhecido precisa ser dito
    assert ProcedureRecord("método A", "IEEE Std 112", "não informada", 25.0, 60.0)


# --- Resistência CC (Eqs. 3.1 e 3.2) ----------------------------------------------


def test_dc_resistance_star_and_delta():
    star = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    delta = stator_resistance_from_dc(1.0 / 3.0, "D", REC, 25.0)
    assert star.value == pytest.approx(0.5)
    assert delta.value == pytest.approx(0.5)
    assert star.origin is Origin.MEASURED  # sem correção: leitura direta


def test_dc_resistance_temperature_correction_marks_it_as_inferred():
    q = stator_resistance_from_dc(
        1.0,
        "Y",
        ProcedureRecord("m", "n", "e", 75.0, 60.0),
        measured_temperature_c=25.0,
    )
    assert q.value == pytest.approx(0.5 * (234.5 + 75.0) / (234.5 + 25.0))
    assert q.origin is Origin.INFERRED
    assert "k = 234.5" in q.source  # o k usado fica registrado


def test_dc_resistance_rejects_bad_input():
    with pytest.raises(ValueError):
        stator_resistance_from_dc(0.0, "Y", REC, 25.0)
    with pytest.raises(ValueError):
        stator_resistance_from_dc(1.0, "Z", REC, 25.0)


# --- Rotor bloqueado (Seção 3.4) ------------------------------------------------------


def test_locked_rotor_matches_the_apostila_example():
    r_rb, x_rb = locked_rotor_impedance(locked_data(), rated_frequency=60.0)
    assert r_rb.value == pytest.approx(0.870, rel=5e-3)
    assert x_rb.value == pytest.approx(2.159, rel=5e-3)
    assert r_rb.origin is Origin.INFERRED


def test_locked_rotor_reduced_frequency_scales_only_the_reactance():
    r, x_nominal = 0.870, 2.159
    i_line = 17.0
    z_test = math.hypot(r, x_nominal * 15.0 / 60.0)
    data = LockedRotorData(
        v_line=math.sqrt(3.0) * i_line * z_test,
        i_line=i_line,
        p_total=3.0 * i_line**2 * r,
        record=ProcedureRecord("m", "n", "e", 25.0, 15.0),
    )
    r_rb, x_rb = locked_rotor_impedance(data, rated_frequency=60.0)
    assert r_rb.value == pytest.approx(r, rel=1e-9)
    assert x_rb.value == pytest.approx(x_nominal, rel=1e-9)
    assert "razão de frequências" in x_rb.source


# --- A vazio (Seção 3.3) -----------------------------------------------------------------


def test_no_load_reactance_matches_the_apostila_example():
    data = no_load_data(0.002)
    assert data.i_line == pytest.approx(7.14, rel=5e-3)
    assert no_load_reactance(data).value == pytest.approx(30.31, rel=5e-3)


def test_xm_error_grows_with_no_load_slip():
    """Tratar o ramo do rotor como aberto erra mais quanto maior o escorregamento a vazio."""
    r1 = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    errors = {}
    for s0 in (0.002, 0.004):
        est = estimate_from_tests(r1, no_load_data(s0), locked_data(), 60.0, 0.5)
        errors[s0] = est.parameters.xm / 30.0 - 1.0
    assert errors[0.002] == pytest.approx(-0.026, abs=0.003)  # Apostila: Xm ≈ 29,2 Ω
    assert errors[0.004] == pytest.approx(-0.088, abs=0.003)  # Apostila: Xm ≈ 27,4 Ω
    assert abs(errors[0.004]) > 3 * abs(errors[0.002])


def test_loss_separation_recovers_iron_and_friction_windage():
    iron_rated, friction = 150.0, 100.0
    points = []
    for frac in (1.0, 0.9, 0.8, 0.7, 0.6, 0.5):
        v_line = 380.0 * frac
        pt = solve_point(MD1, Supply(v_line, 60.0), 0.0)  # a vazio ideal: só cobre do estator
        p_total = float(pt.p_in) + iron_rated * frac**2 + friction
        points.append(NoLoadData(v_line, float(pt.i1_abs), p_total, REC))
    sep = separate_no_load_losses(points, r1=0.5, rated_v_line=380.0)
    assert sep.iron_at_rated_voltage.value == pytest.approx(iron_rated, rel=1e-6)
    assert sep.friction_windage.value == pytest.approx(friction, rel=1e-6)
    assert sep.max_residual < 1e-6
    assert sep.friction_windage.origin is Origin.INFERRED


def test_loss_separation_needs_several_voltages():
    with pytest.raises(ValueError):
        separate_no_load_losses([no_load_data(0.002)] * 2, r1=0.5, rated_v_line=380.0)


# --- Estimativa completa ---------------------------------------------------------------------


def test_estimate_labels_every_parameter_with_its_origin():
    r1 = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    est = estimate_from_tests(r1, no_load_data(0.002), locked_data(), 60.0, 1.0 / 2.2)
    origins = {name: q.origin for name, q in est.quantities.items()}
    assert origins == {
        "r1": Origin.MEASURED,
        "x1": Origin.ASSUMED,  # a divisão X1/X'2 NÃO é medida
        "x2": Origin.ASSUMED,
        "xm": Origin.INFERRED,
        "r2": Origin.INFERRED,
    }
    rows = est.report_rows()
    assert len(rows) == 5 and all(len(row) == 5 for row in rows)


def test_r2_correction_removes_the_bias_of_ignoring_xm():
    r1 = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    est = estimate_from_tests(r1, no_load_data(0.002), locked_data(), 60.0, 0.5)
    naive = locked_rotor_impedance(locked_data(), 60.0)[0].value - 0.5  # 0,370 Ω (−7,6 %)
    assert naive == pytest.approx(0.370, rel=5e-3)
    assert abs(est.parameters.r2 / 0.4 - 1.0) < 0.01  # corrigido: erro < 1 %


def test_round_trip_reproduces_the_md1_curve_within_method_error():
    r1 = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    est = estimate_from_tests(r1, no_load_data(0.002), locked_data(), 60.0, 1.0 / 2.2)
    motor = InductionMotor(est.parameters, 4)
    s_max, t_max = max_torque(motor, MD1_SUPPLY)
    s_ref, t_ref = max_torque(MD1, MD1_SUPPLY)
    assert t_max == pytest.approx(t_ref, rel=0.03)
    assert s_max == pytest.approx(s_ref, rel=0.03)
    assert starting_torque(motor, MD1_SUPPLY) == pytest.approx(
        starting_torque(MD1, MD1_SUPPLY), rel=0.05
    )


def test_inconsistent_tests_are_rejected():
    r1 = stator_resistance_from_dc(1.0, "Y", REC, 25.0)
    with pytest.raises(ValueError):  # fração fora de (0, 1)
        estimate_from_tests(r1, no_load_data(0.002), locked_data(), 60.0, 1.0)
    big_r1 = stator_resistance_from_dc(10.0, "Y", REC, 25.0)  # R1 = 5 Ω > R_RB
    with pytest.raises(ValueError):
        estimate_from_tests(big_r1, no_load_data(0.002), locked_data(), 60.0, 0.5)
    huge_current = NoLoadData(380.0, 200.0, 1000.0, REC)  # X0 menor que X1
    with pytest.raises(ValueError):
        estimate_from_tests(r1, huge_current, locked_data(), 60.0, 0.6)


def test_physically_impossible_test_data_is_rejected():
    with pytest.raises(ValueError):  # P > S
        NoLoadData(380.0, 1.0, 1e6, REC)
    with pytest.raises(ValueError):
        LockedRotorData(69.3, 17.0, -5.0, REC)
