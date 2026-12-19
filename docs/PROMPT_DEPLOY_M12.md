# PROMPT DE DEPLOY — MÓDULO 12 (`CatalogCurves` & `BlindSplit`)

Você é um agente de IDE atuando no repositório **MotorLab** (branch `main`, HEAD esperado `ddc8217`, `[ahead 3]` de `origin/main`).

O pacote do Módulo 12 está na raiz do repositório em `./motorlab_modulo12.zip`.

## Regras Inegociáveis
1. **NÃO execute `git push`.**
2. **NÃO altere** código, testes, APIs ou tolerâncias da v1, M10 ou M11.
3. **NÃO modifique** os valores de `DEFAULT_ACCEPTANCE_V2` nem o split cego `BlindSplit`.
4. Preserve exatamente `core ← machines ← app`.

## Etapas
1. Confirme `git status`, `git log -n 4 --oneline` (base `ddc8217`) e a presença de `./motorlab_modulo12.zip`.
2. Extraia `./motorlab_modulo12.zip` em `$env:TEMP\m12_extract` e valide tamanho e SHA-256 de todos os arquivos contra `MANIFEST_M12.json` antes de copiar qualquer arquivo.
3. Arquivos do pacote:
   - Novos: `src/motorlab/validation/catalog_curves.py`, `tests/test_catalog_curves.py`, `docs/decisoes/011_gemini_curvas_catalogo_split_cego_m12.md`, `docs/relatorio_m12_revisao_claude.md`, `docs/PROMPT_DEPLOY_M12.md`, `MANIFEST_M12.json`.
   - Atualizados: `docs/STATUS.md` e `docs/previsoes.md` (faça diff prévio antes de aplicar, preservando histórico se houver ajustes locais).
4. Execute as verificações na `.venv` local:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (se apontar apenas formatação nos arquivos novos do M12, aplique `ruff format` somente neles e revalide).
   - `.\.venv\Scripts\python.exe -m pytest -q tests/test_catalog_curves.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --collect-only` (esperado: 248 testes coletados = 225 + 23).
5. Se tudo passar, faça commit semântico local (**sem `git push`**, mantendo `motorlab_modulo12.zip` fora do commit):
   `git commit -m "feat(validation): add CatalogCurves, BlindSplit, and v2 acceptance thresholds (M12)"`
6. Remova `$env:TEMP\m12_extract` e reporte: saída resumida de `ruff`, contagem final de `pytest`, `git status` e hash do novo commit.
