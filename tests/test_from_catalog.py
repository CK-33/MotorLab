"""Estimador 7a (placa e catálogo): ida e volta com o MD-1 e resíduos em motores reais."""

import pytest

from motorlab.core.provenance import Origin
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.circuit import solve_point
from motorlab.machines.induction.estimation.assumptions import (
    stray_loss_iec_assigned,
    stray_loss_ieee112_assumed,
    x1_fraction_for_class,
)
from motorlab.machines.induction.estimation.from_catalog import (
    CatalogInput,
    EstimationOptions,
    estimate_from_catalog,
)
from motorlab.machines.induction.losses import balance_at_output
from motorlab.machines.induction.thevenin import max_torque
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736

MD1_TRUE = {"r1": 0.5, "x1": 1.0, "xm": 30.0, "r2": 0.4, "x2": 1.2}
MD1_X1_FRACTION = 1.0 / 2.2


def md1_catalog() -> CatalogInput:
    """Dados de catálogo que o MD-1 produziria (modelo e perdas conhecidos)."""
    p = MD1_RATED_OUTPUT_W
    nom = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, p)
    no_load = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.0)
    start = solve_point(MD1, MD1_SUPPLY, 1.0)
    t_n = p / rpm_to_rad_s(nom.speed_rpm)
    b75 = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.75 * p)
    b50 = balance_at_output(MD1, MD1_SUPPLY, MD1_LOSSES, 0.50 * p)
    return CatalogInput(
        poles=4,
        frequency=60.0,
        v_line=380.0,
        rated_power=p,
        rated_speed_rpm=nom.speed_rpm,
        rated_current=nom.line_current_abs,
        efficiency_100=nom.efficiency,
        no_load_current=no_load.line_current_abs,
        start_current=float(start.i1_abs),
        start_torque_ratio=float(start.torque) / t_n,
        start_power_factor=float(start.power_factor),
        max_torque_ratio=max_torque(MD1, MD1_SUPPLY)[1] / t_n,
        power_factor_100=nom.power_factor,
        efficiency_partial={75: b75.efficiency, 50: b50.efficiency},
        power_factor_partial={75: b75.power_factor, 50: b50.power_factor},
    )


def md1_options(**kw) -> EstimationOptions:
    return EstimationOptions(
        x1_fraction=MD1_X1_FRACTION, stray_method="fracao", stray_fraction=0.005, **kw
    )


def weg_catalog(ref, start_pf=None) -> CatalogInput:
    """Converte um CatalogMotor de validação na entrada do estimador (revisão principal)."""
    return CatalogInput(
        poles=ref.poles,
        frequency=ref.frequency_hz,
        v_line=ref.voltage_v,
        rated_power=ref.rated_power_w,
        rated_speed_rpm=ref.rated_speed_rpm,
        rated_current=ref.rated_current_a.high,
        efficiency_100=ref.efficiency[100].low,
        no_load_current=ref.no_load_current_a,
        start_current=ref.start_current_a,
        start_torque_ratio=ref.start_torque_ratio.high,
        start_power_factor=start_pf,
        max_torque_ratio=ref.max_torque_ratio.high,
        power_factor_100=ref.power_factor[100].low,
        efficiency_partial={75: ref.efficiency[75].low, 50: ref.efficiency[50].low},
        power_factor_partial={
            75: ref.power_factor[75].low,
            50: ref.power_factor[50].low,
        },
    )


def fit(est, name_start):
    return next(r for r in est.fit if r.name.startswith(name_start))


# --- regras empíricas -----------------------------------------------------------------


def test_x1_fraction_by_class():
    assert x1_fraction_for_class("A") == 0.5
    assert x1_fraction_for_class("b") == 0.4
    assert x1_fraction_for_class("C") == 0.3
    assert x1_fraction_for_class("D") == 0.5
    assert x1_fraction_for_class("rotor bobinado") == 0.5
    for bad in ("", "E", "ABC", "N"):
        with pytest.raises(ValueError):
            x1_fraction_for_class(bad)


def test_stray_loss_bands_of_the_two_standards():
    assert stray_loss_ieee112_assumed(7500.0) == pytest.approx(0.018 * 7500.0)
    assert stray_loss_ieee112_assumed(200e3) == pytest.approx(0.015 * 200e3)
    assert stray_loss_ieee112_assumed(1000e3) == pytest.approx(0.012 * 1000e3)
    assert stray_loss_ieee112_assumed(3000e3) == pytest.approx(0.009 * 3000e3)
    # IEC: 0,025 − 0,005·log10(Pn/1 kW), sobre a potência de ENTRADA
    assert stray_loss_iec_assigned(5500.0, 6044.0) == pytest.approx(0.021298 * 6044.0, rel=1e-4)
    assert stray_loss_iec_assigned(7500.0, 8179.0) == pytest.approx(0.020625 * 8179.0, rel=1e-4)
    assert stray_loss_iec_assigned(800.0, 1000.0) == pytest.approx(25.0)
    assert stray_loss_iec_assigned(20e6, 1e6) == pytest.approx(5000.0)


# --- ida e volta com o MD-1 (modelo conhecido) --------------------------------------------


@pytest.mark.parametrize(
    "options, tol",
    [
        (md1_options(r1=0.5), 0.03),  # R1 medida
        (md1_options(stator_copper_share=0.4303), 0.03),  # parcela verdadeira assumida
        (
            md1_options(),
            0.03,
        ),  # R1 pela partida (exata num modelo de parâmetros constantes)
    ],
    ids=["R1 medida", "parcela de cobre", "R1 pela partida"],
)
def test_round_trip_recovers_the_md1_parameters(options, tol):
    est = estimate_from_catalog(md1_catalog(), options)
    got = vars(est.parameters)
    for name, true in MD1_TRUE.items():
        assert got[name] == pytest.approx(true, rel=tol), name
    assert est.loss.iron == pytest.approx(150.0, rel=0.05)
    assert est.loss.friction_windage == pytest.approx(100.0, rel=0.05)
    assert est.loss.stray_fraction == pytest.approx(0.005, rel=0.01)


def test_round_trip_residuals_are_small_for_a_constant_parameter_motor():
    est = estimate_from_catalog(md1_catalog(), md1_options(r1=0.5))
    assert len(est.fit) >= 10
    for row in est.fit:
        assert abs(row.error) < 0.01, row.name


def test_nominal_point_is_reproduced_by_construction():
    for est in (
        estimate_from_catalog(md1_catalog(), md1_options(r1=0.5)),
        estimate_from_catalog(md1_catalog(), md1_options(stator_copper_share=0.35)),
    ):
        assert abs(fit(est, "rotação").error) < 1e-6
        assert abs(fit(est, "corrente nominal").error) < 1e-6
        assert abs(fit(est, "rendimento 100").error) < 1e-6


def test_every_quantity_declares_its_origin():
    q = estimate_from_catalog(md1_catalog(), md1_options(r1=0.5)).quantities
    assert q["r1"].origin is Origin.MEASURED
    assert q["x1"].origin is Origin.ASSUMED  # a divisão X1/X'2 é regra empírica
    assert q["xm"].origin is Origin.INFERRED
    assert q["r2"].origin is Origin.INFERRED and q["x2"].origin is Origin.INFERRED
    for name in ("ferro", "atrito e ventilação", "suplementares"):
        assert q[name].origin is Origin.ASSUMED
    assert (
        estimate_from_catalog(md1_catalog(), md1_options(stator_copper_share=0.4))
        .quantities["r1"]
        .origin
        is Origin.ASSUMED
    )
    start_route = estimate_from_catalog(md1_catalog(), md1_options())
    assert start_route.quantities["r1"].origin is Origin.INFERRED
    assert any("SUPERESTIMAR" in n for n in start_route.notes)


def test_r1_route_priority_and_missing_route():
    data = md1_catalog()
    both = estimate_from_catalog(data, md1_options(r1=0.5, stator_copper_share=0.2))
    assert both.parameters.r1 == pytest.approx(0.5)  # a medida vence a suposição
    no_pf = CatalogInput(**{**vars(data), "start_power_factor": None})
    with pytest.raises(ValueError, match="R1 indeterminada"):
        estimate_from_catalog(no_pf, md1_options())


# --- recusa de dados inconsistentes -------------------------------------------------------------


def test_inconsistent_inputs_are_rejected_with_a_reason():
    data = md1_catalog()
    with pytest.raises(ValueError, match="perdas rotacionais"):
        estimate_from_catalog(data, md1_options(stator_copper_share=0.95))
    with pytest.raises(ValueError):
        CatalogInput(**{**vars(data), "efficiency_100": 1.2})
    with pytest.raises(ValueError):
        CatalogInput(**{**vars(data), "start_current": 10.0})
    with pytest.raises(ValueError):
        EstimationOptions(x1_fraction=1.0, stray_method="iec")
    with pytest.raises(ValueError):
        EstimationOptions(x1_fraction=0.4, stray_method="fracao")  # falta a fração
    with pytest.raises(ValueError):
        EstimationOptions(x1_fraction=0.4, stray_method="outro")


# --- motores reais de catálogo --------------------------------------------------------------------


@pytest.mark.parametrize("stray", ["iec", "ieee112"])
def test_real_motor_7_5_kw_reproduces_nominal_and_no_load_but_not_the_start(stray):
    options = EstimationOptions(
        x1_fraction=x1_fraction_for_class("B"),
        stray_method=stray,
        stator_copper_share=0.35,
    )
    est = estimate_from_catalog(weg_catalog(WEG_11407291), options)
    p = est.parameters
    assert min(p.r1, p.x1, p.xm, p.r2, p.x2) > 0
    # ponto nominal e corrente a vazio: dados usados no ajuste
    assert abs(fit(est, "rotação").error) < 1e-4
    assert abs(fit(est, "corrente nominal").error) < 1e-4
    assert abs(fit(est, "rendimento 100").error) < 1e-6
    assert abs(fit(est, "corrente a vazio").error) < 0.01
    # dados não usados no ajuste: bom acordo na faixa de operação
    assert abs(fit(est, "cos φ 100").error) < 0.01
    assert abs(fit(est, "rendimento 75").error) < 0.015
    assert abs(fit(est, "rendimento 50").error) < 0.015
    # partida: resíduo GRANDE e esperado (efeito pelicular, tema da v2); não é bug
    assert fit(est, "Cp/Cn").error < -0.5
    assert fit(est, "corrente de partida").error < -0.2
    assert abs(fit(est, "Cmáx").error) < 0.12


def test_start_route_overestimates_r1_on_a_deep_bar_motor_and_fits_partial_load_worse():
    ref = WEG_11407291
    base = {"x1_fraction": x1_fraction_for_class("B"), "stray_method": "iec"}
    via_share = estimate_from_catalog(
        weg_catalog(ref, start_pf=0.55),
        EstimationOptions(**base, stator_copper_share=0.35),
    )
    via_start = estimate_from_catalog(weg_catalog(ref, start_pf=0.55), EstimationOptions(**base))
    assert via_start.parameters.r1 > 1.3 * via_share.parameters.r1
    assert via_start.loss.iron + via_start.loss.friction_windage < 0.5 * (
        via_share.loss.iron + via_share.loss.friction_windage
    )
    assert abs(fit(via_start, "rendimento 50").error) > abs(fit(via_share, "rendimento 50").error)


def test_real_motor_5_5_kw_runs_and_keeps_the_nominal_point():
    options = EstimationOptions(
        x1_fraction=x1_fraction_for_class("B"),
        stray_method="iec",
        stator_copper_share=0.35,
    )
    est = estimate_from_catalog(weg_catalog(WEG_11407736), options)
    assert abs(fit(est, "rotação").error) < 1e-4
    assert abs(fit(est, "corrente nominal").error) < 1e-4
    assert abs(fit(est, "corrente a vazio").error) < 0.01
    assert fit(est, "Cp/Cn").error < -0.3  # resíduo de partida menor que no 7,5 kW, mas grande
