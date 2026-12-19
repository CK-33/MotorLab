"""Testes unitários da lógica de avaliação e geração de relatório do M14."""

from __future__ import annotations

import sys
from pathlib import Path

from motorlab.validation.catalog_curves import (
    DEFAULT_ACCEPTANCE_V2,
    WEG_11407291_CURVES,
    WEG_11407736_CURVES,
)
from motorlab.validation.references_weg import WEG_11407291

# Garante import de scripts/validacao.py sem exigir __init__.py em scripts/
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from validacao import (  # noqa: E402
    ModelCurveMetrics,
    evaluate_acceptance,
    render_validation_markdown,
)


def _dummy_metrics(
    label: str, *, curve_err: float, s_max: float, c_min_err: float
) -> ModelCurveMetrics:
    return ModelCurveMetrics(
        label=label,
        ip_in_rel_err=-0.05,
        cp_cn_rel_err=0.02,
        cmax_cn_rel_err=0.03,
        s_max=s_max,
        s_max_err_pp=abs(s_max - 0.25) * 100.0,
        c_min_pu=2.05 + c_min_err,
        c_min_err_pu=c_min_err,
        max_curve_torque_err_pu=curve_err,
        max_curve_current_err_pu=0.30,
        curve_torque_pred_pu=(3.30, 2.85, 2.15, 2.10, 2.60),
        curve_current_pred_pu=(5.95, 8.80, 9.35, 9.40, 9.40),
        nominal_errors_pct={
            "rated_current_a": 0.8,
            "i0_a": 0.9,
            "power_factor_rated": 0.7,
            "efficiency_rated": 0.2,
        },
    )


def test_evaluate_acceptance_marks_all_approved_when_within_thresholds() -> None:
    v1 = _dummy_metrics("v1", curve_err=1.20, s_max=0.095, c_min_err=0.80)
    v2 = _dummy_metrics("v2", curve_err=0.15, s_max=0.23, c_min_err=0.08)
    verdicts = evaluate_acceptance(v1, v2, DEFAULT_ACCEPTANCE_V2)
    assert len(verdicts) == 10
    assert all(v.passed for v in verdicts)
    assert all(v.status == "APROVADO" for v in verdicts)


def test_evaluate_acceptance_marks_insufficient_without_loosening_criteria() -> None:
    v1 = _dummy_metrics("v1", curve_err=1.20, s_max=0.095, c_min_err=0.80)
    v2 = _dummy_metrics("v2", curve_err=1.04, s_max=0.17, c_min_err=0.56)
    verdicts = {v.name: v for v in evaluate_acceptance(v1, v2, DEFAULT_ACCEPTANCE_V2)}
    assert verdicts["Corrente de partida (Ip/In)"].status == "APROVADO"
    assert verdicts["Conjugado de partida (Cp/Cn)"].status == "APROVADO"
    assert verdicts["Posição do pico (s_máx)"].status == "INSUFICIENTE"
    assert verdicts["Pontos de curva (teste cego, torque)"].status == "INSUFICIENTE"
    assert verdicts["Conjugado mínimo (Cmín/Cn, teste cego)"].status == "INSUFICIENTE"


def test_render_validation_markdown_flags_underdetermined_motor() -> None:
    v1 = _dummy_metrics("v1", curve_err=1.20, s_max=0.095, c_min_err=0.80)
    v2 = _dummy_metrics("v2", curve_err=1.04, s_max=0.17, c_min_err=0.56)
    verdicts = evaluate_acceptance(v1, v2, DEFAULT_ACCEPTANCE_V2)
    params = {
        "r1_ohm": 0.85,
        "x1_ohm": 0.75,
        "xm_ohm": 28.0,
        "r_o_ohm": 0.52,
        "x_o_ohm": 0.33,
        "r_i_ohm": 0.38,
        "x_i_ohm": 2.17,
    }
    env = {k: (v * 0.95, v * 1.05) for k, v in params.items()}
    md = render_validation_markdown(
        ref=WEG_11407291,
        curves=WEG_11407291_CURVES,
        v1=v1,
        v2=v2,
        verdicts=verdicts,
        v2_params=params,
        v2_envelope=env,
        secondary_underdetermined=WEG_11407736_CURVES.is_underdetermined_for_double_cage,
    )
    assert "11407291" in md
    assert "subdeterminado" in md
    assert "INSUFICIENTE" in md
    assert "APROVADO" in md
