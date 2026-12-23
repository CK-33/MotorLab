# Prompt de Deploy Local — Modulo 17 (Estimador 7d: P_rot, Carga Parcial e Ancora C_min)

Execute o deploy local do **Modulo 17** a partir de `./motorlab_modulo17.zip` na raiz do repositorio MotorLab (branch `main`, base `51f88cc`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `51f88cc`).
2. Extraia `./motorlab_modulo17.zip` para `$env:TEMP\m17_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M17.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/estimation/double_cage_7d.py`
   - `tests/test_double_cage_7d.py`
   - `docs/decisoes/017_gemini_estimador_7d_m17.md`
   - `docs/PROMPT_DEPLOY_M17.md`
   - `docs/Mini_Relatorio_Cientifico_M17_MotorLab_v3.pdf`
   - `MANIFEST_M17.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M17).
3. `.\.venv\Scripts\pytest.exe -q tests/test_double_cage_7d.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `267` testes coletados = `264 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m17_extract`.
2. Mantenha `motorlab_modulo17.zip` fora do commit.
3. Faca commit local: `feat(estimation): add double_cage_7d with P_rot, partial loads, and optional valley anchor (M17)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
