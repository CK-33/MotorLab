"""Refino 7b: o modelo rápido coincide com a biblioteca; ida e volta; motores reais."""

import dataclasses
import math
import random

import pytest

from motorlab.core.provenance import Origin
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.estimation.assumptions import x1_fraction_for_class
from motorlab.machines.induction.estimation.from_catalog import (
    EstimationOptions,
    estimate_from_catalog,
)
from motorlab.machines.induction.estimation.refine import (
    RefinementOptions,
    fast_max_torque,
    fast_point,
    fast_slip_for_output,
    refine_from_catalog,
    weight_key,
)
from motorlab.machines.induction.losses import (
    LossAssumptions,
    balance_at_slip,
    slip_for_output_power,
)
from motorlab.machines.induction.params import CircuitParameters, InductionMotor, Supply
from motorlab.machines.induction.thevenin import max_torque
from motorlab.validation.catalog_inputs import (
    MD1_TRUE,
    md1_catalog,
    md1_options,
    weg_catalog,
)
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736

FAST = RefinementOptions(n_starts=3, sensitivity_runs=4)  # testes mais rápidos


def row(est, prefix):
    return next(r for r in est.fit if r.name.startswith(prefix))


# --- o modelo rápido é uma cópia fiel da biblioteca --------------------------------------


def test_fast_model_matches_the_library_at_random_points():
    rng = random.Random(1)
    supply = Supply(380.0, 60.0)
    loss = LossAssumptions(iron=120.0, friction_windage=60.0, stray_fraction=0.02)
    for _ in range(40):
        p = (
            rng.uniform(0.2, 1.5),
            rng.uniform(0.4, 2.0),
            rng.uniform(15, 60),
            rng.uniform(0.15, 0.8),
            rng.uniform(0.5, 2.5),
        )
        motor = InductionMotor(CircuitParameters(*p), 4)
        s = rng.uniform(-0.05, 1.0)
        ref = balance_at_slip(motor, supply, loss, s)
        v = supply.phase_voltage
        p_in, p_out, i_line, i_stator, p_ag = fast_point(
            p, v, s, loss.iron, loss.friction_windage, 0.02
        )
        assert p_in == pytest.approx(ref.p_in, rel=1e-9, abs=1e-9)
        assert p_out == pytest.approx(ref.p_out, rel=1e-9, abs=1e-9)
        assert i_line == pytest.approx(ref.line_current_abs, rel=1e-9)
        assert i_stator == pytest.approx(ref.stator_current_abs, rel=1e-9)
        assert p_ag / rpm_to_rad_s(1800) == pytest.approx(ref.torque_em, rel=1e-9, abs=1e-9)
        assert fast_max_torque(p, v, rpm_to_rad_s(1800)) == pytest.approx(
            max_torque(motor, supply)[1], rel=1e-9
        )


def test_fast_slip_solver_matches_the_library_solver():
    p = (0.5, 1.0, 30.0, 0.4, 1.2)
    motor = InductionMotor(CircuitParameters(*p), 4)
    supply = Supply(380.0, 60.0)
    loss = LossAssumptions(150.0, 100.0, 0.005)
    for target in (0.0, 2000.0, 8500.0, 10000.0):
        s_fast = fast_slip_for_output(p, supply.phase_voltage, target, 150.0, 100.0, 0.005)
        assert s_fast == pytest.approx(slip_for_output_power(motor, supply, loss, target), rel=1e-6)
    assert fast_slip_for_output(p, supply.phase_voltage, 1e6, 150.0, 100.0, 0.005) is None


def test_weight_keys_and_defaults():
    assert weight_key("rendimento 75 % (%)") == "rendimento 75"
    assert weight_key("cos φ 100 %") == "cos φ 100"
    assert weight_key("rotação nominal (rpm)") == "rotação nominal"
    assert weight_key("Cmáx/Cn") == "Cmáx"


# --- ida e volta com o MD-1 ----------------------------------------------------------------------


def test_round_trip_keeps_the_md1_parameters_and_tiny_residuals():
    est = refine_from_catalog(md1_catalog(), md1_options(r1=0.5), FAST)
    got = dataclasses.asdict(est.parameters)
    for name, true in MD1_TRUE.items():
        assert got[name] == pytest.approx(true, rel=0.03), name
    assert est.cost_final <= est.cost_initial + 1e-12
    assert all(abs(r.error) < 0.01 for r in est.fit)
    assert est.converged


# --- motor real de 7,5 kW (folha oficial) ---------------------------------------------------------


@pytest.fixture(scope="module")
def real_estimate():
    options = EstimationOptions(
        x1_fraction=x1_fraction_for_class("B"),
        stray_method="iec",
        stator_copper_share=0.35,
    )
    data = weg_catalog(WEG_11407291)
    return data, options, refine_from_catalog(data, options, FAST)


def test_refinement_improves_the_cost_and_keeps_the_nominal_region(real_estimate):
    _, _, est = real_estimate
    assert est.converged
    assert est.cost_final < est.cost_initial
    for prefix in (
        "rotação",
        "corrente nominal",
        "rendimento 100",
        "cos φ 100",
        "corrente a vazio",
    ):
        assert abs(row(est, prefix).error) < 0.005, prefix
    assert abs(row(est, "rendimento 75").error) < 0.02
    assert abs(row(est, "rendimento 50").error) < 0.02
    assert abs(row(est, "Cmáx").error) < 0.03  # melhora em relação ao 7a (~5 %)


def test_start_residual_is_still_large_and_is_flagged(real_estimate):
    _, _, est = real_estimate
    assert row(est, "Cp/Cn").error < -0.5
    assert row(est, "corrente de partida").error < -0.2
    assert any("erro > 20" in n for n in est.notes)


def test_weights_follow_the_agreed_priorities(real_estimate):
    _, _, est = real_estimate
    weights = {r.name.split(" (")[0]: r.weight for r in est.fit}
    assert weights["rotação nominal"] == 15 and weights["corrente a vazio"] == 15
    assert weights["rendimento 75 %"] == 4 and weights["Cmáx/Cn"] == 4
    assert weights["Cp/Cn"] == 1 and weights["corrente de partida"] == 1


def test_origins_after_refinement(real_estimate):
    _, _, est = real_estimate
    q = est.quantities
    assert q["r1"].origin is Origin.INFERRED
    assert q["xm"].origin is Origin.INFERRED and q["r2"].origin is Origin.INFERRED
    assert q["x1"].origin is Origin.ASSUMED and q["x2"].origin is Origin.ASSUMED  # divisão assumida
    assert q["ferro"].origin is Origin.ASSUMED and q["atrito e ventilação"].origin is Origin.ASSUMED
    assert est.loss.iron > 0 and est.loss.friction_windage > 0
    assert est.parameters.x1 / (est.parameters.x1 + est.parameters.x2) == pytest.approx(0.4)


def test_uncertainty_says_r1_is_poorly_determined_and_xm_well_determined(real_estimate):
    _, _, est = real_estimate
    assert set(est.sensitivity) == {"r1", "x1", "xm", "r2", "x2"}
    assert est.sensitivity["r1"] > 3 * est.sensitivity["xm"]
    assert est.sensitivity["xm"] < 0.02  # ±1 % no catálogo mexe pouco em Xm
    assert all(v >= 0 for v in est.spread.values())


def test_measured_r1_is_kept_fixed():
    options = EstimationOptions(
        x1_fraction=0.4, stray_method="iec", r1=0.35, stator_copper_share=None
    )
    est = refine_from_catalog(weg_catalog(WEG_11407291), options, FAST)
    assert est.parameters.r1 == pytest.approx(0.35)
    assert est.quantities["r1"].origin is Origin.MEASURED
    assert est.sensitivity["r1"] == pytest.approx(0.0)


def test_zero_weights_make_the_start_informational_only():
    data = weg_catalog(WEG_11407291)
    options = EstimationOptions(x1_fraction=0.4, stray_method="iec", stator_copper_share=0.35)
    default = refine_from_catalog(data, options, FAST)
    info = refine_from_catalog(
        data,
        options,
        dataclasses.replace(FAST, weights={"Cp/Cn": 0.0, "corrente de partida": 0.0}),
    )
    assert info.parameters.r1 < default.parameters.r1  # a partida puxava R1 para cima
    assert row(info, "Cp/Cn").weight == 0.0
    assert row(info, "Cp/Cn").error < -0.5  # continua mostrado


def test_same_seed_gives_the_same_result():
    data = weg_catalog(WEG_11407291)
    options = EstimationOptions(x1_fraction=0.4, stray_method="iec", stator_copper_share=0.35)
    a = refine_from_catalog(data, options, FAST)
    b = refine_from_catalog(data, options, FAST)
    assert dataclasses.asdict(a.parameters) == dataclasses.asdict(b.parameters)
    assert a.sensitivity == b.sensitivity


def test_real_motor_5_5_kw_also_refines():
    options = EstimationOptions(x1_fraction=0.4, stray_method="iec", stator_copper_share=0.35)
    est = refine_from_catalog(weg_catalog(WEG_11407736), options, FAST)
    assert est.converged and est.cost_final <= est.cost_initial
    assert abs(row(est, "rotação").error) < 0.005
    assert abs(row(est, "corrente a vazio").error) < 0.01
    assert math.isfinite(est.parameters.r2)


def test_initial_estimate_can_be_reused():
    data = md1_catalog()
    options = md1_options(r1=0.5)
    initial = estimate_from_catalog(data, options)
    est = refine_from_catalog(data, options, FAST, initial=initial)
    assert est.cost_initial < 1e-3  # a 7a já cabe quase perfeitamente em dados do MD-1
