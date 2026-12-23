# Prompt de Deploy Local — Modulo 19 (Dinamica Eletromecanica Acoplada a Rede)

Execute o deploy local do **Modulo 19** a partir de `./motorlab_modulo19.zip` na raiz do repositorio MotorLab (branch `main`, base `0d21db4`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `0d21db4`).
2. Extraia `./motorlab_modulo19.zip` para `$env:TEMP\m19_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M19.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/dynamics/__init__.py`
   - `src/motorlab/dynamics/electromechanical.py`
   - `tests/test_electromechanical.py`
   - `docs/decisoes/019_gemini_dinamica_eletromecanica_m19.md`
   - `docs/PROMPT_DEPLOY_M19.md`
   - `docs/Mini_Relatorio_Cientifico_M19_MotorLab_v3.pdf`
   - `MANIFEST_M19.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 3 `.py` do M19).
3. `.\.venv\Scripts\pytest.exe -q tests/test_electromechanical.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `274` testes coletados = `271 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m19_extract`.
2. Mantenha `motorlab_modulo19.zip` fora do commit.
3. Faca commit local: `feat(dynamics): add feeder-coupled electromechanical starting simulation (M19)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
