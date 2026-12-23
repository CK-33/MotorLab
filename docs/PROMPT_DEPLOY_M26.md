# Prompt de Deploy Local — Modulo 26 (Contrato DTO EngCalc v1)

Execute o deploy local do **Modulo 26** a partir de `./motorlab_modulo26.zip` na raiz do repositorio MotorLab (branch `main`, base `d41550c`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `d41550c`).
2. Extraia `./motorlab_modulo26.zip` para `$env:TEMP\m26_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M26.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/integration/__init__.py`
   - `src/motorlab/integration/engcalc_contract.py`
   - `tests/test_engcalc_contract.py`
   - `docs/decisoes/026_gemini_contrato_engcalc_m26.md`
   - `docs/PROMPT_DEPLOY_M26.md`
   - `docs/Mini_Relatorio_Cientifico_M26_MotorLab_v3.pdf`
   - `MANIFEST_M26.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 3 `.py` do M26).
3. `.\.venv\Scripts\pytest.exe -q tests/test_engcalc_contract.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `294` testes coletados = `292 + 2`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m26_extract`.
2. Mantenha `motorlab_modulo26.zip` fora do commit.
3. Faca commit local: `feat(integration): add SI DTO handoff contract for EngCalc v1 (M26)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
