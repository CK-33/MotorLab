"""Gráficos e relatório (requisitos A4, A6, A7, B6 e o veredito de aplicação)."""

import io

import numpy as np
import pytest

from motorlab.core.loads import ConstantTorque, QuadraticTorque
from motorlab.core.units import rpm_to_rad_s
from motorlab.machines.induction.starting import (
    direct_on_line,
    simulate_start,
    star_delta,
)
from motorlab.machines.induction.thevenin import max_torque
from motorlab.report.plots import (
    plot_efficiency_power_factor,
    plot_start,
    plot_torque_speed,
)
from motorlab.report.report import Limits, build_report
from motorlab.validation.references import MD1, MD1_SUPPLY
from motorlab.validation.references_md1_losses import MD1_LOSSES, MD1_RATED_OUTPUT_W

FAN_APOSTILA = QuadraticTorque(60.0, rpm_to_rad_s(1750))  # Seção 6.3.2
FAN_SMALL = QuadraticTorque(44.0, rpm_to_rad_s(1750))
LIMITS = Limits(rated_output=MD1_RATED_OUTPUT_W, max_start_time=3.0, max_start_current=100.0)


def _png_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=60)
    return buf.getvalue()


# --- Gráficos -------------------------------------------------------------------------


def test_torque_speed_plot_marks_regions_tmax_and_operating_point():
    fig = plot_torque_speed(MD1, MD1_SUPPLY, speed_rpm=1733.0, load=FAN_APOSTILA)
    ax = fig.axes[0]
    labels = {t.get_text() for t in ax.texts}
    assert {"frenagem", "motor", "gerador"} <= labels
    markers = {line.get_label(): line for line in ax.lines}
    s_max, t_max = max_torque(MD1, MD1_SUPPLY)
    tmax_line = markers["T_max"]
    assert tmax_line.get_xdata()[0] == pytest.approx((1 - s_max) * 1800)
    assert tmax_line.get_ydata()[0] == pytest.approx(t_max)
    op = markers["ponto de operação"]
    assert op.get_xdata()[0] == pytest.approx(1733.0)
    assert op.get_ydata()[0] == pytest.approx(58.9, rel=5e-3)
    assert "carga" in markers
    assert _png_bytes(fig).startswith(b"\x89PNG")


def test_torque_speed_plot_without_optional_elements():
    fig = plot_torque_speed(MD1, MD1_SUPPLY)
    names = {line.get_label() for line in fig.axes[0].lines}
    assert "ponto de operação" not in names and "carga" not in names
    curve = next(line for line in fig.axes[0].lines if line.get_label() == "torque do motor")
    xs = curve.get_xdata()
    assert xs.min() < 0  # região de frenagem
    assert xs.max() > 1800  # região de gerador


def test_efficiency_plot_peak_matches_the_losses_module():
    fig = plot_efficiency_power_factor(MD1, MD1_SUPPLY, MD1_LOSSES, MD1_RATED_OUTPUT_W)
    assert len(fig.axes) == 2
    peak = next(line for line in fig.axes[0].lines if line.get_label().startswith("máximo"))
    assert peak.get_xdata()[0] == pytest.approx(72.0, abs=2.0)
    assert peak.get_ydata()[0] == pytest.approx(90.4, abs=0.3)
    pf = fig.axes[1].lines[0].get_ydata()
    assert np.all(np.diff(pf) > 0)  # o fator de potência só sobe com a carga
    assert _png_bytes(fig).startswith(b"\x89PNG")


def test_start_plot_shows_commutation_for_star_delta():
    plain = simulate_start(MD1, MD1_SUPPLY, FAN_APOSTILA, 0.5, direct_on_line())
    y_d = simulate_start(MD1, MD1_SUPPLY, FAN_APOSTILA, 0.5, star_delta(switch_speed_rpm=1400))
    assert len(plot_start(plain).axes) == 3  # torque, velocidade e eixo gêmeo da corrente
    texts = [t.get_text() for ax in plot_start(y_d).axes for t in ax.texts]
    assert any("comutação" in t for t in texts)


# --- Relatório ---------------------------------------------------------------------------


def test_report_fits_a_load_within_rated_power():
    r = build_report(MD1, MD1_SUPPLY, MD1_LOSSES, FAN_SMALL, 0.5, direct_on_line(), LIMITS)
    assert r.overall == "ATENDE"
    assert [c.status for c in r.checks] == ["atende"] * 5
    assert r.balance.p_out < MD1_RATED_OUTPUT_W


def test_report_flags_overload_for_the_apostila_fan():
    """O ventilador da Seção 6.3.2 pede ~10,5 kW: parte e estabiliza, mas sobrecarrega o MD-1."""
    r = build_report(MD1, MD1_SUPPLY, MD1_LOSSES, FAN_APOSTILA, 0.5, direct_on_line(), LIMITS)
    assert r.overall == "NÃO ATENDE"
    by_name = {c.name: c for c in r.checks}
    assert by_name["Parte com a carga"].status == "atende"
    assert by_name["Potência no eixo dentro da nominal"].status == "não atende"
    assert "acima da nominal" in by_name["Potência no eixo dentro da nominal"].reason


def test_report_when_the_motor_cannot_start():
    r = build_report(
        MD1, MD1_SUPPLY, MD1_LOSSES, ConstantTorque(55.0), 0.5, direct_on_line(), LIMITS
    )
    assert r.overall == "NÃO ATENDE"
    assert r.operating is None and r.balance is None
    by_name = {c.name: c for c in r.checks}
    assert by_name["Parte com a carga"].status == "não atende"
    assert "não parte" in by_name["Ponto de operação estável e alcançável"].reason
    assert "não se instala" in r.to_markdown()


def test_report_does_not_invent_criteria():
    r = build_report(MD1, MD1_SUPPLY, MD1_LOSSES, FAN_SMALL, 0.5, direct_on_line())
    by_name = {c.name: c.status for c in r.checks}
    assert by_name["Potência no eixo dentro da nominal"] == "não verificado"
    assert by_name["Tempo de partida"] == "não verificado"
    assert by_name["Corrente de partida"] == "não verificado"
    assert r.overall == "ATENDE"  # os itens essenciais passam, o resto fica declarado
    assert "não verificados" in r.to_markdown()


def test_report_start_current_limit_uses_the_peak_of_the_whole_start():
    tight = Limits(rated_output=MD1_RATED_OUTPUT_W, max_start_current=80.0)
    r = build_report(MD1, MD1_SUPPLY, MD1_LOSSES, FAN_SMALL, 0.5, direct_on_line(), tight)
    check = {c.name: c for c in r.checks}["Corrente de partida"]
    assert check.status == "não atende"
    assert "94,3" in check.reason
    # Em Y-Δ o pico vem DEPOIS da comutação. Comutar cedo (1000 rpm) dá ~86 A e ainda
    # reprova; comutar tarde (1400 rpm) dá ~70 A e passa, porque a corrente cai com a velocidade.
    early = build_report(
        MD1,
        MD1_SUPPLY,
        MD1_LOSSES,
        FAN_SMALL,
        0.5,
        star_delta(switch_speed_rpm=1000),
        tight,
    )
    late = build_report(
        MD1,
        MD1_SUPPLY,
        MD1_LOSSES,
        FAN_SMALL,
        0.5,
        star_delta(switch_speed_rpm=1400),
        tight,
    )
    assert {c.name: c for c in early.checks}["Corrente de partida"].status == "não atende"
    assert {c.name: c for c in late.checks}["Corrente de partida"].status == "atende"


def test_markdown_has_the_expected_sections_and_origins():
    md = build_report(
        MD1,
        MD1_SUPPLY,
        MD1_LOSSES,
        FAN_SMALL,
        0.5,
        direct_on_line(),
        LIMITS,
        title="MD-1 com ventilador",
    ).to_markdown()
    for heading in (
        "# MD-1 com ventilador",
        "## Verificações",
        "## Ponto de operação",
        "### Perdas",
        "## Carga",
        "## Partida",
        "## Limitações deste relatório",
    ):
        assert heading in md
    iron_row = next(line for line in md.splitlines() if line.startswith("| Ferro |"))
    assert "| 150 |" in iron_row and iron_row.endswith("| assumida |")
    stator_row = next(line for line in md.splitlines() if line.startswith("| Cobre do estator |"))
    assert stator_row.endswith("| calculada |")
    assert "Veredito: ATENDE." in md
