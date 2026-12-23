# Prompt de Deploy Local — Modulo 24 (Acionamento Escalar V/f)

Execute o deploy local do **Modulo 24** a partir de `./motorlab_modulo24.zip` na raiz do repositorio MotorLab (branch `main`, base `0096a11`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `0096a11`).
2. Extraia `./motorlab_modulo24.zip` para `$env:TEMP\m24_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M24.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/machines/induction/vf_drive.py`
   - `tests/test_vf_drive.py`
   - `docs/decisoes/024_gemini_acionamento_vf_m24.md`
   - `docs/PROMPT_DEPLOY_M24.md`
   - `docs/Mini_Relatorio_Cientifico_M24_MotorLab_v3.pdf`
   - `MANIFEST_M24.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M24).
3. `.\.venv\Scripts\pytest.exe -q tests/test_vf_drive.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `289` testes coletados = `286 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m24_extract`.
2. Mantenha `motorlab_modulo24.zip` fora do commit.
3. Faca commit local: `feat(induction): add scalar V/f drive and field-weakening envelope (M24)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
