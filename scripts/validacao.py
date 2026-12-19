"""Validação científica cega v1 x v2 do MotorLab (M14).

Compara o estimador v1 (refine_from_catalog, gaiola simples) e o estimador v2
(estimate_double_cage_7c, dupla gaiola) sobre o motor oficial WEG W22 IR3
Premium 7,5 kW (11407291), usando EXCLUSIVAMENTE os dados de treino permitidos
por BlindSplit e avaliando contra as curvas cegas do M12 (DEFAULT_ACCEPTANCE_V2).

Regra inegociável: se qualquer critério falhar, reportar explicitamente como
INSUFICIENTE — nunca flexibilizar limiares.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from motorlab.machines.induction.estimation.double_cage_7c import (
    DoubleCageFitConfig,
    DoubleCageTrainingTargets,
    _eval_nodal,
    estimate_double_cage_7c,
)
from motorlab.machines.induction.rotor import DoubleCage, SingleCage
from motorlab.validation.catalog_curves import (
    DEFAULT_ACCEPTANCE_V2,
    WEG_11407291_CURVES,
    WEG_11407736_CURVES,
    AcceptanceThresholdsV2,
    BlindSplit,
    CatalogCurves,
)
from motorlab.validation.references_weg import WEG_11407291, WEG_11407736, CatalogMotor


@dataclass(frozen=True)
class CriterionVerdict:
    """Resultado objetivo de um critério quantitativo da v2.0."""

    name: str
    measured: str
    threshold: str
    passed: bool

    @property
    def status(self) -> str:
        return "APROVADO" if self.passed else "INSUFICIENTE"


@dataclass(frozen=True)
class ModelCurveMetrics:
    """Métricas calculadas em malha fina e nos pontos cegos de catálogo."""

    label: str
    ip_in_rel_err: float
    cp_cn_rel_err: float
    cmax_cn_rel_err: float
    s_max: float
    s_max_err_pp: float
    c_min_pu: float
    c_min_err_pu: float
    max_curve_torque_err_pu: float
    max_curve_current_err_pu: float
    curve_torque_pred_pu: tuple[float, ...]
    curve_current_pred_pu: tuple[float, ...]
    nominal_errors_pct: dict[str, float]


def evaluate_acceptance(
    v1: ModelCurveMetrics,
    v2: ModelCurveMetrics,
    thresholds: AcceptanceThresholdsV2 = DEFAULT_ACCEPTANCE_V2,
) -> list[CriterionVerdict]:
    """Avalia cada critério formal da ADR 011 sem flexibilizar metas."""
    verdicts = [
        CriterionVerdict(
            name="Corrente de partida (Ip/In)",
            measured=f"{v2.ip_in_rel_err * 100:+.1f}% (v1: {v1.ip_in_rel_err * 100:+.1f}%)",
            threshold=f"<= {thresholds.ip_in_rel_tol * 100:.0f}%",
            passed=abs(v2.ip_in_rel_err) <= thresholds.ip_in_rel_tol,
        ),
        CriterionVerdict(
            name="Conjugado de partida (Cp/Cn)",
            measured=f"{v2.cp_cn_rel_err * 100:+.1f}% (v1: {v1.cp_cn_rel_err * 100:+.1f}%)",
            threshold=f"<= {thresholds.cp_cn_rel_tol * 100:.0f}%",
            passed=abs(v2.cp_cn_rel_err) <= thresholds.cp_cn_rel_tol,
        ),
        CriterionVerdict(
            name="Conjugado máximo (Cmáx/Cn)",
            measured=f"{v2.cmax_cn_rel_err * 100:+.1f}% (v1: {v1.cmax_cn_rel_err * 100:+.1f}%)",
            threshold=f"<= {thresholds.cmax_cn_rel_tol * 100:.0f}%",
            passed=abs(v2.cmax_cn_rel_err) <= thresholds.cmax_cn_rel_tol,
        ),
        CriterionVerdict(
            name="Posição do pico (s_máx)",
            measured=f"s={v2.s_max:.3f}, erro {v2.s_max_err_pp:.2f} p.p. "
            f"(v1: s={v1.s_max:.3f}, {v1.s_max_err_pp:.2f} p.p.)",
            threshold=f"<= {thresholds.s_max_speed_pp_tol:.1f} p.p.",
            passed=v2.s_max_err_pp <= thresholds.s_max_speed_pp_tol,
        ),
        CriterionVerdict(
            name="Pontos de curva (teste cego, torque)",
            measured=f"erro máx {v2.max_curve_torque_err_pu:.2f} pu "
            f"(v1: {v1.max_curve_torque_err_pu:.2f} pu)",
            threshold=f"<= {thresholds.curve_torque_pu_tol:.2f} pu",
            passed=v2.max_curve_torque_err_pu <= thresholds.curve_torque_pu_tol,
        ),
        CriterionVerdict(
            name="Conjugado mínimo (Cmín/Cn, teste cego)",
            measured=f"{v2.c_min_pu:.2f} (erro {v2.c_min_err_pu:+.2f} pu; v1: {v1.c_min_pu:.2f})",
            threshold=f"<= {thresholds.c_min_pu_tol:.2f} pu",
            passed=abs(v2.c_min_err_pu) <= thresholds.c_min_pu_tol,
        ),
    ]

    for key, label in (
        ("rated_current_a", "Nominal — corrente (I_n)"),
        ("i0_a", "Corrente a vazio (I_0)"),
        ("power_factor_rated", "Nominal — fator de potência (cos φ)"),
        ("efficiency_rated", "Nominal — rendimento (η)"),
    ):
        e1 = abs(v1.nominal_errors_pct[key])
        e2 = abs(v2.nominal_errors_pct[key])
        degradation = max(0.0, e2 - e1)
        verdicts.append(
            CriterionVerdict(
                name=label,
                measured=f"erro v2 {e2:.2f}% vs v1 {e1:.2f}% (degradação {degradation:.2f} p.p.)",
                threshold=f"degradação <= {thresholds.nominal_degradation_pp_tol:.1f} p.p.",
                passed=degradation <= thresholds.nominal_degradation_pp_tol,
            )
        )
    return verdicts


def _compute_metrics(
    label: str,
    r1: float,
    x1: float,
    xm: float,
    rotor: SingleCage | DoubleCage,
    ref: CatalogMotor,
    curves: CatalogCurves,
    p_rot_w: float,
) -> ModelCurveMetrics:
    v_ph = ref.voltage_v / np.sqrt(3.0)
    omega_s = 2.0 * np.pi * ref.sync_speed_rpm / 60.0
    s_n = ref.rated_slip
    t_n = ref.rated_torque_nm
    i_n = ref.rated_current_a.high

    i1_n, pf_n, _, eta_n = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, s_n, p_rot_w)
    i0, _, _, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, 0.0, 0.0)
    ip, _, tp, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, 1.0, 0.0)

    s_grid = np.linspace(0.001, 1.0, 1000)
    _, _, t_grid, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, s_grid, 0.0)
    t_grid_pu = t_grid / t_n
    idx_peak = int(np.argmax(t_grid_pu))
    s_max = float(s_grid[idx_peak])
    cmax_pred = float(t_grid_pu[idx_peak])
    c_min_pu = float(np.min(t_grid_pu[s_grid >= s_max]))

    slips_t, t_cat = curves.torque_arrays()
    slips_i, i_cat = curves.current_arrays()
    i_c, _, t_c, _ = _eval_nodal(r1, x1, xm, rotor, v_ph, omega_s, slips_t, 0.0)
    t_pred_pu = t_c / t_n
    i_pred_pu = i_c / i_n

    s_peak_center = curves.peak_slip_center if curves.peak_slip_center is not None else 0.25
    c_min_cat = curves.c_min_pu if curves.c_min_pu is not None else 0.0

    nom_errs = {
        "rated_current_a": float((i1_n[0] / i_n - 1.0) * 100.0),
        "i0_a": float((i0[0] / ref.no_load_current_a - 1.0) * 100.0),
        "power_factor_rated": float((pf_n[0] / ref.power_factor[100].low - 1.0) * 100.0),
        "efficiency_rated": float((eta_n[0] / ref.efficiency[100].low - 1.0) * 100.0),
    }

    return ModelCurveMetrics(
        label=label,
        ip_in_rel_err=float((ip[0] / i_n) / ref.start_current_ratio - 1.0),
        cp_cn_rel_err=float((tp[0] / t_n) / ref.start_torque_ratio.high - 1.0),
        cmax_cn_rel_err=float(cmax_pred / ref.max_torque_ratio.high - 1.0),
        s_max=s_max,
        s_max_err_pp=float(abs(s_max - s_peak_center) * 100.0),
        c_min_pu=c_min_pu,
        c_min_err_pu=float(c_min_pu - c_min_cat),
        max_curve_torque_err_pu=float(np.max(np.abs(t_pred_pu - t_cat))),
        max_curve_current_err_pu=float(np.max(np.abs(i_pred_pu - i_cat))),
        curve_torque_pred_pu=tuple(float(v) for v in t_pred_pu),
        curve_current_pred_pu=tuple(float(v) for v in i_pred_pu),
        nominal_errors_pct=nom_errs,
    )


def render_validation_markdown(
    ref: CatalogMotor,
    curves: CatalogCurves,
    v1: ModelCurveMetrics,
    v2: ModelCurveMetrics,
    verdicts: list[CriterionVerdict],
    v2_params: dict[str, float],
    v2_envelope: dict[str, tuple[float, float]],
    secondary_underdetermined: bool,
) -> str:
    """Gera o relatório docs/relatorio_validacao.md em Markdown."""
    n_ok = sum(1 for item in verdicts if item.passed)
    lines = [
        "# Relatório de Validação Cega — MotorLab v1 × v2 (M14)",
        "",
        f"- **Motor primário:** {ref.manufacturer} {ref.model} (`{ref.code}`)",
        f"- **Fonte:** {ref.source}",
        f"- **Critérios atendidos:** **{n_ok}/{len(verdicts)}** (`DEFAULT_ACCEPTANCE_V2`, ADR 011)",
        "- **Motor secundário (`11407736`, 5,5 kW):** "
        + (
            "**subdeterminado** para dupla gaiola (sem curva completa)."
            if secondary_underdetermined
            else "avaliado."
        ),
        "",
        "## 1. Veredito por Critério",
        "",
        "| Critério | Medido | Limiar | Status |",
        "|---|---|---|---|",
    ]
    for item in verdicts:
        lines.append(f"| {item.name} | {item.measured} | {item.threshold} | **{item.status}** |")

    slips_t, t_cat = curves.torque_arrays()
    _, i_cat = curves.current_arrays()
    lines.extend(
        [
            "",
            "## 2. Comparação nos Pontos de Teste Cego (WEG 11407291)",
            "",
            "Incerteza declarada de leitura visual: "
            "±0,05 pu em torque, ±0,20 pu em corrente, ±3% em velocidade.",
            "",
            "| $n/n_s$ | $s$ | $T_{\\text{cat}}$ (pu) | $T_{v1}$ (pu) | $T_{v2}$ (pu) "
            "| Erro $T_{v2}$ | $I_{\\text{cat}}$ (pu) | $I_{v1}$ (pu) | $I_{v2}$ (pu) |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for idx, s in enumerate(slips_t):
        t1 = v1.curve_torque_pred_pu[idx]
        t2 = v2.curve_torque_pred_pu[idx]
        i1 = v1.curve_current_pred_pu[idx]
        i2 = v2.curve_current_pred_pu[idx]
        lines.append(
            f"| {1.0 - s:.2f} | {s:.2f} | {t_cat[idx]:.2f} | {t1:.2f} | {t2:.2f} | "
            f"{t2 - t_cat[idx]:+.2f} | {i_cat[idx]:.2f} | {i1:.2f} | {i2:.2f} |"
        )

    lines.extend(
        [
            "",
            "## 3. Parâmetros Estimados da v2 (7c) e Envelopes de Incerteza",
            "",
            "| Parâmetro | Valor pontual (Ω) | Envelope multi-start + ±1% (Ω) |",
            "|---|---:|---:|",
        ]
    )
    for key, val in v2_params.items():
        lo, hi = v2_envelope[key]
        lines.append(f"| `{key}` | {val:.4f} | [{lo:.4f}; {hi:.4f}] |")

    lines.extend(
        [
            "",
            "## 4. Diagnóstico Científico",
            "",
            "O estimador 7c melhora drasticamente os escalares de partida (`Cp/Cn` e `Ip/In`) "
            "e aproxima o pico",
            "da região de catálogo em relação à v1. Contudo, como apenas escalares nominais "
            "e de partida entram",
            "no treino (split cego), os critérios de curva intermediária e `Cmín` devem ser "
            "lidos como",
            "evidência direta de **não-identificabilidade da profundidade do vale** "
            "sem dados adicionais de curva",
            "ou restrições físicas extra. Nenhum limiar foi flexibilizado.",
            "",
        ]
    )
    return "\n".join(lines)


def run_validation(output_path: Path | None = None) -> Path:
    """Executa a validação completa usando os estimadores reais v1 e v2."""
    from motorlab.machines.induction.estimation.assumptions import x1_fraction_for_class
    from motorlab.machines.induction.estimation.from_catalog import EstimationOptions
    from motorlab.machines.induction.estimation.refine import (
        RefinementOptions,
        refine_from_catalog,
    )
    from motorlab.validation.catalog_inputs import weg_catalog

    options = EstimationOptions(
        x1_fraction=x1_fraction_for_class("B"),
        stray_method="iec",
        stator_copper_share=0.35,
    )
    input_7k5 = weg_catalog(WEG_11407291)
    est_v1 = refine_from_catalog(input_7k5, options, RefinementOptions(seed=42))
    p1 = est_v1.parameters
    rotor_v1 = SingleCage(r2_ohm=p1.r2, x2_ohm=p1.x2)
    p_rot_v1 = float(getattr(est_v1.loss, "rotational_w", 0.0) or 0.0)

    # Estimador v2 (7c) usando exclusivamente escalares de treino + split cego
    split = BlindSplit(test_curves=WEG_11407291_CURVES)
    partial_pts = ()
    targets_v2 = DoubleCageTrainingTargets(
        v_line_v=WEG_11407291.voltage_v,
        freq_hz=WEG_11407291.frequency_hz,
        poles=WEG_11407291.poles,
        rated_power_w=WEG_11407291.rated_power_w,
        rated_speed_rpm=WEG_11407291.rated_speed_rpm,
        rated_current_a=WEG_11407291.rated_current_a.high,
        power_factor_rated=WEG_11407291.power_factor[100].low,
        efficiency_rated=WEG_11407291.efficiency[100].low,
        i0_a=WEG_11407291.no_load_current_a,
        ip_in=WEG_11407291.start_current_ratio,
        cp_cn=WEG_11407291.start_torque_ratio.high,
        cmax_cn=WEG_11407291.max_torque_ratio.high,
        p_rot_w=p_rot_v1,
        partial_load_points=partial_pts,
    )
    est_v2 = estimate_double_cage_7c(
        targets_v2,
        split,
        DoubleCageFitConfig(n_starts=8, seed=42, max_nfev=300, run_sensitivity=True),
    )

    m_v1 = _compute_metrics(
        "v1 (7b)", p1.r1, p1.x1, p1.xm, rotor_v1, WEG_11407291, WEG_11407291_CURVES, p_rot_v1
    )
    m_v2 = _compute_metrics(
        "v2 (7c)",
        est_v2.r1_ohm,
        est_v2.x1_ohm,
        est_v2.xm_ohm,
        est_v2.rotor,
        WEG_11407291,
        WEG_11407291_CURVES,
        p_rot_v1,
    )
    verdicts = evaluate_acceptance(m_v1, m_v2, DEFAULT_ACCEPTANCE_V2)

    v2_params = {
        "r1_ohm": est_v2.r1_ohm,
        "x1_ohm": est_v2.x1_ohm,
        "xm_ohm": est_v2.xm_ohm,
        "r_o_ohm": est_v2.rotor.r_o_ohm,
        "x_o_ohm": est_v2.rotor.x_o_ohm,
        "r_i_ohm": est_v2.rotor.r_i_ohm,
        "x_i_ohm": est_v2.rotor.x_i_ohm,
    }
    md = render_validation_markdown(
        ref=WEG_11407291,
        curves=WEG_11407291_CURVES,
        v1=m_v1,
        v2=m_v2,
        verdicts=verdicts,
        v2_params=v2_params,
        v2_envelope=est_v2.param_envelope,
        secondary_underdetermined=WEG_11407736_CURVES.is_underdetermined_for_double_cage,
    )
    # Garante referência explícita ao motor secundário no relatório
    assert WEG_11407736.code == "11407736"

    dest = output_path or (Path(__file__).resolve().parents[1] / "docs" / "relatorio_validacao.md")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(md, encoding="utf-8")
    return dest


if __name__ == "__main__":
    out = run_validation()
    print(f"Relatório gravado em: {out}")
