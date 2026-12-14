"""Testes de integração da camada de interface para estimação por placa/catálogo (7a e 7b)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from motorlab.ui.model import (
    CIRCUIT_KEYS,
    LOSS_KEYS,
    circuit_parameters,
    estimate_catalog_for_ui,
)
from motorlab.validation.catalog_inputs import weg_catalog
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736, CatalogMotor

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "app") not in sys.path:
    sys.path.insert(0, str(_ROOT / "app"))


@pytest.mark.parametrize("ref", [WEG_11407736, WEG_11407291], ids=["WEG_11407736", "WEG_11407291"])
@pytest.mark.parametrize("use_refine", [False, True], ids=["7a", "7b"])
def test_estimate_catalog_for_ui_weg(ref: CatalogMotor, use_refine: bool) -> None:
    cat = weg_catalog(ref)
    res = estimate_catalog_for_ui(
        poles=cat.poles,
        frequency=cat.frequency,
        v_line=cat.v_line,
        rated_kw=cat.rated_power / 1e3,
        rated_rpm=cat.rated_speed_rpm,
        rated_current=cat.rated_current,
        no_load_current=cat.no_load_current,
        ip_in=cat.start_current / cat.rated_current,
        cp_cn=cat.start_torque_ratio,
        eff_100_pct=cat.efficiency_100 * 100.0,
        pf_100=cat.power_factor_100,
        cmax_cn=cat.max_torque_ratio,
        eff_75_pct=cat.efficiency_partial.get(75, 0.0) * 100.0,
        eff_50_pct=cat.efficiency_partial.get(50, 0.0) * 100.0,
        pf_75=cat.power_factor_partial.get(75),
        pf_50=cat.power_factor_partial.get(50),
        design_class="B",
        stray_method="iec",
        iron_share=0.60,
        r1_measured=0.0,
        use_refine=use_refine,
    )

    assert tuple(res.circuit_quantities.keys()) == CIRCUIT_KEYS
    assert tuple(res.loss_quantities.keys()) == LOSS_KEYS
    assert circuit_parameters(res.circuit_quantities) == res.parameters
    assert len(res.fit_rows) >= 5
    assert res.refined is use_refine
    if use_refine:
        assert res.converged is True
        assert res.cost_initial is not None and res.cost_final is not None
        assert res.cost_final <= res.cost_initial + 1e-9
        assert all("weight" in row for row in res.fit_rows)
    else:
        assert res.converged is None
        assert all("weight" not in row for row in res.fit_rows)


def test_all_app_presets_are_valid() -> None:
    from presets import PRESET_NAMES, PRESETS  # type: ignore[import-not-found]

    assert "WEG W22 5.5 kW — Cód. 11407736 (Catálogo)" in PRESET_NAMES
    assert "WEG W22 7.5 kW — Cód. 11407291 (Catálogo)" in PRESET_NAMES

    for name in PRESET_NAMES:
        p = PRESETS[name]
        assert p["poles"] in (2, 4, 6, 8)
        assert p["v_line"] > 0
        if p["param_source"] == "Estimar a partir de placa / catálogo":
            res = estimate_catalog_for_ui(
                poles=p["poles"],
                frequency=p["frequency"],
                v_line=p["v_line"],
                rated_kw=p["cat_rated_kw"],
                rated_rpm=p["cat_rated_rpm"],
                rated_current=p["cat_in"],
                no_load_current=p["cat_i0"],
                ip_in=p["cat_ip_in"],
                cp_cn=p["cat_cp_cn"],
                eff_100_pct=p["cat_eff_100"],
                pf_100=p["cat_pf_100"],
                cmax_cn=p["cat_cmax_cn"],
                eff_75_pct=p["cat_eff_75"],
                eff_50_pct=p["cat_eff_50"],
                pf_75=p["cat_pf_75"],
                pf_50=p["cat_pf_50"],
                design_class=p["cat_design_class"],
                stray_method=p["cat_stray_method"],
                stray_fraction_pct=p["cat_stray_fraction"],
                iron_share=p["cat_iron_share"],
                r1_measured=p["cat_r1_measured"],
                use_refine=p["cat_use_refine"],
            )
            assert tuple(res.circuit_quantities.keys()) == CIRCUIT_KEYS
            assert tuple(res.loss_quantities.keys()) == LOSS_KEYS


def test_catalog_preset_renders_in_streamlit_app() -> None:
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(_ROOT / "app" / "streamlit_app.py"), default_timeout=30)
    app.run()
    app.selectbox(key="preset_name").set_value("WEG W22 5.5 kW — Cód. 11407736 (Catálogo)").run()

    assert not app.exception
    assert any("Circuito equivalente por fase" in item.value for item in app.subheader)
    assert any("Perdas estimadas / assumidas" in item.value for item in app.subheader)
    assert any("Comparação Catálogo × Modelo (Resíduos)" in item.value for item in app.subheader)
