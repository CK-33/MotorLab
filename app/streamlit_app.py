"""MotorLab — interface Streamlit (v1: motor de indução trifásico).

Executar na raiz do repositório:  streamlit run app/streamlit_app.py
"""

import streamlit as st

from motorlab.core.operating import analyze_load
from motorlab.core.provenance import ProcedureRecord
from motorlab.machines.induction.estimation.from_tests import (
    LockedRotorData,
    NoLoadData,
    estimate_from_tests,
    stator_resistance_from_dc,
)
from motorlab.machines.induction.losses import LossAssumptions, balance_at_speed
from motorlab.machines.induction.operating_point import operate_at_speed
from motorlab.machines.induction.params import InductionMotor, Supply
from motorlab.machines.induction.regions import Region
from motorlab.machines.induction.starting import simulate_start
from motorlab.machines.induction.torque_speed import sync_omega, torque_of_speed
from motorlab.report.plots import (
    plot_efficiency_power_factor,
    plot_start,
    plot_torque_speed,
)
from motorlab.report.report import Limits, build_report
from motorlab.ui.model import (
    LOAD_KINDS,
    MD1_DEFAULTS,
    ORIGIN_CHOICES,
    PARAMETER_LABELS,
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

st.set_page_config(page_title="MotorLab", layout="wide")
st.title("MotorLab — motor de indução trifásico")
st.caption(
    "Modelo de regime permanente com parâmetros constantes (v1): sem efeito pelicular nem "
    "saturação. Perdas de ferro, atrito e suplementares são assumidas."
)

# ----------------------------------------------------------------------------- barra lateral
with st.sidebar:
    st.header("Motor e alimentação")
    poles = st.selectbox("Número de polos", [2, 4, 6, 8], index=1)
    v_line = st.number_input(
        "Tensão de linha (V)", min_value=50.0, max_value=15000.0, value=380.0, step=10.0
    )
    frequency = st.selectbox("Frequência (Hz)", [50.0, 60.0], index=1)

    st.header("Parâmetros do circuito")
    source = st.radio(
        "Como obter os parâmetros", ["Digitar valores", "Calcular a partir de ensaios"]
    )
    quantities = {}
    if source == "Digitar valores":
        st.caption("Valores iniciais: motor didático MD-1 (hipotético, da apostila).")
        values, origins = {}, {}
        for name, label in PARAMETER_LABELS.items():
            values[name] = st.number_input(
                label + " [Ω]",
                min_value=0.0001,
                value=MD1_DEFAULTS[name],
                step=0.05,
                format="%.4f",
                key=f"val_{name}",
            )
        with st.expander("Origem de cada parâmetro"):
            st.caption("Diga de onde vem cada valor. Sem informação, fica como assumida.")
            for name, label in PARAMETER_LABELS.items():
                origins[name] = st.selectbox(label, list(ORIGIN_CHOICES), key=f"org_{name}")
        quantities = manual_quantities(values, origins)
    else:
        with st.expander("Registro dos ensaios", expanded=True):
            method = st.text_input("Método", "IEEE Std 112, método B")
            standard = st.text_input("Norma", "IEEE Std 112")
            edition = st.text_input("Edição da norma", "não informada")
            t_ref = st.number_input("Temperatura de referência (°C)", value=75.0)
            f_ref = st.number_input("Frequência nominal (Hz)", value=float(frequency))
        with st.expander("Ensaio de resistência CC", expanded=True):
            r_term = st.number_input(
                "Resistência entre bornes (Ω)",
                min_value=0.0001,
                value=1.0,
                format="%.4f",
            )
            conn = st.selectbox("Ligação", ["Y", "D"])
            t_meas = st.number_input("Temperatura da medida (°C)", value=75.0)
        with st.expander("Ensaio a vazio", expanded=True):
            nl_v = st.number_input("Tensão de linha (V) ", min_value=1.0, value=380.0)
            nl_i = st.number_input("Corrente (A) ", min_value=0.01, value=7.14, format="%.3f")
            nl_p = st.number_input("Potência trifásica (W) ", min_value=0.01, value=76.0)
        with st.expander("Ensaio de rotor bloqueado", expanded=True):
            lr_v = st.number_input("Tensão de linha (V)  ", min_value=1.0, value=69.3)
            lr_i = st.number_input("Corrente (A)  ", min_value=0.01, value=17.19, format="%.3f")
            lr_p = st.number_input("Potência trifásica (W)  ", min_value=0.01, value=771.0)
            lr_f = st.number_input("Frequência do ensaio (Hz)", min_value=1.0, value=float(f_ref))
        frac = st.slider("X1/(X1+X'2) — regra empírica (assumida)", 0.2, 0.8, 0.5, 0.01)
        try:
            dc_record = ProcedureRecord(method, standard, edition, t_ref, f_ref)
            r1_q = stator_resistance_from_dc(r_term, conn, dc_record, t_meas)
            lr_record = ProcedureRecord(method, standard, edition, t_ref, lr_f)
            est = estimate_from_tests(
                r1_q,
                NoLoadData(
                    nl_v,
                    nl_i,
                    nl_p,
                    ProcedureRecord(method, standard, edition, t_ref, f_ref),
                ),
                LockedRotorData(lr_v, lr_i, lr_p, lr_record),
                rated_frequency=f_ref,
                stator_reactance_fraction=frac,
            )
            quantities = est.quantities
        except ValueError as err:
            st.error(f"Ensaios inconsistentes: {err}")
            st.stop()

    st.header("Perdas assumidas")
    st.caption("Valores do exemplo da apostila (MD-1). Ajuste ao seu motor.")
    iron = st.number_input("Ferro (W)", min_value=0.0, value=150.0, step=10.0)
    fw = st.number_input("Atrito e ventilação (W)", min_value=0.0, value=100.0, step=10.0)
    stray = st.number_input(
        "Suplementares (% de Pconv)", min_value=0.0, max_value=5.0, value=0.5, step=0.1
    )
    rated_kw = st.number_input(
        "Potência nominal de referência (kW)", min_value=0.0, value=8.5, step=0.5
    )

try:
    params = circuit_parameters(quantities)
    motor = InductionMotor(params, int(poles))
    supply = Supply(float(v_line), float(frequency))
    loss = LossAssumptions(float(iron), float(fw), float(stray) / 100.0)
except ValueError as err:
    st.error(f"Dados inválidos: {err}")
    st.stop()

ns = motor.sync_speed_rpm(supply)

with st.sidebar:
    st.header("Condição de operação")
    speed = st.slider(
        "Velocidade do eixo (rpm)",
        min_value=int(-0.5 * ns),
        max_value=int(1.5 * ns),
        value=round(0.97 * ns),
        step=1,
    )

    st.header("Carga e partida")
    kind = st.selectbox("Carga", LOAD_KINDS, index=2)
    kw = {}
    if kind != LOAD_KINDS[0]:
        if kind == LOAD_KINDS[4]:
            kw["power"] = st.number_input("Potência (W)", min_value=1.0, value=5000.0, step=100.0)
            kw["speed_min_rpm"] = st.number_input(
                "Velocidade mínima da faixa (rpm)", min_value=1.0, value=700.0
            )
        else:
            kw["torque"] = st.number_input(
                "Torque nominal da carga (N·m)", min_value=0.0, value=44.0, step=1.0
            )
            kw["speed_rpm"] = st.number_input(
                "Velocidade nominal da carga (rpm)",
                min_value=1.0,
                value=1750.0,
                step=10.0,
            )
            if kind == LOAD_KINDS[3]:
                kw["torque_static"] = st.number_input(
                    "Torque estático (N·m)", min_value=0.0, value=10.0
                )
    inertia = st.number_input(
        "Inércia total no eixo (kg·m²)",
        min_value=0.001,
        value=0.5,
        step=0.1,
        format="%.3f",
    )
    start_kind = st.selectbox("Método de partida", START_KINDS)
    start_kw = {}
    if start_kind == START_KINDS[1]:
        start_kw["switch_rpm"] = st.number_input(
            "Comutar para triângulo em (rpm)",
            min_value=1.0,
            value=float(round(0.78 * ns)),
        )
    elif start_kind == START_KINDS[2]:
        start_kw["k"] = st.slider("Tensão inicial k (fração da nominal)", 0.2, 1.0, 0.7, 0.01)
        start_kw["ramp_time"] = st.number_input(
            "Tempo de rampa (s, 0 = tensão constante)", min_value=0.0, value=0.0
        )

    st.header("Critérios (opcionais)")
    use_limits = st.checkbox("Definir limites para o relatório")
    limits = Limits(rated_output=rated_kw * 1e3 if rated_kw > 0 else None)
    if use_limits:
        t_lim = st.number_input("Tempo máximo de partida (s)", min_value=0.1, value=3.0)
        i_lim = st.number_input("Corrente máxima de partida (A)", min_value=1.0, value=100.0)
        limits = Limits(limits.rated_output, t_lim, i_lim)

load = build_load(kind, **kw)
method = build_start_method(start_kind, **start_kw)

# ----------------------------------------------------------------------------- abas
tab_op, tab_curves, tab_start, tab_params, tab_report = st.tabs(
    ["Ponto de operação", "Curvas", "Carga e partida", "Parâmetros", "Relatório"]
)

with tab_op:
    op = operate_at_speed(motor, supply, float(speed))
    bal = balance_at_speed(motor, supply, loss, float(speed))
    if op.region is Region.MOTOR:
        st.success(op.verdict())
    elif op.region is Region.BRAKING:
        st.warning(op.verdict())
    else:
        st.info(op.verdict())
    c = st.columns(4)
    c[0].metric("Velocidade síncrona", fmt(op.sync_speed_rpm, 0, " rpm"))
    c[1].metric("Escorregamento", fmt(op.slip * 100, 2, " %"))
    c[2].metric("Frequência do rotor", fmt(op.rotor_frequency, 2, " Hz"))
    c[3].metric("Região", op.region.value)
    c = st.columns(4)
    c[0].metric("Torque eletromagnético", fmt(bal.torque_em, 1, " N·m"))
    c[1].metric("Torque de eixo", fmt(bal.torque_shaft, 1, " N·m"))
    c[2].metric("Potência de entrada", fmt(bal.p_in / 1e3, 2, " kW"))
    c[3].metric("Potência no eixo", fmt(bal.p_out / 1e3, 2, " kW"))
    c = st.columns(4)
    c[0].metric("Rendimento", fmt(bal.efficiency * 100, 1, " %"))
    c[1].metric("Fator de potência", fmt(bal.power_factor, 3))
    c[2].metric("Corrente de linha", fmt(bal.line_current_abs, 1, " A"))
    c[3].metric("Corrente nos enrolamentos", fmt(bal.stator_current_abs, 1, " A"))
    st.pyplot(plot_torque_speed(motor, supply, speed_rpm=float(speed), load=load))
    st.subheader("Perdas")
    st.dataframe(
        [
            {
                "Perda": n,
                "Potência (W)": round(w, 1),
                "% da entrada": round(p, 2),
                "Origem": o,
            }
            for n, w, p, o in bal.breakdown()
        ],
        hide_index=True,
    )

with tab_curves:
    st.pyplot(plot_torque_speed(motor, supply, load=load))
    if rated_kw > 0:
        try:
            st.pyplot(plot_efficiency_power_factor(motor, supply, loss, rated_kw * 1e3))
        except ValueError as err:
            st.warning(f"Curva de carga parcial indisponível: {err}")
    else:
        st.info(
            "Informe a potência nominal de referência para ver rendimento e "
            "fator de potência × carga."
        )

with tab_start:
    if load is None:
        st.info("Escolha uma carga na barra lateral para analisar o ponto de operação e a partida.")
    else:
        analysis = analyze_load(torque_of_speed(motor, supply), load, sync_omega(motor, supply))
        (st.success if analysis.starts else st.error)(analysis.verdict())
        result = simulate_start(motor, supply, load, float(inertia), method, t_max=20.0)
        (st.success if result.reached else st.error)(result.verdict())
        st.pyplot(plot_start(result))
        st.subheader("Métodos de partida: corrente e torque com o rotor parado")
        st.dataframe(comparison_table(motor, supply, start_kw.get("k", 0.7)), hide_index=True)
        st.caption(
            "Corrente e torque pelo modelo quase estático; o pico real de "
            "comutação Y→Δ exige o modelo dq (v3)."
        )

with tab_params:
    st.subheader("Circuito equivalente")
    st.dataframe(parameter_table(quantities), hide_index=True)
    st.subheader("Equivalente de Thévenin e partida")
    summary = thevenin_summary(motor, supply)
    cols = st.columns(4)
    for i, (name, value) in enumerate(summary.items()):
        cols[i % 4].metric(name, fmt(value, 3 if abs(value) < 10 else 1))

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
        text = report.to_markdown()
        st.markdown(text)
        st.download_button(
            "Baixar relatório (.md)",
            text,
            file_name="relatorio_motorlab.md",
            mime="text/markdown",
        )
