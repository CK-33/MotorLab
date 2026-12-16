"""Página dedicada "Como funcionamos?": equações, hipóteses, limitações e auditoria."""

from __future__ import annotations

import streamlit as st

from motorlab.ui.explicacoes import SECTIONS

with st.sidebar:
    st.header("Índice das seções")
    st.markdown("\n".join(f"- [{section.title}](#{section.id})" for section in SECTIONS))
    st.divider()
    st.page_link(
        "app_pages/simulacao.py",
        label="Voltar ao simulador",
        icon=":material/arrow_back:",
        width="stretch",
    )

with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
    st.title("Como funcionamos?", width="content")
    st.page_link(
        "app_pages/simulacao.py",
        label="Voltar ao simulador",
        icon=":material/arrow_back:",
    )

st.caption(
    "Documentação científica auditável do MotorLab (v1): equações, hipóteses, limitações, "
    "referências de código e testes que as protegem."
)

with st.expander("Índice rápido (12 seções)", icon=":material/toc:"):
    st.markdown(" · ".join(f"[{section.title}](#{section.id})" for section in SECTIONS))

for section in SECTIONS:
    st.header(section.title, anchor=section.id, divider="gray")
    st.markdown(section.intro)

    for eq in section.equations:
        st.markdown(f"**{eq.label}**")
        st.latex(eq.latex)
        if eq.note:
            st.caption(eq.note)

    with st.expander("Rastreabilidade, hipóteses e limites", icon=":material/verified:"):
        col_meta, col_refs = st.columns(2)
        with col_meta:
            if section.assumptions:
                st.markdown("**Hipóteses**")
                st.markdown("\n".join(f"- {item}" for item in section.assumptions))
            if section.limitations:
                st.markdown("**Limitações**")
                st.markdown("\n".join(f"- {item}" for item in section.limitations))
            if section.source:
                st.markdown("**Fonte**")
                st.markdown(section.source)
        with col_refs:
            if section.code:
                st.markdown("**Código**")
                st.markdown("\n".join(f"- `{ref}`" for ref in section.code))
            if section.tests:
                st.markdown("**Testes que protegem**")
                st.markdown("\n".join(f"- `{ref}`" for ref in section.tests))
