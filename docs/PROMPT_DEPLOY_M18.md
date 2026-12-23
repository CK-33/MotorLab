# Prompt de Deploy Local — Modulo 18 (Barra Profunda Continua e Incerteza SVD)

Execute o deploy local do **Modulo 18** a partir de `./motorlab_modulo18.zip` na raiz do repositorio MotorLab (branch `main`, base `68eaed5`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `68eaed5`).
2. Extraia `./motorlab_modulo18.zip` para `$env:TEMP\m18_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M18.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/deep_bar.py`
   - `src/motorlab/machines/induction/estimation/uncertainty_v3.py`
   - `tests/test_deep_bar_and_uncertainty_v3.py`
   - `docs/decisoes/018_gemini_barra_profunda_incerteza_svd_m18.md`
   - `docs/PROMPT_DEPLOY_M18.md`
   - `docs/Mini_Relatorio_Cientifico_M18_MotorLab_v3.pdf`
   - `MANIFEST_M18.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 3 `.py` do M18).
3. `.\.venv\Scripts\pytest.exe -q tests/test_deep_bar_and_uncertainty_v3.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `271` testes coletados = `267 + 4`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m18_extract`.
2. Mantenha `motorlab_modulo18.zip` fora do commit.
3. Faca commit local: `feat(induction): add continuous deep-bar rotor model and SVD Jacobian uncertainty (M18)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
