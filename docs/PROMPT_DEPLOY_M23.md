# Prompt de Deploy Local — Modulo 23 (Acoplamento Termico R(T))

Execute o deploy local do **Modulo 23** a partir de `./motorlab_modulo23.zip` na raiz do repositorio MotorLab (branch `main`, apos commitar o M22). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (confirme que o commit do M22 esta presente).
2. Extraia `./motorlab_modulo23.zip` para `$env:TEMP\m23_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M23.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/thermal_resistance.py`
   - `tests/test_thermal_resistance.py`
   - `docs/decisoes/023_gemini_acoplamento_termico_m23.md`
   - `docs/PROMPT_DEPLOY_M23.md`
   - `docs/Mini_Relatorio_Cientifico_M23_MotorLab_v3.pdf`
   - `MANIFEST_M23.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M23).
3. `.\.venv\Scripts\pytest.exe -q tests/test_thermal_resistance.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `286` testes coletados = `283 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m23_extract`.
2. Mantenha `motorlab_modulo23.zip` fora do commit.
3. Faca commit local: `feat(induction): add IEEE 112 R(T) thermal resistance coupling (M23)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
