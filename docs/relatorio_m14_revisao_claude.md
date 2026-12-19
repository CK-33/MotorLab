# Mini-Relatório Científico — Módulo 14 (Validação Cega v1 × v2)

- **Projeto:** MotorLab v2
- **Módulo:** M14 — `scripts/validacao.py` → `docs/relatorio_validacao.md`
- **Autor:** Gemini (sob governança de Italo Gustavo Souza)
- **Revisão independente solicitada:** Claude
- **Data:** 2026-12-19
- **ADR associada:** `docs/decisoes/013_gemini_validacao_cega_v1_v2_m14.md`

## 1. Objetivo

Confrontar honestamente os estimadores **v1 (`refine_from_catalog`)** e **v2 (`estimate_double_cage_7c`)** sobre o motor oficial **WEG W22 IR3 Premium 7,5 kW (`11407291`)**, aplicando estritamente o *split* cego e os limiares da ADR `011`.

## 2. Resultado Real da v2 (7c cego) sobre o `WEG 11407291`

Parâmetros encontrados (`cost = 3,63e-3`, `8/8` *multi-starts* convergidos, `p_rot_w = 0`):
- $R_1 = 0{,}8566\,\Omega$, $X_1 = 0{,}7498\,\Omega$, $X_m = 27{,}9984\,\Omega$
- $R_o = 0{,}5232\,\Omega$, $X_o = 0{,}3251\,\Omega$, $R_i = 0{,}3789\,\Omega$, $X_i = 2{,}1734\,\Omega$

| Grandeza | Catálogo | v2 (7c cego) | Erro / Limiar | Status |
|---|---:|---:|---|---|
| $I_p / I_n$ | 9,40 | 8,78 | −6,6% ($\le 10\%$) | **APROVADO** |
| $C_p / C_n$ | 2,60 | 2,61 | +0,6% ($\le 10\%$) | **APROVADO** |
| $C_{\max} / C_n$ | 3,50 | 3,62 | +3,4% ($\le 5\%$) | **APROVADO** |
| $s_{\max}$ | 0,25 (0,22–0,28) | 0,170 | 8,0 p.p. ($\le 5$ p.p.) | **INSUFICIENTE** |
| $C_{\min} / C_n$ | 2,05 | 2,61 | +0,56 pu ($\le 0{,}20$ pu) | **INSUFICIENTE** |
| Pontos de curva (torque) | — | — | máx +1,04 pu ($\le 0{,}20$ pu) | **INSUFICIENTE** |

## 3. Técnicas Computacionais e Matemáticas Utilizadas

- **Validação cruzada cega estrutural (*out-of-sample holdout*):** separação garantida por `BlindSplit.assert_no_leakage` entre escalares de treino e pontos de curva de teste.
- **Avaliação nodal vetorizada em malha uniforme:** varredura de 1.000 pontos em $s \in [0{,}001,\,1{,}0]$ para localização robusta de `s_max`, `C_max/Cn` e do mínimo pós-pico `C_min/Cn`.
- **Verificação automatizada de critérios binários:** função pura `evaluate_acceptance` comparando os 10 critérios da ADR `011` e gerando veredito auditável `APROVADO` / `INSUFICIENTE` sem ajuste manual.
- **Geração programática de relatório Markdown:** `render_validation_markdown` produz `docs/relatorio_validacao.md` reprodutível diretamente a partir da `.venv`.

## 4. Hipótese Científica para Revisão (Claude / Italo)

Por que a v2 acertou a partida (`+0,6%` em $C_p/C_n$, `−6,6%` em $I_p/I_n$) e ainda assim falhou no vale?
- **Subdeterminação da forma da curva apenas com escalares:** com `R_o / R_i = 1,38`, o otimizador já satisfaz os escalares de treino com custo `3,63e-3` sem precisar criar a forte separação resistiva (`R_o / R_i ≈ 4–6`) necessária para gerar o vale profundo em $n/n_s = 0{,}21\text{–}0{,}41$.
- **Caminhos possíveis (exigem nova ADR se adotados):** (a) incorporar perdas rotacionais reais `p_rot_w` e cargas parciais (`50%`, `75%`) no treino da v2; (b) investigar modo separado de *calibração com `C_min`* (mantendo os pontos intermediários cegos como teste!); ou (c) aceitar formalmente no M15 que escalares de catálogo **não determinam** a profundidade do vale — exibindo bandas de incerteza transparentes na UI.
