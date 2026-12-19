# STATUS — MotorLab v2

- **Atualizado em:** 2026-12-18 (M11 integrado localmente)
- **Branch / HEAD base:** `main` em `d953c1d` (`[ahead 2]` de `origin/main` — **não** fazer `git push` sem confirmação)
- **Ambiente local auditado:** Python 3.13.0, NumPy 2.5.5, SciPy 1.18.1, Matplotlib 3.11.2, Plotly 7.2.0, Streamlit 1.68.0, Ruff 0.17.7, pytest 9.2.0

## Estado dos Módulos

- **M1–M9 (v1):** Concluídos (`3446fa2`, 186 testes coletados). Núcleo com parâmetros constantes (`CircuitParameters`, `InductionMotor`, `Supply`), balanço de perdas (`losses.py`), partida (`starting.py`), análise de carga (`core/operating.py`), estimadores de ensaios/catálogo (`from_tests.py`, `from_catalog.py`, `refine.py`), relatórios e UI Streamlit com seção `"Como funcionamos?"`.
- **M10 (`RotorModel` / `SingleCage`):** Integrado (`875e461` + `d953c1d`). 16 funções `test_*` em `tests/test_rotor_single_cage.py` (17 nós coletados; total 203). ADR 009 aceita.
- **M11 (`DoubleCage`):** Integrado e verificado localmente (`DoubleCage` adicionado em `src/motorlab/machines/induction/rotor.py` e reexportado em `src/motorlab/machines/induction/__init__.py`). 13 funções `test_*` (22 execuções parametrizadas) em `tests/test_rotor_double_cage.py` (total 225 testes coletados). ADR 010 proposta (`docs/decisoes/010_gemini_dupla_gaiola_m11.md`).
- **M12 (Curvas de catálogo + split cego):** Pendente (definir formato e motores adicionais).
- **M13 (Estimador 7c com soft-L1, prior em $X_1/X'_2$ e incerteza):** Pendente (requer ADR 011).
- **M14 (`scripts/validacao.py` → `docs/relatorio_validacao.md`, comparativo v1 × v2):** Pendente.
- **M15 (UI Streamlit: seletor de rotor, bandas, tabela treino/teste e `ui/explicacoes.py`):** Pendente.
- **M16–M18 (opcionais pós-v2.0):** M16 saturação $X_m(I_m)$ (v2.1); M17 operação $V/f$ (v2.2); M18 temperatura $R(T)$ (v2.3).

## Reconciliações e Preservação de API (v1 + M10 + M11)

- **Preservação da API v1 nos módulos compartilhados:** `losses.py`, `operating_point.py`, `starting.py`, `estimation/from_catalog.py`, `report/`, `validation/`, `ui/explicacoes.py`, `app/` e seus 186 testes utilizam `circuit.solve_point` (com `CircuitPoint`, `slip_from_speed`, `speed_from_slip`, `rotor_frequency`), `thevenin.{thevenin_equivalent,thevenin_torque,max_torque,starting_torque}` e `torque_speed.{sync_omega,torque_of_speed}`, mantidos em coexistência com as APIs v2 (`solve_operating_point`, `solve_sweep`, `solve_equivalent_circuit_v1`, `compute_thevenin`, `breakdown_torque`, etc.).
- **Integridade do M10 no M11:** `RotorModel` e `SingleCage` permanecem intactos em `src/motorlab/machines/induction/rotor.py`; apenas `_coerce_slip` e `DoubleCage` foram adicionados.
- **Contagem M10 esclarecida:** 16 funções `test_*` na AST / 17 nós coletados sobre a v1 (203 − 186 = 17).
- **Contagem M11:** 13 funções `test_*` / 22 nós coletados sobre v1+M10 (225 − 203 = 22).
- **Roadmap M14–M18** alinhado com o plano consolidado da v2.0 e versões da `.venv` alinhadas em `docs/previsoes.md`.

## Próxima Ação

1. Enviar `docs/relatorio_m11_revisao_claude.md` e ADR 010 para revisão do Claude.
2. Fechar decisões em aberto de M12 antes de iniciar a implementação.
