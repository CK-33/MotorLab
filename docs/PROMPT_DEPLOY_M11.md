# PROMPT DE DEPLOY — MÓDULO 11 (`DoubleCage`)

Você é um agente de IDE atuando no repositório **MotorLab** (branch `main`, HEAD esperado `d953c1d`, `[ahead 2]` de `origin/main`).

## Regras Inegociáveis
1. **NÃO execute `git push`.**
2. **NÃO altere** testes, APIs ou tolerâncias da v1 nem do M10 (`SingleCage`).
3. **NÃO enfraqueça** critérios de validação ou metas numéricas.
4. Preserve exatamente `core ← machines ← app`.

## Etapas
1. Confirme `git status` e `git log -n 3 --oneline` (confirme que `main` parte de `d953c1d`).
2. Antes de sobrescrever qualquer arquivo, faça `diff` dos arquivos do pacote M11 contra os do repositório:
   - `src/motorlab/machines/induction/rotor.py` (deve **apenas adicionar** `DoubleCage`, mantendo `RotorModel` e `SingleCage` intactos).
   - `src/motorlab/machines/induction/__init__.py` (verifique se `starting_torque` de `thevenin` já tinha alias; faça um diff mínimo apenas adicionando `DoubleCage` em import e `__all__`).
   - Novos: `tests/test_rotor_double_cage.py`, `docs/decisoes/010_gemini_dupla_gaiola_m11.md`, `docs/relatorio_m11_revisao_claude.md`, `docs/PROMPT_DEPLOY_M11.md`, `MANIFEST_M11.json`.
   - Atualizados: `docs/STATUS.md` e `docs/previsoes.md`.
3. Execute as verificações na `.venv` local:
   - `.\.venv\Scripts\ruff.exe check .`
   - `.\.venv\Scripts\ruff.exe format --check .` (se apontar apenas formatação nos arquivos novos do M11, aplique `ruff format` somente neles e revalide).
   - `.\.venv\Scripts\python.exe -m pytest -q tests/test_rotor_double_cage.py tests/test_rotor_single_cage.py`
   - `.\.venv\Scripts\python.exe -m pytest -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py`
   - Opcional (antes do commit): `.\.venv\Scripts\python.exe -m pytest -q --collect-only` (esperado: 225 testes coletados = 203 + 22).
4. Verifique em um smoke test rápido que `DoubleCage` funciona integrado a `InductionCircuitParams`, `solve_operating_point`, `verify_power_balance` e `torque_speed_curve` sem modificar esses módulos.
5. Se tudo passar, faça commit semântico local (**sem `git push`**):
   `git commit -m "feat(induction): add DoubleCage rotor admittance model with symmetry breaking (M11)"`
6. Reporte no chat: saída resumida de `ruff`, contagem final de `pytest`, `git status` e hash do novo commit.
