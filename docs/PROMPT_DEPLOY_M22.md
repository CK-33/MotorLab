# Prompt de Deploy Local — Modulo 22 (Transitorio Eletromagnetico dq de 5a Ordem)

Execute o deploy local do **Modulo 22** a partir de `./motorlab_modulo22.zip` na raiz do repositorio MotorLab (branch `main`, base `7dab25d`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `7dab25d`).
2. Extraia `./motorlab_modulo22.zip` para `$env:TEMP\m22_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M22.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/dynamics/dq_transient.py`
   - `tests/test_dq_transient.py`
   - `docs/decisoes/022_gemini_transitorio_dq_m22.md`
   - `docs/PROMPT_DEPLOY_M22.md`
   - `docs/Mini_Relatorio_Cientifico_M22_MotorLab_v3.pdf`
   - `MANIFEST_M22.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M22).
3. `.\.venv\Scripts\pytest.exe -q tests/test_dq_transient.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `283` testes coletados = `280 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m22_extract`.
2. Mantenha `motorlab_modulo22.zip` fora do commit.
3. Faca commit local: `feat(dynamics): add 5th-order stationary dq transient and Y-D dead-time model (M22)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
