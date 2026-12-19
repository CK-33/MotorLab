# ADR 011 — Curvas de Catálogo, Split Cego e Limiares da v2.0 (M12)

- **Status:** Decisões de escopo, armazenamento e limiares aprovadas por Italo (2026-12-19); revisão científica do Claude pendente
- **Data:** 2026-12-19
- **Autor:** Gemini (implementação)
- **Revisor previsto:** Claude
- **Módulo:** M12 — `src/motorlab/validation/catalog_curves.py`

## 1. Contexto

Com `SingleCage` (M10, `875e461`) e `DoubleCage` (M11, `ddc8217`) integrados ao repositório (225 testes passando), o próximo passo antes do estimador 7c (M13) é estruturar os dados de catálogo, a separação cega entre treino e teste e os critérios quantitativos formais de aceite da v2.0.

## 2. Decisões Aprovadas

### 2.1. Armazenamento em `src/`
As curvas de catálogo ficam como instâncias imutáveis (`@dataclass(frozen=True)`) em `src/motorlab/validation/catalog_curves.py` (sem alterar `catalog_inputs.py`, `references.py`, `references_md1_losses.py` ou `references_weg.py`), garantindo tipagem estática, validação imediata em `__post_init__` e fácil extensão futura sem quebrar testes existentes.

### 2.2. Escopo de Motores na Fase Atual
Permanecem apenas os 3 motores já documentados:
- **`WEG 11407291` (7,5 kW, 4P, 380 V, 60 Hz):** curva completa de conjugado e corrente ($n/n_s \in \{0{,}00; 0{,}21; 0{,}41; 0{,}61; 0{,}81\}$), $C_{\text{mín}}/C_n = 2{,}05$, faixa do pico $0{,}72\text{–}0{,}78$ da síncrona e incerteza de leitura visual ($\pm 0{,}05$ pu torque, $\pm 0{,}20$ pu corrente, $\pm 3\%$ velocidade).
- **`WEG 11407736` (5,5 kW):** sem curva completa — explicitamente sinalizado com `is_underdetermined_for_double_cage = True`.
- **`MD-1` (Stephen J. Chapman):** motor didático de controle/regressão da v1 (`is_underdetermined_for_double_cage = True`).

*Nota de roadmap:* novos motores de diferentes potências e categorias serão adicionados em bateria ampla ao final da v2.0, instanciando `CatalogCurves` sem refatorar o módulo.

### 2.3. Split Cego Treino / Teste (`BlindSplit`)
- **Treino permitido (`DEFAULT_TRAIN_KEYS`):** escalares nominais, $I_0$, cargas parciais e escalares de partida (`ip_in`, `cp_cn`, `cmax_cn`).
- **Teste cego (`FORBIDDEN_TEST_KEYS`):** `torque_points`, `current_points`, `c_min_pu`, `peak_speed_ratio_range`, `peak_slip_range`, `peak_slip_center`.
- O método `BlindSplit.assert_no_leakage(used_keys)` lança `ValueError` se qualquer chave de teste aparecer na entrada do otimizador.

### 2.4. Limiares Quantitativos Formais da v2.0 (`AcceptanceThresholdsV2`)

| Critério | Limiar aprovado | Justificativa técnica |
|---|---|---|
| $I_p / I_n$ | $\le 10\%$ | Margem realista sobre o erro de −28% da v1 |
| $C_p / C_n$ | $\le 10\%$ | Margem realista sobre o erro de −67% da v1 |
| $C_{\text{máx}} / C_n$ | $\le 5\%$ | Mantém precisão já boa da v1 |
| Posição do pico ($s_{\text{máx}}$) | $\le 5$ p.p. de velocidade | Acima da meia-largura da faixa visual (0,72–0,78), corta erro de ~15,5 p.p. da v1 em >3× |
| Pontos de curva e $C_{\text{mín}}$ (teste cego) | $\le 0{,}20$ pu no torque | Compatível com erro propagado de $\pm 0{,}05$ pu torque + $\pm 3\%$ velocidade |
| Nominal, $I_0$, $\cos\varphi$, $\eta$ | $\le 1$ p.p. de degradação vs. v1 | Impede *overfitting* na partida sem penalizar viés herdado da v1 |

Regra imutável: se qualquer critério falhar no M14, reportar explicitamente como **insuficiente**. Proibido flexibilizar metas ad hoc.

## 3. Verificação
- `tests/test_catalog_curves.py`: **13 funções `test_*` (23 execuções parametrizadas)** aprovadas no sandbox.
- Integração completa (`ruff` + `pytest`) pendente de execução no repositório local via `docs/PROMPT_DEPLOY_M12.md`.
