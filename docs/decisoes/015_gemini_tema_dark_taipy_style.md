# ADR 015 — Tema Dark Minimalista no Streamlit (Estilo Taipy) e Correcao de Eixo em `charts_v2.py`

- **Author:** Gemini
- **Date:** 2026-12-22
- **Status:** Proposed (local deploy pending)
- **Context:** O usuario quer uma GUI escura e minimalista inspirada no Taipy sem fazer reforma pesada nem quebrar o `.venv` (Python `3.13.0`). Como `taipy 4.1.1` exige `Python <3.13` e trocaria o paradigma de script para Flask + Socket.IO, a migracao foi descartada para a v2.0.
- **Decision:** Aplicar apenas ajuste visual em `.streamlit/config.toml`, `v2_status_css()` (`src/motorlab/ui/v2_panel.py`) e `app/charts_v2.py`, mantendo `simulacao.py`, `como_funcionamos.py`, os 12 IDs de `explicacoes.py` e todas as assercoes de `test_ui_v2.py` (`#0F766E`, `#B45309`, `.ml-v2-card`) intactos. Aproveitou-se para corrigir `n_pts = 1.0 - s_pts` em `curves.torque_arrays()`.
- **Rejected Alternatives:** Migracao para Taipy (incompativel com Python 3.13 e reescrita alta).
- **Impact:** Zero mudanca de modelo fisico, contratos ou testes.
- **Verification:** `ruff check .`, `ruff format --check .`, `pytest -q tests/test_ui_v2.py`, `pytest -q --collect-only` (`260`).
- **Next:** Aplicar no repo local e avaliar se vale adicionar gauges via `plotly_kpi_gauge()` no topo de `simulacao.py`.
- **Open uncertainties:** Conferir contraste visual dos graficos de `app/charts.py` no tema dark apos abrir no navegador (opcional ajustar `template="plotly_dark"` lá depois).
