# Prompt de Deploy Local — Modulo 16 (Diagnostico Multimodal, Unicidade e P_rot)

Execute o deploy local do **Modulo 16** a partir de `./motorlab_modulo16.zip` na raiz do repositorio MotorLab (branch `main`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline`.
2. Extraia `./motorlab_modulo16.zip` para `$env:TEMP\m16_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M16.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/estimation/diagnostics_v3.py`
   - `tests/test_diagnostics_v3.py`
   - `docs/decisoes/016_gemini_diagnostico_multimodal_prot_m16.md`
   - `docs/PROMPT_DEPLOY_M16.md`
   - `docs/Mini_Relatorio_Cientifico_M16_MotorLab_v3.pdf`
   - `MANIFEST_M16.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .`
3. `.\.venv\Scripts\pytest.exe -q tests/test_diagnostics_v3.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `264` testes coletados = `260 + 4`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m16_extract`.
2. Mantenha `motorlab_modulo16.zip` fora do commit.
3. Faca commit local: `feat(estimation): add multimodal peak diagnostics, uniqueness status, and P_rot helper (M16)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
