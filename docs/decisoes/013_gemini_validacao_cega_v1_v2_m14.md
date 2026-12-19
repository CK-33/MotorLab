# ADR 013 — Validação Científica Cega v1 × v2 (`scripts/validacao.py`, M14)

- **Status:** Implementado em pacote (revisão científica do Claude e execução local pendentes)
- **Data:** 2026-12-19
- **Autor:** Gemini (implementação)
- **Revisor previsto:** Claude
- **Módulo:** M14 — `scripts/validacao.py` → `docs/relatorio_validacao.md`

## 1. Contexto

Com `SingleCage` (M10), `DoubleCage` (M11), `CatalogCurves`/`BlindSplit`/`AcceptanceThresholdsV2` (M12) e `double_cage_7c.py` (M13, `c6def02`, 253 testes coletados), o Módulo 14 confronta os estimadores **v1 (`refine_from_catalog`)** e **v2 (`estimate_double_cage_7c`)** contra os dados oficiais do **WEG W22 IR3 Premium 7,5 kW (`11407291`)**, aplicando rigorosamente os limiares da ADR `011`.

## 2. Decisões do Protocolo

1. **Zero vazamento treino/teste:** a v2 consome apenas os escalares de treino validados por `BlindSplit.assert_no_leakage`. Pontos da curva, `C_mín` e `peak_speed_ratio_range` entram exclusivamente na avaliação pós-ajuste.
2. **Avaliação determinística em malha fina:** `s_grid = np.linspace(0.001, 1.0, 1000)` para localizar `s_max`, `C_max/Cn` e o vale `C_min/Cn` no domínio motor ($s \ge s_{\max}$).
3. **Veredito binário estrito:** cada um dos 10 critérios da ADR `011` recebe **`APROVADO`** ou **`INSUFICIENTE`**. Proibido flexibilizar limiares ou mover `C_min` para o treino sem nova ADR aprovada por Italo.
4. **Sinalização de subdeterminação:** `WEG 11407736` (5,5 kW) é registrado explicitamente como **subdeterminado** para dupla gaiola.

## 3. Resultado Preliminar da v2 (7c) no WEG `11407291` (Sandbox)

- **Escalares de partida (APROVADOS):** `Ip/In` −6,6% (vs. −28% na v1); `Cp/Cn` +0,6% (vs. −67% na v1); `Cmax/Cn` +3,4%.
- **Teste cego de curva (INSUFICIENTES):**
  - Pico: $s_{\max} = 0{,}170$ (erro **8,0 p.p.** vs. `≤ 5,0 p.p.`) — dobrou em relação à v1 (~0,095), mas não atingiu a faixa 0,22–0,28.
  - Vale `C_min/Cn`: `2,61` vs. `2,05` (erro **+0,56 pu** vs. `≤ 0,20 pu`).
  - Erro máximo nos pontos de curva: **+1,04 pu** em $n/n_s = 0{,}41$ (vs. `≤ 0,20 pu`).
- **Diagnóstico físico:** sem informação de curvatura no treino, o otimizador convergiu para ramos pouco separados (`Ro = 0,5232`, `Ri = 0,3789`, razão `1,38`), suficientes para acertar `Cp/Cn`, `Ip/In` e `Cmax/Cn`, porém incapazes de cavar o vale profundo do catálogo.

## 4. Verificação
- `tests/test_validation_v2.py`: **3/3 funções `test_*`** aprovadas no sandbox.
- A execução completa v1 × v2 sobre `references_weg.py` local é feita por `scripts/validacao.py` no deploy (ver `docs/PROMPT_DEPLOY_M14.md`).
