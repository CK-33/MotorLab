# Prompt de Deploy Local — Modulo 25 (Saturacao Magnetica Xm(Im))

Execute o deploy local do **Modulo 25** a partir de `./motorlab_modulo25.zip` na raiz do repositorio MotorLab (branch `main`, base `09b1b4e`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `09b1b4e`).
2. Extraia `./motorlab_modulo25.zip` para `$env:TEMP\m25_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M25.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/saturation.py`
   - `tests/test_saturation.py`
   - `docs/decisoes/025_gemini_saturacao_xm_m25.md`
   - `docs/PROMPT_DEPLOY_M25.md`
   - `docs/Mini_Relatorio_Cientifico_M25_MotorLab_v3.pdf`
   - `MANIFEST_M25.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M25).
3. `.\.venv\Scripts\pytest.exe -q tests/test_saturation.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `292` testes coletados = `289 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m25_extract`.
2. Mantenha `motorlab_modulo25.zip` fora do commit.
3. Faca commit local: `feat(induction): add optional nonlinear Xm(Im) magnetic saturation solver (M25)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
