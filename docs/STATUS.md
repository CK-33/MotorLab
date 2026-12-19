# STATUS — MotorLab v2

- **Atualizado em:** 2026-12-19 (pacote M14 pronto para deploy local)
- **Branch / HEAD base:** `main` em `c6def02` (`[ahead 1]` de `origin/main` — **não** fazer `git push` sem confirmação)
- **Ambiente local auditado:** Python 3.13.0, NumPy 2.5.5, SciPy 1.18.1, Ruff 0.17.7, pytest 9.2.0

## Estado dos Módulos

- **M1–M9 (v1):** Concluídos (`3446fa2`, 186 testes).
- **M10 (`RotorModel` / `SingleCage`):** Integrado (`875e461` + `d953c1d`, +17 nós). ADR 009 aceita.
- **M11 (`DoubleCage`):** Integrado (`ddc8217`, +22 nós; total 225). ADR 010 proposta.
- **M12 (`CatalogCurves` + `BlindSplit` + `AcceptanceThresholdsV2`):** Integrado (`98691bd`, +23 nós; total 248). ADR 011 aprovada.
- **M13 (`double_cage_7c.py`):** Integrado (`c6def02`, +5 nós; total **253 coletados**, `234 passed` sem UI, `ruff` limpo em 78 arquivos). ADR 012 aprovada.
- **M14 (`scripts/validacao.py` → `docs/relatorio_validacao.md`):** Implementado em pacote (`motorlab_modulo14.zip`, 3 funções `test_*`). Resultado real preliminar no `WEG 11407291`: partida **APROVADA** (`Ip/In` −6,6%, `Cp/Cn` +0,6%, `Cmax` +3,4%); curva/vale **INSUFICIENTES** ($s_{\max}=0{,}170$, $C_{\min}=2{,}61$, erro máx +1,04 pu). ADR 013 criada.
- **M15 (UI Streamlit: seletor de rotor, bandas, tabela treino/teste, `ui/explicacoes.py`):** Pendente (próximo).
- **M16–M18 (opcionais pós-v2.0):** M16 $X_m(I_m)$ (v2.1); M17 $V/f$ (v2.2); M18 $R(T)$ (v2.3).

## Próxima Ação

1. Integrar `./motorlab_modulo14.zip` e rodar `.\.venv\Scripts\python.exe scripts/validacao.py` para gravar `docs/relatorio_validacao.md` completo (sem `git push`).
2. Decidir com Claude/Italo se o M15 segue expondo esses resultados honestos ou se abrimos ADR 014 para incluir `C_min` / cargas parciais antes da UI.
