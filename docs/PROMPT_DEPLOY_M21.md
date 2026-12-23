# Prompt de Deploy Local — Modulo 21 (Envelope Termico e Exportacao EngCalc 1.4)

Execute o deploy local do **Modulo 21** a partir de `./motorlab_modulo21.zip` na raiz do repositorio MotorLab (branch `main`, base `75dec3c`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `75dec3c`).
2. Extraia `./motorlab_modulo21.zip` para `$env:TEMP\m21_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M21.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/dynamics/thermal_envelope.py`
   - `tests/test_thermal_envelope.py`
   - `docs/decisoes/021_gemini_envelope_termico_m21.md`
   - `docs/PROMPT_DEPLOY_M21.md`
   - `docs/Mini_Relatorio_Cientifico_M21_MotorLab_v3.pdf`
   - `MANIFEST_M21.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M21).
3. `.\.venv\Scripts\pytest.exe -q tests/test_thermal_envelope.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `280` testes coletados = `277 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m21_extract`.
2. Mantenha `motorlab_modulo21.zip` fora do commit.
3. Faca commit local: `feat(dynamics): add I2t thermal envelope and EngCalc protection export (M21)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
