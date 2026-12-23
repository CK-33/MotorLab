# Prompt de Deploy Local — Modulo 20 (Metodos de Partida Acoplados)

Execute o deploy local do **Modulo 20** a partir de `./motorlab_modulo20.zip` na raiz do repositorio MotorLab (branch `main`, base `0bd29d0`). **Nao execute `git push`.**

## 1. Integridade e copia
1. Confirme `git status` e `git log -n 3 --oneline` (base esperada: `0bd29d0`).
2. Extraia `./motorlab_modulo20.zip` para `$env:TEMP\m20_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M20.json` (`size_bytes` e `sha256`). Pare se houver divergencia.
4. Copie os novos arquivos:
   - `src/motorlab/dynamics/starting_methods.py`
   - `tests/test_starting_methods.py`
   - `docs/decisoes/020_gemini_metodos_partida_m20.md`
   - `docs/PROMPT_DEPLOY_M20.md`
   - `docs/Mini_Relatorio_Cientifico_M20_MotorLab_v3.pdf`
   - `MANIFEST_M20.json`

## 2. Verificacoes obrigatorias
1. `.\.venv\Scripts\ruff.exe check .`
2. `.\.venv\Scripts\ruff.exe format --check .` (se precisar, formate apenas os 2 `.py` do M20).
3. `.\.venv\Scripts\pytest.exe -q tests/test_starting_methods.py`
4. `.\.venv\Scripts\pytest.exe -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
5. `.\.venv\Scripts\pytest.exe -q --collect-only` (esperado: `277` testes coletados = `274 + 3`).

## 3. Commit local e limpeza
1. Remova `$env:TEMP\m20_extract`.
2. Mantenha `motorlab_modulo20.zip` fora do commit.
3. Faca commit local: `feat(dynamics): add DOL, star-delta, autotransformer, and soft-starter methods (M20)`.
4. Retorne resumo com hash do commit, saida de `ruff`, `pytest` e `git status --short --branch`.
