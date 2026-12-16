"""MotorLab — ponto de entrada Streamlit (v1: motor de indução trifásico).

Executar na raiz do repositório:  streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

_APP_DIR = Path(__file__).resolve().parent
if str(_APP_DIR) not in sys.path:
    sys.path.insert(0, str(_APP_DIR))

st.set_page_config(layout="wide")

sim_page = st.Page(
    "app_pages/simulacao.py",
    title="MotorLab — Simulação",
    icon=":material/electric_bolt:",
    default=True,
    help="Simulador de regime permanente e partida do motor de indução trifásico.",
)
docs_page = st.Page(
    "app_pages/como_funcionamos.py",
    title="MotorLab — Como funcionamos?",
    icon=":material/menu_book:",
    url_path="como_funcionamos",
    help="Equações em LaTeX, hipóteses, limitações e referências auditáveis de código e testes.",
)

page = st.navigation([sim_page, docs_page], position="hidden")

if st.query_params.get("view") == "como_funcionamos":
    st.query_params.clear()
    st.switch_page(docs_page)

page.run()
