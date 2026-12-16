"""Interface: lógica de apoio e verificação do app com o AppTest do Streamlit."""

import math
from pathlib import Path

import pytest

from motorlab.core.loads import (
    ConstantPower,
    ConstantTorque,
    QuadraticTorque,
    StaticHeadPump,
)
from motorlab.core.provenance import Origin
from motorlab.ui.explicacoes import SECTIONS
from motorlab.ui.model import (
    LOAD_KINDS,
    MD1_DEFAULTS,
    START_KINDS,
    build_load,
    build_start_method,
    circuit_parameters,
    comparison_table,
    fmt,
    manual_quantities,
    parameter_table,
    thevenin_summary,
)
from motorlab.validation.references import MD1, MD1_SUPPLY

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"


# --- lógica de apoio ------------------------------------------------------------------


def test_manual_parameters_carry_the_declared_origin():
    origins = {
        "r1": "medida",
        "x1": "assumida",
        "xm": "inferida",
        "r2": "inferida",
        "x2": "assumida",
    }
    q = manual_quantities(MD1_DEFAULTS, origins)
    assert q["r1"].origin is Origin.MEASURED
    assert q["x1"].origin is Origin.ASSUMED
    assert q["xm"].origin is Origin.INFERRED
    assert circuit_parameters(q) == MD1.params
    rows = parameter_table(q)
    assert len(rows) == 5 and {r["Origem"] for r in rows} == {
        "medida",
        "assumida",
        "inferida",
    }


def test_manual_parameters_reject_an_unknown_origin():
    origins = dict.fromkeys(MD1_DEFAULTS, "assumida") | {"xm": "chutada"}
    with pytest.raises(ValueError):
        manual_quantities(MD1_DEFAULTS, origins)


def test_load_and_method_builders():
    assert build_load(LOAD_KINDS[0]) is None
    assert isinstance(build_load(LOAD_KINDS[1], torque=30.0), ConstantTorque)
    assert isinstance(build_load(LOAD_KINDS[2], torque=44.0, speed_rpm=1750.0), QuadraticTorque)
    assert isinstance(
        build_load(LOAD_KINDS[3], torque=60.0, speed_rpm=1750.0, torque_static=10.0),
        StaticHeadPump,
    )
    assert isinstance(build_load(LOAD_KINDS[4], power=5000.0, speed_min_rpm=700.0), ConstantPower)
    with pytest.raises(ValueError):
        build_load("inexistente")
    assert build_start_method(START_KINDS[0]).name == "direta"
    assert build_start_method(START_KINDS[1], switch_rpm=1400.0).switch_speed_rpm == 1400.0
    assert build_start_method(START_KINDS[2], k=0.7, ramp_time=2.0).ramp_time == 2.0
    with pytest.raises(ValueError):
        build_start_method("inexistente")


def test_thevenin_summary_matches_the_apostila():
    s = thevenin_summary(MD1, MD1_SUPPLY)
    assert s["|VTh| (V)"] == pytest.approx(212.29, rel=5e-3)
    assert s["T_max (N·m)"] == pytest.approx(133.2, rel=5e-3)
    assert s["Torque de partida (N·m)"] == pytest.approx(52.3, rel=5e-3)
    assert s["Corrente de partida (A)"] == pytest.approx(94.3, rel=5e-3)


def test_comparison_table_follows_table_6_1():
    rows = {r["Método"]: r for r in comparison_table(MD1, MD1_SUPPLY, 0.7)}
    assert rows["direta"]["Corrente de linha (A)"] == pytest.approx(94.3, abs=0.1)
    assert rows["estrela–triângulo"]["Torque (N·m)"] == pytest.approx(17.4, abs=0.1)
    assert sum("soft-starter (k = 0,70)" in name for name in rows) == 1  # sem linha duplicada


def test_fmt_uses_decimal_comma_and_dash_for_undefined_values():
    assert fmt(3.14159, 2, " A") == "3,14 A"
    assert fmt(math.nan) == "—"


# --- o app inteiro, sem abrir navegador --------------------------------------------------


@pytest.fixture
def app_test():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    return AppTest.from_file(str(APP), default_timeout=120)


def test_app_runs_with_defaults_and_shows_a_motor_verdict(app_test):
    at = app_test.run()
    assert not at.exception
    assert len(at.tabs) == 5
    assert any("MOTOR" in s.value for s in at.success)


def test_app_reports_generator_region_when_speed_is_above_synchronous(app_test):
    at = app_test.run()
    speed = next(s for s in at.slider if s.label.startswith("Velocidade do eixo"))
    speed.set_value(1890).run()
    assert not at.exception
    assert any("GERADOR" in i.value for i in at.info)
    speed.set_value(-300).run()
    assert not at.exception
    assert any("FRENAGEM" in w.value for w in at.warning)


def test_app_explains_why_the_motor_does_not_start_with_a_heavy_constant_load(app_test):
    at = app_test.run()
    next(w for w in at.selectbox if w.label == "Carga").select("Torque constante").run()
    next(w for w in at.number_input if w.label.startswith("Torque nominal da carga")).set_value(
        55.0
    ).run()
    assert not at.exception
    assert any("NÃO parte" in e.value for e in at.error)


def test_app_estimates_parameters_from_tests_and_still_runs(app_test):
    at = app_test.run()
    next(r for r in at.radio if r.label.startswith("Como obter")).set_value(
        "Calcular a partir de ensaios"
    ).run()
    assert not at.exception
    assert any("MOTOR" in s.value for s in at.success)


def test_app_exposes_como_funcionamos_link_on_main_page(app_test):
    at = app_test.run()
    assert not at.exception
    assert any(
        lb.value == "Como funcionamos?" and lb.url == "?view=como_funcionamos"
        for lb in at.link_button
    )


def test_como_funcionamos_page_renders_all_sections_and_equations(app_test):
    at = app_test.run()
    at.switch_page("app_pages/como_funcionamos.py").run()
    assert not at.exception
    assert any("Como funcionamos?" in t.value for t in at.title)

    rendered_headers = [h.value for h in at.header]
    for section in SECTIONS:
        assert section.title in rendered_headers

    total_equations = sum(len(section.equations) for section in SECTIONS)
    assert len(at.get("latex")) == total_equations

    all_markdown = "\n".join(m.value for m in at.markdown)
    for section in SECTIONS:
        for ref in section.code:
            assert ref in all_markdown
        for ref in section.tests:
            assert ref in all_markdown


def test_como_funcionamos_route_via_query_param(app_test):
    app_test.query_params["view"] = "como_funcionamos"
    at = app_test.run()
    assert not at.exception
    rendered_headers = [h.value for h in at.header]
    for section in SECTIONS:
        assert section.title in rendered_headers
