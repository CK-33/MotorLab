# STATUS — MotorLab v2

- **Atualizado em:** 2026-12-19 (pacote M12 pronto para deploy local)
- **Branch / HEAD base:** `main` em `ddc8217` (`[ahead 3]` de `origin/main` — **não** fazer `git push` sem confirmação)
- **Ambiente local auditado:** Python 3.13.0, NumPy 2.5.5, SciPy 1.18.1, Ruff 0.17.7, pytest 9.2.0

## Estado dos Módulos

- **M1–M9 (v1):** Concluídos (`3446fa2`, 186 testes).
- **M10 (`RotorModel` / `SingleCage`):** Integrado (`875e461` + `d953c1d`, +17 nós; 16 funções AST). ADR 009 aceita.
- **M11 (`DoubleCage`):** Integrado (`ddc8217`, +22 nós; total **225/225 passed**, `ruff` limpo em 68 arquivos). ADR 010 proposta (aguarda revisão do Claude).
- **M12 (`CatalogCurves` + `BlindSplit` + `AcceptanceThresholdsV2`):** Implementado em pacote (`motorlab_modulo12.zip`, 13 funções `test_*` / 23 execuções). ADR 011 com escopo e limiares aprovados por Italo.
- **M13 (Estimador 7c: *soft-L1*, prior em $X_1/X'_2$, *multi-start*, incerteza):** Pendente (requer ADR 012).
- **M14 (`scripts/validacao.py` → `docs/relatorio_validacao.md`, comparativo v1 × v2):** Pendente.
- **M15 (UI Streamlit: seletor de rotor, bandas, tabela treino/teste, `ui/explicacoes.py`):** Pendente.
- **M16–M18 (opcionais pós-v2.0):** M16 $X_m(I_m)$ (v2.1); M17 $V/f$ (v2.2); M18 $R(T)$ (v2.3).

## Decisões Registradas

- Armazenamento de curvas em `src/motorlab/validation/catalog_curves.py` (`@dataclass(frozen=True)`).
- Apenas 3 motores agora (`11407291`, `11407736`, `MD-1`); bateria expandida de motores prevista para o fechamento da v2.0.
- Limiares v2.0 aprovados formalmente em ADR 011 (`10%`, `10%`, `5%`, `5 p.p.`, `0,20 pu`, `1 p.p.` degradação vs. v1).
- Mini-relatórios em PDF devem citar explicitamente as técnicas computacionais/matemáticas utilizadas.

## Próxima Ação

1. Integrar `./motorlab_modulo12.zip` seguindo `docs/PROMPT_DEPLOY_M12.md` (sem `git push`).
2. Enviar ADRs `010` e `011` + relatórios M11/M12 para revisão do Claude.
3. Fechar parametrização da ADR `012` antes de implementar o M13 (estimador 7c).
