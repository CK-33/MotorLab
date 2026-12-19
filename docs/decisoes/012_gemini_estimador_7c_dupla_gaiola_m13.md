# ADR 012 — Estimador 7c para Dupla Gaiola (`double_cage_7c.py`, M13)

- **Status:** Parâmetros e estratégia aprovados por Italo (2026-12-19); revisão científica do Claude pendente
- **Data:** 2026-12-19
- **Autor:** Gemini (implementação)
- **Revisor previsto:** Claude
- **Módulo:** M13 — `src/motorlab/machines/induction/estimation/double_cage_7c.py`

## 1. Contexto

Com `DoubleCage` (M11, `ddc8217`) e `CatalogCurves` / `BlindSplit` / `AcceptanceThresholdsV2` (M12, `98691bd`, 248 testes coletados), o Módulo 13 implementa o estimador não linear **7c**, mantendo `refine.py` e demais estimadores da v1 intactos.

## 2. Decisões Aprovadas

### 2.1. Função Objetivo Robusta (`soft-L1`)
Minimiza-se via `scipy.optimize.least_squares(..., method="trf", loss="soft_l1", f_scale=1.0, x_scale="jac")` sobre resíduos relativos normalizados $(y_{\text{pred}} / y_{\text{target}}) - 1$ dos escalares permitidos de treino (`rated_current_a`, `power_factor_rated`, `rated_power_w`, `efficiency_rated`, `i0_a`, `ip_in`, `cp_cn`, `cmax_cn` e `partial_load_points` opcionais).

### 2.2. Prior Suave em $X_1 / X_{\text{eff}}(0)$
Adiciona-se o resíduo regularizador:
$$r_{\text{prior}} = \sqrt{\lambda}\left(\frac{X_1}{X_{\text{eff}}(0)} - 1{,}0\right), \qquad \lambda = 0{,}05$$
Evita soluções patológicas em que toda a reatância de dispersão migra apenas para o estator ou apenas para o rotor.

### 2.3. Reparametrização por Folgas Positivas
Em vez de otimizar $(R_o, X_o, R_i, X_i)$ diretamente com restrições lineares acopladas, otimizam-se variáveis de caixa simples (*box bounds*):
- $R_i \ge R_{i,\min} > 0$
- $\Delta R_o = R_o - R_i \ge \Delta R_{\min} > 0 \implies R_o > R_i > 0$ sempre
- $X_o \ge X_{o,\min} = 0{,}01\,\Omega$ (mantendo `DoubleCage` aceitando $X_o \ge 0$)
- $\Delta X_i = X_i - X_o \ge \Delta X_{\min} > 0 \implies X_i > X_o \ge 0{,}01\,\Omega$ sempre

Elimina exceções de validação durante passos de região de confiança (TRF).

### 2.4. Bandas de Incerteza (*Multi-Start* + Sensibilidade $\pm 1\%$)
- *Multi-start* determinístico (`n_starts=8`, `seed=42`) com perturbações uniformes em torno da estimativa física inicial; aceitam-se candidatos com custo $\le 1{,}15 \cdot c_{\text{best}}$.
- Sensibilidade coordenada de $\pm 1\%$ em `ip_in`, `cp_cn`, `cmax_cn` e `i0_a` (8 execuções extras).
- `param_envelope` reporta `[min, max]` para cada um dos 7 parâmetros sobre todas as soluções aceitas e perturbadas.

### 2.5. Blindagem Anti-Vazamento
`estimate_double_cage_7c` exige `blind_split: BlindSplit` e invoca `blind_split.assert_no_leakage(targets.used_train_keys)` antes de qualquer avaliação.

## 3. Verificação
- `tests/test_double_cage_7c.py`: **5 funções `test_*`** aprovadas em `0,33 s` no sandbox (`cost = 0,000e+00`, `6/6` *multi-starts* convergidos).
- Achado empírico de identificabilidade: no *round-trip* sintético, a gaiola externa ($R_o, X_o$) exibe banda mais larga que a interna ($R_i, X_i$) e estator — reforçando a importância da validação cega contra curvas de catálogo no M14.
