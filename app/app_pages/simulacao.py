"""Página principal de simulação do MotorLab (v1: motor de indução trifásico)."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

import numpy as np
import streamlit as st

_APP_DIR = Path(__file__).resolve().parents[1]
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

from charts import (  # noqa: E402
    plotly_efficiency_power_factor,
    plotly_start_time,
    plotly_start_torques,
    plotly_torque_speed,
)
from charts_v2 import plotly_double_cage_blind_overlay  # noqa: E402
from formatting import (  # noqa: E402
    UNICODE_PARAMETER_LABELS,
    UNICODE_PARAMETER_SHORT,
    dot_comparison_table,
    dot_decimals,
    dot_fit_table,
    dot_loss_quantities_table,
    dot_losses_table,
    dot_parameter_table,
    fmt_dot,
    format_banner_text,
    format_report_markdown,
    unicode_thevenin_metrics,
)
from presets import PRESET_NAMES, apply_selected_preset, init_session_state  # noqa: E402
from schematic import circuit_svg  # noqa: E402

from motorlab.core.operating import analyze_load  # noqa: E402
from motorlab.core.provenance import ProcedureRecord  # noqa: E402
from motorlab.machines.induction.estimation.double_cage_7c import (  # noqa: E402
    DoubleCageFitConfig,
    DoubleCageTrainingTargets,
    _eval_nodal,
    estimate_double_cage_7c,
)
from motorlab.machines.induction.estimation.from_tests import (  # noqa: E402
    LockedRotorData,
    NoLoadData,
    estimate_from_tests,
    stator_resistance_from_dc,
)
from motorlab.machines.induction.losses import (  # noqa: E402
    LossAssumptions,
    balance_at_output,
    balance_at_speed,
)
from motorlab.machines.induction.operating_point import operate_at_speed  # noqa: E402
from motorlab.machines.induction.params import InductionMotor, Supply  # noqa: E402
from motorlab.machines.induction.regions import Region  # noqa: E402
from motorlab.machines.induction.starting import simulate_start  # noqa: E402
from motorlab.machines.induction.thevenin import max_torque  # noqa: E402
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed  # noqa: E402
from motorlab.report.report import UNKNOWN, Limits, build_report  # noqa: E402
from motorlab.ui.model import (  # noqa: E402
    LOAD_KINDS,
    ORIGIN_CHOICES,
    START_KINDS,
    CatalogUIResult,
    build_load,
    build_start_method,
    circuit_parameters,
    estimate_catalog_for_ui,
    manual_quantities,
)
from motorlab.ui.v2_panel import (  # noqa: E402
    DEFAULT_M14_SNAPSHOT,
    ROTOR_DOUBLE_LABEL,
    ROTOR_MODEL_OPTIONS,
    build_blind_split_table,
    build_envelope_rows,
    underdetermination_warning,
    v2_status_css,
)
from motorlab.validation.catalog_curves import (  # noqa: E402
    MD1_CURVES,
    WEG_11407291_CURVES,
    WEG_11407736_CURVES,
    BlindSplit,
    CatalogCurves,
)

init_session_state()
st.markdown(v2_status_css(), unsafe_allow_html=True)

with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.title("MotorLab — motor de indução trifásico", width="content")
    st.link_button(
        "Como funcionamos?",
        url="?view=como_funcionamos",
        icon=":material/menu_book:",
        help=(
            "Abre em uma nova guia a documentação auditável com equações, "
            "hipóteses, limitações e referências de código e testes."
        ),
    )

st.caption(
    "Modelo de regime permanente com parâmetros constantes (v1): sem efeito pelicular nem "
    "saturação. Perdas no ferro, de atrito/ventilação e suplementares são assumidas."
)


def _set_speed(target: int) -> None:
    st.session_state["speed_rpm"] = int(target)


# ----------------------------------------------------------------------------- barra lateral
with st.sidebar:
    st.header("Pré-configuração")
    st.selectbox(
        "Preset de motor e carga",
        PRESET_NAMES,
        key="preset_name",
        on_change=apply_selected_preset,
    )

    st.header("Motor e alimentação")
    poles = st.selectbox("Número de polos", [2, 4, 6, 8], key="poles")
    v_line = st.number_input(
        "Tensão de linha (V)",
        min_value=50.0,
        max_value=15000.0,
        step=10.0,
        format="%.1f",
        key="v_line",
    )
    frequency = st.selectbox("Frequência (Hz)", [50.0, 60.0], key="frequency")

    st.header("Parâmetros do circuito")
    source = st.radio(
        "Como obter os parâmetros",
        [
            "Digitar valores",
            "Calcular a partir de ensaios",
            "Estimar a partir de placa / catálogo",
        ],
        key="param_source",
    )
    quantities = {}
    catalog_res: CatalogUIResult | None = None
    if source == "Digitar valores":
        st.caption("Valores iniciais: motor didático MD-1 (hipotético, da apostila).")
        values, origins = {}, {}
        for name, label in UNICODE_PARAMETER_LABELS.items():
            values[name] = st.number_input(
                label + " [Ω]",
                min_value=0.0001,
                step=0.05,
                format="%.4f",
                key=f"val_{name}",
            )
        with st.expander("Origem de cada parâmetro"):
            st.caption("Informe a origem de cada valor. Sem informação, fica como assumida.")
            for name, short_label in UNICODE_PARAMETER_SHORT.items():
                origins[name] = st.selectbox(
                    f"Origem de {short_label}",
                    list(ORIGIN_CHOICES),
                    key=f"org_{name}",
                )
        quantities = manual_quantities(values, origins)
    elif source == "Calcular a partir de ensaios":
        with st.expander("Registro dos ensaios", expanded=True):
            method_name = st.text_input("Método", key="test_method")
            standard = st.text_input("Norma", key="test_standard")
            edition = st.text_input("Edição da norma", key="test_edition")
            t_ref = st.number_input(
                "Temperatura de referência (°C)", format="%.1f", key="test_t_ref"
            )
            f_ref = st.number_input(
                "Frequência nominal (Hz)", min_value=1.0, format="%.1f", key="test_f_ref"
            )
        with st.expander("Ensaio de resistência CC", expanded=True):
            r_term = st.number_input(
                "Resistência entre bornes (Ω)",
                min_value=0.0001,
                format="%.4f",
                key="test_r_term",
            )
            conn = st.selectbox("Ligação", ["Y", "D"], key="test_conn")
            t_meas = st.number_input("Temperatura da medida (°C)", format="%.1f", key="test_t_meas")
        with st.expander("Ensaio a vazio", expanded=True):
            nl_v = st.number_input(
                "Tensão de linha a vazio (V)", min_value=1.0, format="%.1f", key="test_nl_v"
            )
            nl_i = st.number_input(
                "Corrente a vazio (A)", min_value=0.01, format="%.3f", key="test_nl_i"
            )
            nl_p = st.number_input(
                "Potência trifásica a vazio (W)", min_value=0.01, format="%.1f", key="test_nl_p"
            )
        with st.expander("Ensaio de rotor bloqueado", expanded=True):
            lr_v = st.number_input(
                "Tensão de linha com rotor bloqueado (V)",
                min_value=1.0,
                format="%.1f",
                key="test_lr_v",
            )
            lr_i = st.number_input(
                "Corrente com rotor bloqueado (A)",
                min_value=0.01,
                format="%.3f",
                key="test_lr_i",
            )
            lr_p = st.number_input(
                "Potência trifásica com rotor bloqueado (W)",
                min_value=0.01,
                format="%.1f",
                key="test_lr_p",
            )
            lr_f = st.number_input(
                "Frequência do ensaio (Hz)", min_value=1.0, format="%.1f", key="test_lr_f"
            )
        frac = st.slider(
            "X₁ / (X₁ + X'₂) — regra empírica (assumida)",
            0.2,
            0.8,
            step=0.01,
            key="test_x1_frac",
        )
        try:
            dc_record = ProcedureRecord(method_name, standard, edition, t_ref, f_ref)
            r1_q = stator_resistance_from_dc(r_term, conn, dc_record, t_meas)
            lr_record = ProcedureRecord(method_name, standard, edition, t_ref, lr_f)
            est = estimate_from_tests(
                r1_q,
                NoLoadData(
                    nl_v,
                    nl_i,
                    nl_p,
                    ProcedureRecord(method_name, standard, edition, t_ref, f_ref),
                ),
                LockedRotorData(lr_v, lr_i, lr_p, lr_record),
                rated_frequency=f_ref,
                stator_reactance_fraction=frac,
            )
            quantities = est.quantities
        except ValueError as err:
            st.error(f"Ensaios inconsistentes: {dot_decimals(str(err))}")
            st.stop()
    elif source == "Estimar a partir de placa / catálogo":
        cat_rated_kw = st.number_input(
            "Potência nominal (kW)", min_value=0.1, step=0.5, format="%.2f", key="cat_rated_kw"
        )
        cat_rated_rpm = st.number_input(
            "Rotação nominal (rpm)", min_value=1.0, step=5.0, format="%.1f", key="cat_rated_rpm"
        )
        cat_in = st.number_input(
            "Corrente nominal Iₙ (A)", min_value=0.01, step=0.5, format="%.2f", key="cat_in"
        )
        cat_i0 = st.number_input(
            "Corrente a vazio I₀ (A)", min_value=0.01, step=0.1, format="%.2f", key="cat_i0"
        )
        cat_ip_in = st.number_input(
            "Razão Iₚ/Iₙ", min_value=1.01, step=0.1, format="%.2f", key="cat_ip_in"
        )
        cat_cp_cn = st.number_input(
            "Razão Cₚ/Cₙ", min_value=0.01, step=0.1, format="%.2f", key="cat_cp_cn"
        )
        cat_eff_100 = st.number_input(
            "Rendimento 100% η₁₀₀% (%)",
            min_value=1.0,
            max_value=99.9,
            step=0.5,
            format="%.2f",
            key="cat_eff_100",
        )
        cat_pf_100 = st.number_input(
            "Fator de potência 100% cos φ₁₀₀%",
            min_value=0.0,
            max_value=0.999,
            step=0.01,
            format="%.3f",
            key="cat_pf_100",
        )
        with st.expander("Dados opcionais e hipóteses"):
            cat_cmax_cn = st.number_input(
                "Conjugado máximo Cₘáₓ/Cₙ (0 = omitir)",
                min_value=0.0,
                step=0.1,
                format="%.2f",
                key="cat_cmax_cn",
            )
            cat_eff_75 = st.number_input(
                "Rendimento 75% η₇₅% (%, 0 = omitir)",
                min_value=0.0,
                max_value=99.9,
                step=0.5,
                format="%.2f",
                key="cat_eff_75",
            )
            cat_eff_50 = st.number_input(
                "Rendimento 50% η₅₀% (%, 0 = omitir)",
                min_value=0.0,
                max_value=99.9,
                step=0.5,
                format="%.2f",
                key="cat_eff_50",
            )
            cat_pf_75 = st.number_input(
                "Fator de potência 75% cos φ₇₅% (0 = omitir)",
                min_value=0.0,
                max_value=0.999,
                step=0.01,
                format="%.3f",
                key="cat_pf_75",
            )
            cat_pf_50 = st.number_input(
                "Fator de potência 50% cos φ₅₀% (0 = omitir)",
                min_value=0.0,
                max_value=0.999,
                step=0.01,
                format="%.3f",
                key="cat_pf_50",
            )
            cat_design_class = st.selectbox(
                "Categoria / Classe de projeto",
                ["B", "A", "C", "D", "rotor bobinado"],
                key="cat_design_class",
            )
            cat_stray_method = st.selectbox(
                "Método de perdas suplementares",
                ["iec", "ieee112", "fracao"],
                key="cat_stray_method",
            )
            cat_stray_fraction = 0.5
            if cat_stray_method == "fracao":
                cat_stray_fraction = st.number_input(
                    "Perdas suplementares (% da potência convertida)",
                    min_value=0.0,
                    max_value=5.0,
                    step=0.1,
                    format="%.2f",
                    key="cat_stray_fraction",
                )
            cat_iron_share = st.slider(
                "Fração de perdas no ferro sobre rotacionais",
                0.0,
                1.0,
                step=0.05,
                key="cat_iron_share",
            )
            cat_r1_measured = st.number_input(
                "R₁ medida opcional (Ω, 0.0 = inferir)",
                min_value=0.0,
                step=0.05,
                format="%.4f",
                key="cat_r1_measured",
            )
            cat_use_refine = st.checkbox(
                "Refinar por mínimos quadrados (7b)",
                key="cat_use_refine",
            )
        try:
            catalog_res = estimate_catalog_for_ui(
                poles=int(poles),
                frequency=float(frequency),
                v_line=float(v_line),
                rated_kw=float(cat_rated_kw),
                rated_rpm=float(cat_rated_rpm),
                rated_current=float(cat_in),
                no_load_current=float(cat_i0),
                ip_in=float(cat_ip_in),
                cp_cn=float(cat_cp_cn),
                eff_100_pct=float(cat_eff_100),
                pf_100=float(cat_pf_100),
                cmax_cn=float(cat_cmax_cn),
                eff_75_pct=float(cat_eff_75),
                eff_50_pct=float(cat_eff_50),
                pf_75=float(cat_pf_75),
                pf_50=float(cat_pf_50),
                design_class=str(cat_design_class),
                stray_method=str(cat_stray_method),
                stray_fraction_pct=float(cat_stray_fraction),
                iron_share=float(cat_iron_share),
                r1_measured=float(cat_r1_measured),
                use_refine=bool(cat_use_refine),
            )
            quantities = catalog_res.circuit_quantities
        except ValueError as err:
            st.error(f"Dados de placa/catálogo inconsistentes: {dot_decimals(str(err))}")
            st.stop()

    if catalog_res is None:
        st.header("Perdas assumidas")
        st.caption("Valores do exemplo da apostila (MD-1). Ajuste ao seu motor.")
        iron = st.number_input(
            "Ferro (W)", min_value=0.0, step=10.0, format="%.1f", key="loss_iron"
        )
        fw = st.number_input(
            "Atrito e ventilação (W)", min_value=0.0, step=10.0, format="%.1f", key="loss_fw"
        )
        stray = st.number_input(
            "Suplementares (% da potência convertida)",
            min_value=0.0,
            max_value=5.0,
            step=0.1,
            format="%.2f",
            key="loss_stray",
        )
        rated_kw = st.number_input(
            "Potência nominal de referência (kW)",
            min_value=0.0,
            step=0.5,
            format="%.2f",
            key="rated_kw",
        )
    else:
        rated_kw = float(cat_rated_kw)

try:
    params = circuit_parameters(quantities)
    motor = InductionMotor(params, int(poles))
    supply = Supply(float(v_line), float(frequency))
    loss = (
        catalog_res.loss
        if catalog_res is not None
        else LossAssumptions(float(iron), float(fw), float(stray) / 100.0)
    )
except ValueError as err:
    st.error(f"Dados inválidos: {dot_decimals(str(err))}")
    st.stop()

ns = motor.sync_speed_rpm(supply)

with st.sidebar:
    st.header("Carga e partida")
    kind = st.selectbox("Carga", LOAD_KINDS, key="load_kind")
    kw: dict[str, float] = {}
    if kind != LOAD_KINDS[0]:
        if kind == LOAD_KINDS[4]:
            kw["power"] = st.number_input(
                "Potência (W)", min_value=1.0, step=100.0, format="%.1f", key="load_power"
            )
            kw["speed_min_rpm"] = st.number_input(
                "Velocidade mínima da faixa (rpm)",
                min_value=1.0,
                step=10.0,
                format="%.1f",
                key="load_speed_min_rpm",
            )
        else:
            kw["torque"] = st.number_input(
                "Torque nominal da carga (N·m)",
                min_value=0.0,
                step=1.0,
                format="%.1f",
                key="load_torque",
            )
            kw["speed_rpm"] = st.number_input(
                "Velocidade nominal da carga (rpm)",
                min_value=1.0,
                step=10.0,
                format="%.1f",
                key="load_speed_rpm",
            )
            if kind == LOAD_KINDS[3]:
                kw["torque_static"] = st.number_input(
                    "Torque estático (N·m)",
                    min_value=0.0,
                    step=1.0,
                    format="%.1f",
                    key="load_torque_static",
                )
    inertia = st.number_input(
        "Inércia total no eixo (kg·m²)",
        min_value=0.001,
        step=0.1,
        format="%.3f",
        key="inertia",
    )
    start_kind = st.selectbox("Método de partida", START_KINDS, key="start_kind")
    start_kw: dict[str, float] = {}
    if start_kind == START_KINDS[1]:
        start_kw["switch_rpm"] = st.number_input(
            "Comutar para triângulo em (rpm)",
            min_value=1.0,
            step=10.0,
            format="%.1f",
            key="start_switch_rpm",
        )
    elif start_kind == START_KINDS[2]:
        start_kw["k"] = st.slider(
            "Tensão inicial k (fração da nominal)",
            0.2,
            1.0,
            step=0.01,
            key="start_soft_k",
        )
        start_kw["ramp_time"] = st.number_input(
            "Tempo de rampa (s, 0 = tensão constante)",
            min_value=0.0,
            step=0.5,
            format="%.2f",
            key="start_ramp_time",
        )

    st.header("Critérios (opcionais)")
    use_limits = st.checkbox("Definir limites para o relatório", key="use_limits")
    limits = Limits(rated_output=rated_kw * 1e3 if rated_kw > 0 else None)
    if use_limits:
        t_lim = st.number_input(
            "Tempo máximo de partida (s)",
            min_value=0.1,
            step=0.5,
            format="%.2f",
            key="limit_start_time",
        )
        i_lim = st.number_input(
            "Corrente máxima de partida (A)",
            min_value=1.0,
            step=5.0,
            format="%.1f",
            key="limit_start_current",
        )
        limits = Limits(limits.rated_output, t_lim, i_lim)

load = build_load(kind, **kw)
method = build_start_method(start_kind, **start_kw)

# ----------------------------------------------------------------------------- abas
tab_op, tab_curves, tab_start, tab_params, tab_report = st.tabs(
    ["Ponto de operação", "Curvas", "Carga e partida", "Parâmetros", "Relatório"]
)

with tab_op:
    min_speed = int(-0.5 * ns)
    max_speed = int(1.5 * ns)
    cur_speed = int(st.session_state["speed_rpm"])
    if cur_speed < min_speed or cur_speed > max_speed:
        st.session_state["speed_rpm"] = max(min_speed, min(max_speed, cur_speed))

    s_max, _ = max_torque(motor, supply)
    n_tmax = max(min_speed, min(max_speed, round((1.0 - s_max) * ns)))
    n_sync_btn = max(min_speed, min(max_speed, round(ns)))
    nominal_rpm = round(0.97 * ns)
    if rated_kw > 0:
        with contextlib.suppress(ValueError):
            nominal_rpm = round(balance_at_output(motor, supply, loss, rated_kw * 1e3).speed_rpm)
    elif load is not None:
        _op_load = analyze_load(torque_of_speed(motor, supply), load, sync_omega(motor, supply))
        if _op_load.operating is not None:
            nominal_rpm = round(_op_load.operating.speed_rpm)
    nominal_rpm = max(min_speed, min(max_speed, nominal_rpm))

    b_cols = st.columns(4)
    b_cols[0].button("Partida (0 rpm)", on_click=_set_speed, args=(0,), width="stretch")
    b_cols[1].button("Nominal", on_click=_set_speed, args=(nominal_rpm,), width="stretch")
    b_cols[2].button("Tₘáₓ", on_click=_set_speed, args=(n_tmax,), width="stretch")
    b_cols[3].button("Síncrona (nₛ)", on_click=_set_speed, args=(n_sync_btn,), width="stretch")

    speed = st.slider(
        "Velocidade do eixo (rpm)",
        min_value=min_speed,
        max_value=max_speed,
        step=1,
        key="speed_rpm",
    )

    op = operate_at_speed(motor, supply, float(speed))
    bal = balance_at_speed(motor, supply, loss, float(speed))
    st.caption(
        f"Velocidade síncrona $n_s = {op.sync_speed_rpm:.0f}$ rpm · "
        f"Escorregamento $s = {op.slip * 100:.2f}\\%$ · "
        f"Torque máximo $T_{{\\text{{máx}}}}$ em ${n_tmax:.0f}$ rpm"
    )

    verdict_md = format_banner_text(op.verdict())
    if op.region is Region.MOTOR:
        st.success(verdict_md)
    elif op.region is Region.BRAKING:
        st.warning(verdict_md)
    else:
        st.info(verdict_md)

    c = st.columns(4)
    c[0].metric("Velocidade síncrona (nₛ)", fmt_dot(op.sync_speed_rpm, 0, " rpm"))
    c[1].metric("Escorregamento (s)", fmt_dot(op.slip * 100, 2, " %"))
    c[2].metric("Frequência do rotor (fᵣ)", fmt_dot(op.rotor_frequency, 2, " Hz"))
    c[3].metric("Região", op.region.value)

    c = st.columns(4)
    c[0].metric("Torque eletromagnético (τₑₘ)", fmt_dot(bal.torque_em, 1, " N·m"))
    c[1].metric("Torque de eixo (τₑᵢₓₒ)", fmt_dot(bal.torque_shaft, 1, " N·m"))
    c[2].metric("Potência de entrada", fmt_dot(bal.p_in / 1e3, 2, " kW"))
    c[3].metric("Potência no eixo", fmt_dot(bal.p_out / 1e3, 2, " kW"))

    c = st.columns(4)
    c[0].metric("Rendimento (η)", fmt_dot(bal.efficiency * 100, 1, " %"))
    c[1].metric("Fator de potência (cos φ)", fmt_dot(bal.power_factor, 3))
    c[2].metric("Corrente de linha (I₁)", fmt_dot(bal.line_current_abs, 1, " A"))
    c[3].metric("Corrente nos enrolamentos", fmt_dot(bal.stator_current_abs, 1, " A"))

    st.plotly_chart(
        plotly_torque_speed(motor, supply, speed_rpm=float(speed), load=load),
        width="stretch",
    )
    st.subheader("Perdas")
    st.dataframe(dot_losses_table(bal), hide_index=True, width="stretch")

with tab_curves:
    st.plotly_chart(
        plotly_torque_speed(motor, supply, load=load),
        width="stretch",
    )
    if rated_kw > 0:
        try:
            st.plotly_chart(
                plotly_efficiency_power_factor(motor, supply, loss, rated_kw * 1e3),
                width="stretch",
            )
        except ValueError as err:
            st.warning(f"Curva de carga parcial indisponível: {dot_decimals(str(err))}")
    else:
        st.info(
            "Informe a potência nominal de referência para ver rendimento ($\\eta$) e "
            "fator de potência ($\\cos\\varphi$) × carga."
        )

with tab_start:
    if load is None:
        st.info("Escolha uma carga na barra lateral para analisar o ponto de operação e a partida.")
    else:
        analysis = analyze_load(torque_of_speed(motor, supply), load, sync_omega(motor, supply))
        (st.success if analysis.starts else st.error)(format_banner_text(analysis.verdict()))
        result = simulate_start(motor, supply, load, float(inertia), method, t_max=20.0)
        (st.success if result.reached else st.error)(format_banner_text(result.verdict()))

        col_l, col_r = st.columns(2)
        col_l.plotly_chart(plotly_start_torques(result), width="stretch")
        col_r.plotly_chart(plotly_start_time(result), width="stretch")

        st.subheader("Métodos de partida: corrente e torque com o rotor parado")
        st.dataframe(
            dot_comparison_table(motor, supply, float(st.session_state["start_soft_k"])),
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "Corrente e torque pelo modelo quase estático; o pico real de "
            "comutação Y→Δ exige o modelo dq (v3)."
        )

with tab_params:
    st.subheader("Circuito equivalente por fase")
    st.html(circuit_svg(quantities, supply))
    st.dataframe(dot_parameter_table(quantities), hide_index=True, width="stretch")

    st.subheader("Equivalente de Thévenin e partida")
    summary_items = unicode_thevenin_metrics(motor, supply)
    cols = st.columns(4)
    for i, (name, value_str) in enumerate(summary_items):
        cols[i % 4].metric(name, value_str)

    if catalog_res is not None:
        st.subheader("Perdas estimadas / assumidas")
        st.dataframe(
            dot_loss_quantities_table(catalog_res.loss_quantities),
            hide_index=True,
            width="stretch",
        )

        st.subheader("Comparação Catálogo × Modelo (Resíduos)")
        if catalog_res.refined:
            conv_msg = (
                f"Refino por mínimos quadrados (7b) convergiu: custo ponderado "
                f"`{fmt_dot(catalog_res.cost_initial, 4)}` → "
                f"`{fmt_dot(catalog_res.cost_final, 4)}`."
            )
            if catalog_res.converged:
                st.success(conv_msg)
            else:
                st.warning(
                    "Refino por mínimos quadrados (7b) atingiu o limite de iterações sem "
                    f"convergência plena (custo `{fmt_dot(catalog_res.cost_initial, 4)}` → "
                    f"`{fmt_dot(catalog_res.cost_final, 4)}`)."
                )
        st.dataframe(
            dot_fit_table(catalog_res.fit_rows),
            hide_index=True,
            width="stretch",
        )
        st.info(
            "Desvios elevados em $C_p/C_n$ na partida são esperados no modelo v1 de parâmetros "
            "constantes devido à ausência de efeito pelicular nas barras do rotor."
        )

    @st.fragment
    def _render_v2_validation_panel() -> None:
        preset_name = str(st.session_state.get("preset_name", ""))
        curves: CatalogCurves | None = None
        if "11407291" in preset_name:
            curves = WEG_11407291_CURVES
        elif "11407736" in preset_name:
            curves = WEG_11407736_CURVES
        elif "MD-1" in preset_name:
            curves = MD1_CURVES

        with st.expander(
            "Dupla gaiola (v2 — 7c) e validacao cega (M14)",
            expanded=False,
        ):
            rotor_choice = st.radio(
                "Modelo de rotor (exploratorio v2)",
                ROTOR_MODEL_OPTIONS,
                horizontal=True,
                key="v2_rotor_model_choice",
            )
            snap = DEFAULT_M14_SNAPSHOT
            st.markdown(
                f'<div class="ml-v2-card">'
                f"<strong>Validacao cega M14 ({snap.motor_id}, commit {snap.commit_ref}):</strong> "
                f'<span class="ml-v2-badge-ok">{snap.n_passed} APROVADO</span> '
                f'<span class="ml-v2-badge-ng">{snap.n_failed} INSUFICIENTE</span> '
                f"({snap.score_label})<br><small>{snap.note}</small></div>",
                unsafe_allow_html=True,
            )
            st.dataframe(
                [
                    {
                        "Criterio": v.criterion,
                        "Medido": v.measured,
                        "Limiar": v.threshold,
                        "Status": v.status,
                    }
                    for v in snap.verdicts
                ],
                hide_index=True,
                width="stretch",
            )

            warn_msg = underdetermination_warning(curves)
            if warn_msg is not None:
                st.warning(warn_msg)

            if curves is not None:
                split = BlindSplit(test_curves=curves)
                st.dataframe(
                    build_blind_split_table(split),
                    hide_index=True,
                    width="stretch",
                )

            if rotor_choice == ROTOR_DOUBLE_LABEL:
                if curves is None or not curves.has_torque_curve or catalog_res is None:
                    st.info(
                        "Selecione o preset **WEG W22 7.5 kW — Cód. 11407291 (Catálogo)** "
                        "para executar o ajuste exploratório 7c e visualizar o overlay cego."
                    )
                else:
                    try:
                        p_rot_w = float(loss.iron + loss.friction_windage)
                        targets = DoubleCageTrainingTargets(
                            v_line_v=float(v_line),
                            freq_hz=float(frequency),
                            poles=int(poles),
                            rated_power_w=float(cat_rated_kw) * 1e3,
                            rated_speed_rpm=float(cat_rated_rpm),
                            rated_current_a=float(cat_in),
                            power_factor_rated=float(cat_pf_100),
                            efficiency_rated=float(cat_eff_100) / 100.0,
                            i0_a=float(cat_i0),
                            ip_in=float(cat_ip_in),
                            cp_cn=float(cat_cp_cn),
                            cmax_cn=float(cat_cmax_cn),
                            p_rot_w=p_rot_w,
                        )
                        fit = estimate_double_cage_7c(
                            targets,
                            BlindSplit(test_curves=curves),
                            DoubleCageFitConfig(),
                        )
                        st.dataframe(
                            build_envelope_rows(fit),
                            hide_index=True,
                            width="stretch",
                        )
                        slips = np.linspace(0.005, 1.0, 200)
                        speed_ratio = 1.0 - slips
                        _, t_v2_nm, _, _ = _eval_nodal(
                            fit.r1_ohm,
                            fit.x1_ohm,
                            fit.xm_ohm,
                            fit.rotor,
                            targets.v_phase_v,
                            targets.omega_s,
                            slips,
                            fit.p_rot_w,
                        )
                        v2_pu = t_v2_nm / targets.rated_torque_nm
                        fig_overlay = plotly_double_cage_blind_overlay(
                            speed_ratio=speed_ratio,
                            v1_torque_pu=None,
                            v2_torque_pu=v2_pu,
                            curves=curves,
                        )
                        st.plotly_chart(fig_overlay, width="stretch")
                    except ValueError as err:
                        st.error(f"Ajuste dupla gaiola indisponível: {err}")

    _render_v2_validation_panel()

with tab_report:
    if load is None:
        st.info("Escolha uma carga na barra lateral para gerar o relatório.")
    else:
        report = build_report(
            motor,
            supply,
            loss,
            load,
            float(inertia),
            method,
            limits,
            title="Relatório do motor",
        )
        clean_md = format_report_markdown(report.to_markdown())
        unverified = [c.name for c in report.checks if c.status == UNKNOWN]
        banner_msg = f"**Veredito: {report.overall}.**"
        if unverified:
            banner_msg += (
                " Itens não verificados (sem critério informado): " + ", ".join(unverified) + "."
            )
        if report.overall == "ATENDE":
            st.success(banner_msg)
        elif report.overall == "NÃO ATENDE":
            st.error(banner_msg)
        else:
            st.warning(banner_msg)

        st.download_button(
            "Baixar relatório (.md)",
            clean_md,
            file_name="relatorio_motorlab.md",
            mime="text/markdown",
        )
        st.markdown(clean_md)
