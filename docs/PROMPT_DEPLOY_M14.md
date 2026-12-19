# PROMPT DE DEPLOY — MÓDULO 14 (`scripts/validacao.py`)

Você é um agente de IDE atuando no repositório **MotorLab** (branch `main`, HEAD esperado `c6def02`, `[ahead 1]` de `origin/main`).

O pacote do Módulo 14 está na raiz do repositório em `./motorlab_modulo14.zip`.

## Regras Inegociáveis
1. **NÃO execute `git push`.**
2. **NÃO altere** código, testes, APIs ou tolerâncias da v1, M10, M11, M12 ou M13.
3. **NÃO flexibilize** `DEFAULT_ACCEPTANCE_V2` nem o split cego `BlindSplit`.
4. Se algum critério sair como **`INSUFICIENTE`** em `docs/relatorio_validacao.md`, mantenha-o exatamente como está — isso é resultado científico esperado e honesto.

## Etapas
1. Confirme `git status`, `git log -n 4 --oneline` (base `c6def02`) e a presença de `./motorlab_modulo14.zip`.
2. Extraia `./motorlab_modulo14.zip` em `$env:TEMP\m14_extract` e valide tamanho e SHA-256 de todos os arquivos contra `MANIFEST_M14.json` antes de copiar qualquer arquivo.
3. Arquivos do pacote:
   - Novos: `scripts/validacao.py`, `tests/test_validation_v2.py`, `docs/decisoes/013_gemini_validacao_cega_v1_v2_m14.md`, `docs/relatorio_m14_revisao_claude.md`, `docs/PROMPT_DEPLOY_M14.md`, `MANIFEST_M14.json`.
   - Atualizados: `docs/STATUS.md` e `docs/previsoes.md` (faça diff prévio preservando ajustes locais).
4. Execute `.\.venv\Scripts\python.exe scripts/validacao.py` para gerar **`docs/relatorio_validacao.md`** com os números exatos da v1 e da v2 no repositório local.
5. Execute as verificações na `.venv` local:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (se apontar formatação apenas em `scripts/validacao.py` ou `tests/test_validation_v2.py`, formate somente eles e revalide).
   - `.\.venv\Scripts\python.exe -m pytest -q tests/test_validation_v2.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --collect-only` (esperado: 256 testes coletados = 253 + 3).
6. Se `ruff` e `pytest` passarem, faça commit semântico local (**sem `git push`**, mantendo `motorlab_modulo14.zip` fora do commit, incluindo o `docs/relatorio_validacao.md` gerado):
   `git commit -m "feat(validation): add blind v1 vs v2 validation script and report (M14)"`
7. Remova `$env:TEMP\m14_extract` e reporte: tabela de vereditos gerada em `docs/relatorio_validacao.md`, saída resumida de `ruff`, contagem final de `pytest`, `git status` e hash do novo commit.
