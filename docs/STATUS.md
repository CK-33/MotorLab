# STATUS — MotorLab v2

- **Atualizado em:** 2026-12-19 (pacote M13 pronto para deploy local)
- **Branch / HEAD base:** `main` em `98691bd` (`[ahead 2]` de `origin/main` — **não** fazer `git push` sem confirmação)
- **Ambiente local auditado:** Python 3.13.0, NumPy 2.5.5, SciPy 1.18.1, Ruff 0.17.7, pytest 9.2.0

## Estado dos Módulos

- **M1–M9 (v1):** Concluídos (`3446fa2`, 186 testes).
- **M10 (`RotorModel` / `SingleCage`):** Integrado (`875e461` + `d953c1d`, +17 nós). ADR 009 aceita.
- **M11 (`DoubleCage`):** Integrado (`ddc8217`, +22 nós; total 225). ADR 010 proposta (revisão Claude pendente).
- **M12 (`CatalogCurves` + `BlindSplit` + `AcceptanceThresholdsV2`):** Integrado (`98691bd`, +23 nós; total **248 coletados**, `229 passed` sem UI, `ruff` limpo em 73 arquivos). ADR 011 aprovada por Italo.
- **M13 (`double_cage_7c.py` — Estimador 7c):** Implementado em pacote (`motorlab_modulo13.zip`, 5 funções `test_*`). ADR 012 aprovada por Italo nos defaults (`soft-L1`, $\lambda=0{,}05$, $X_o \ge 0{,}01\,\Omega$, *multi-start* + $\pm 1\%$).
- **M14 (`scripts/validacao.py` → `docs/relatorio_validacao.md`, comparativo v1 × v2):** Pendente (próximo).
- **M15 (UI Streamlit: seletor de rotor, bandas, tabela treino/teste, `ui/explicacoes.py`):** Pendente.
- **M16–M18 (opcionais pós-v2.0):** M16 $X_m(I_m)$ (v2.1); M17 $V/f$ (v2.2); M18 $R(T)$ (v2.3).

## Regras Ativas

- Apenas 3 motores agora (`11407291`, `11407736`, `MD-1`); bateria expandida ao final da v2.0.
- Split cego estrito (`BlindSplit.assert_no_leakage`); se qualquer critério falhar no M14, reportar como **insuficiente**.
- Mini-relatórios PDF sempre em LaTeX com tabela de técnicas computacionais/matemáticas.

## Próxima Ação

1. Integrar `./motorlab_modulo13.zip` seguindo `docs/PROMPT_DEPLOY_M13.md` (sem `git push`).
2. Abrir **M14** (`scripts/validacao.py` → `docs/relatorio_validacao.md`) para medir v1 × v2 contra o WEG `11407291` em teste cego.
