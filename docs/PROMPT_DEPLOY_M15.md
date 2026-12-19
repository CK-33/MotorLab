# Prompt de Deploy Local — Modulo 15 (UI Streamlit v2.0)

Execute o deploy local do **Modulo 15** a partir de `./motorlab_modulo15.zip` na raiz do repositorio (branch `main`, base `7029729`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `7029729`).
2. Extraia `./motorlab_modulo15.zip` para `$env:TEMP\m15_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M15.json` (`size_bytes` e `sha256`).
4. Copie os novos arquivos preservando o estado local pre-existente:
   - `.streamlit/config.toml`
   - `src/motorlab/ui/v2_panel.py`
   - `app/charts_v2.py`
   - `tests/test_ui_v2.py`
   - `docs/decisoes/014_gemini_ui_v2_streamlit_m15.md`
   - `docs/relatorio_m15_revisao_claude.md`
   - `docs/PROMPT_DEPLOY_M15.md`
   - `MANIFEST_M15.json`
   - Mescle `docs/STATUS.md` e `docs/previsoes.md` preservando historico local.

## 2. Integracao minima em `app/app_pages/simulacao.py`
Faça uma integracao cirurgica **sem alterar** o numero de abas (`len(at.tabs) == 5`), sem alterar os presets nem os subheaders testados em `test_ui_catalog.py`, e **sem tocar** nos 12 IDs de `src/motorlab/ui/explicacoes.py`:
1. Injete `st.markdown(v2_status_css(), unsafe_allow_html=True)` no topo da pagina.
2. Em `tab_params` (dentro de uma funcao decorada com `@st.fragment`), adicione um expander `"Dupla gaiola (v2 — 7c) e validacao cega (M14)"` com:
   - `st.radio("Modelo de rotor (exploratorio v2)", ROTOR_MODEL_OPTIONS)`
   - Cartao/tabela do `DEFAULT_M14_SNAPSHOT` (placar real `5/10` com badges `APROVADO` / `INSUFICIENTE`).
   - Aviso de subdeterminacao via `underdetermination_warning(curves)` quando aplicavel (ex.: `WEG_11407736`).
   - Tabela `build_blind_split_table(BlindSplit(test_curves=...))` separando treino vs teste cego.
   - Se o usuario selecionar `Dupla gaiola (v2 — 7c)` para um motor com dados de catalogo completos (`WEG_11407291`), rode `estimate_double_cage_7c` com `BlindSplit`, exiba `build_envelope_rows(fit)` e o grafico `plotly_double_cage_blind_overlay(...)` (comparando curva v1 se disponivel, curva v2 e pontos cegos com barras de erro).

## 3. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .` (corrija apenas formatacao nos arquivos do M15 se necessario).
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_ui_v2.py`
4. `.\.venv\Scripts\pytest.exe -q tests/test_ui.py tests/test_ui_catalog.py tests/test_explicacoes.py`
5. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
6. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `260` testes coletados = `256 + 4`).

## 4. Commit local e limpeza
1. Remova `$env:TEMP\m15_extract`.
2. Mantenha `motorlab_modulo15.zip` fora do commit.
3. Faça commit local: `feat(ui): add v2.0 Streamlit theme, blind validation panel, and Plotly overlay (M15)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
