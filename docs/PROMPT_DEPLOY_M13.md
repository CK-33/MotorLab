# PROMPT DE DEPLOY — MÓDULO 13 (`double_cage_7c.py`)

Você é um agente de IDE atuando no repositório **MotorLab** (branch `main`, HEAD esperado `98691bd`, `[ahead 2]` de `origin/main`).

O pacote do Módulo 13 está na raiz do repositório em `./motorlab_modulo13.zip`.

## Regras Inegociáveis
1. **NÃO execute `git push`.**
2. **NÃO altere** código, testes, APIs ou tolerâncias da v1, M10, M11 ou M12 (incluindo `refine.py`, `rotor.py` e `catalog_curves.py`).
3. **NÃO flexibilize** `DEFAULT_ACCEPTANCE_V2`, `BlindSplit` ou os defaults aprovados da ADR `012`.
4. Preserve exatamente `core ← machines ← app`.

## Etapas
1. Confirme `git status`, `git log -n 4 --oneline` (base `98691bd`) e a presença de `./motorlab_modulo13.zip`.
2. Extraia `./motorlab_modulo13.zip` em `$env:TEMP\m13_extract` e valide tamanho e SHA-256 de todos os arquivos contra `MANIFEST_M13.json` antes de copiar qualquer arquivo.
3. Arquivos do pacote:
   - Novos: `src/motorlab/machines/induction/estimation/double_cage_7c.py`, `tests/test_double_cage_7c.py`, `docs/decisoes/012_gemini_estimador_7c_dupla_gaiola_m13.md`, `docs/relatorio_m13_revisao_claude.md`, `docs/PROMPT_DEPLOY_M13.md`, `MANIFEST_M13.json`.
   - Atualizados: `docs/STATUS.md` e `docs/previsoes.md` (faça diff prévio preservando eventuais ajustes locais).
4. Execute as verificações na `.venv` local:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (se apontar apenas formatação nos arquivos novos do M13, aplique `ruff format` somente neles e revalide).
   - `.\.venv\Scripts\python.exe -m pytest -q tests/test_double_cage_7c.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --collect-only` (esperado: 253 testes coletados = 248 + 5).
5. Rode um smoke test rápido em Python confirmando compatibilidade entre `DoubleCageFitResult.rotor` e `circuit.solve_operating_point` + `circuit.verify_power_balance` sem modificar `circuit.py`.
6. Se tudo passar, faça commit semântico local (**sem `git push`**, mantendo `motorlab_modulo13.zip` fora do commit):
   `git commit -m "feat(estimation): add DoubleCage 7c estimator with soft-L1 and uncertainty bands (M13)"`
7. Remova `$env:TEMP\m13_extract` e reporte: saída resumida de `ruff`, contagem final de `pytest`, resultado do smoke test, `git status` e hash do novo commit.
