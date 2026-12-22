# Prompt de Deploy Local — Tema Dark v2.0 (Visual-Only, estilo Taipy)

Execute o deploy local do pacote visual **`motorlab_tema_dark_v2.zip`** na raiz do repositório MotorLab (branch `main`, base **`aca3722`**). **Não execute `git push`.**

## 1. Integridade e cópia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `aca3722`).
2. Extraia `./motorlab_tema_dark_v2.zip` para `$env:TEMP\tema_dark_v2`.
3. Valide **todos** os arquivos listados em `MANIFEST_TEMA_DARK_V2.json` (`size_bytes` e `sha256`). Pare se houver divergência.
4. Copie os arquivos para o repositório (sobrescrevendo os 3 arquivos visuais e adicionando o ADR/prompt):
   - `.streamlit/config.toml`
   - `src/motorlab/ui/v2_panel.py`
   - `app/charts_v2.py`
   - `docs/decisoes/015_gemini_tema_dark_taipy_style.md`
   - `docs/PROMPT_DEPLOY_TEMA_DARK_V2.md`
   - `MANIFEST_TEMA_DARK_V2.json`

## 2. Verificações obrigatórias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas `src/motorlab/ui/v2_panel.py` e `app/charts_v2.py`).
3. `.\.venv\Scripts\pytest.exe -q tests/test_ui_v2.py`
4. `.\.venv\Scripts\pytest.exe -q tests/test_ui.py tests/test_ui_catalog.py tests/test_explicacoes.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `260` testes coletados).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\tema_dark_v2`.
2. Mantenha `motorlab_tema_dark_v2.zip` fora do commit.
3. Faça commit local: `style(ui): apply Taipy-inspired dark theme and fix torque_arrays axis (v2.0)`.
4. Retorne resumo com hash do commit, saída de `ruff`, `pytest` e `git status --short --branch`.
