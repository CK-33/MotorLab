"""Testes unitarios da camada de apresentacao v2.0 (M15)."""

from __future__ import annotations

from motorlab.machines.induction.estimation.double_cage_7c import (
    DoubleCageFitConfig,
    DoubleCageTrainingTargets,
    estimate_double_cage_7c,
)
from motorlab.ui.v2_panel import (
    DEFAULT_M14_SNAPSHOT,
    ROTOR_MODEL_OPTIONS,
    build_blind_split_table,
    build_envelope_rows,
    underdetermination_warning,
    v2_status_css,
)
from motorlab.validation.catalog_curves import (
    WEG_11407291_CURVES,
    WEG_11407736_CURVES,
    BlindSplit,
)


def test_m14_snapshot_reports_honest_5_of_10_verdicts() -> None:
    snap = DEFAULT_M14_SNAPSHOT
    assert snap.motor_id == "WEG_11407291"
    assert snap.commit_ref == "7029729"
    assert snap.n_passed == 5
    assert snap.n_failed == 5
    assert snap.total == 10
    assert snap.score_label == "5/10"
    assert len(ROTOR_MODEL_OPTIONS) == 2


def test_underdetermination_warning_flags_11407736_only() -> None:
    warn_7736 = underdetermination_warning(WEG_11407736_CURVES)
    assert warn_7736 is not None
    assert "subdeterminado" in warn_7736.lower()
    assert "11407736" in warn_7736

    assert underdetermination_warning(WEG_11407291_CURVES) is None

    warn_none = underdetermination_warning(None)
    assert warn_none is not None


def test_blind_split_table_separates_train_and_test() -> None:
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    rows = build_blind_split_table(split)
    train_rows = [r for r in rows if "Treino" in r["Uso"]]
    test_rows = [r for r in rows if "Teste cego" in r["Uso"]]
    assert len(train_rows) >= 8
    assert len(test_rows) == 6
    train_keys = {r["Chave"] for r in train_rows}
    test_keys = {r["Chave"] for r in test_rows}
    assert train_keys.isdisjoint(test_keys)


def test_build_envelope_rows_and_css() -> None:
    targets = DoubleCageTrainingTargets(
        v_line_v=380.0,
        freq_hz=60.0,
        poles=4,
        rated_power_w=7500.0,
        rated_speed_rpm=1775.0,
        rated_current_a=15.2,
        power_factor_rated=0.82,
        efficiency_rated=0.917,
        i0_a=7.53,
        ip_in=9.4,
        cp_cn=2.60,
        cmax_cn=3.50,
    )
    cfg = DoubleCageFitConfig(n_starts=2, max_nfev=80, run_sensitivity=False)
    fit = estimate_double_cage_7c(targets, BlindSplit(test_curves=WEG_11407291_CURVES), cfg)
    rows = build_envelope_rows(fit)
    assert len(rows) == 8
    names = {r["Parametro"] for r in rows}
    assert "Ro (gaiola externa)" in names
    assert "Ri (gaiola interna)" in names
    assert "Razao Ro / Ri" in names

    css = v2_status_css()
    assert ".ml-v2-card" in css
    assert "#0F766E" in css
    assert "#B45309" in css
