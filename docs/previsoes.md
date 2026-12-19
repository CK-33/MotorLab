# Previsões e Critérios de Aceitação — MotorLab v2

Ambiente real auditado (`.venv`, base `d953c1d`): **Python 3.13.0 | NumPy 2.5.5 | SciPy 1.18.1 | Matplotlib 3.11.2 | Plotly 7.2.0 | Streamlit 1.68.0 | pytest 9.2.0 | Ruff 0.17.7**.
*(Reconciliado em 2026-12-18; substitui menção anterior a Python 3.10.16 / NumPy 1.26.3 / SciPy 1.12.0.)*

---

## Parte A — Previsões Quantitativas do Módulo 10 (`SingleCage`)

### 1. Motor de referência clássico (4 polos, 60 Hz, 460 V linha Y)

Parâmetros: $V_{ph} = 460/\sqrt{3} \approx 265.5811\text{ V}$, $R_1 = 0.641\,\Omega$,
$X_1 = 1.106\,\Omega$, $R_2' = 0.332\,\Omega$, $X_2' = 0.464\,\Omega$, $X_m = 26.3\,\Omega$,
$P_{\mathrm{rot}} = 1100\text{ W}$, $n_s = 1800\text{ rpm}$, $\omega_s = 188.495559\text{ rad/s}$.

Equivalente de Thévenin esperado e obtido:
- $|V_{th}| = 254.793616\text{ V}$, $R_{th} = 0.589985\,\Omega$, $X_{th} = 1.075165\,\Omega$
- Conjugado de partida ($s = 1$): $T_{\mathrm{part}} = 106.562105\text{ N}\cdot\text{m}$

| Regime / $s$ | $n$ [rpm] | $|I_1|$ [A] | FP | $P_{ag}$ [W] | $T_{em}$ [N·m] | $\eta$ [%] | Resíduo LKC [A] | Resíduo $P$ estator [W] |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Síncrono (`0.00`) | 1800.00 | 9.6880 | 0.0234 | 0.00 | 0.0000 | — | 0.00e+00 | 0.00e+00 |
| Motor (`+0.02`) | 1764.00 | 17.6787 | 0.8132 | 10853.94 | 57.5820 | 83.255 | 1.78e-15 | 1.82e-12 |
| Motor (`+0.05`) | 1710.00 | 36.1403 | 0.9092 | 23666.94 | 125.5570 | 81.683 | 7.11e-15 | 7.28e-12 |
| Partida (`+1.00`) | 0.00 | 144.5277 | 0.5233 | 20086.48 | 106.5621 | — | 0.00e+00 | 7.28e-12 |
| Gerador (`-0.15`) | 2070.00 | 116.3034 | -0.6489 | -86139.56 | -456.9845 | — | 2.01e-14 | 1.46e-11 |

### 2. Comparação de extremos (`brentq` + regra do quociente) vs. fórmula analítica

| Caso de teste | $s_{\max}$ numérico | $s_{\max}$ analítico | Erro rel. $s_{\max}$ | $T_{\max}$ [N·m] | Erro rel. $T_{\max}$ | Iterações `brentq` | $|g(s^*)|$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chapman 4P 460 V (motor) | 0.201411534504 | 0.201411534502 | 1.15e-11 | 230.8017132202 | 2.46e-16 | 9 | 3.52e-11 |
| Chapman 4P 460 V (gerador) | -0.201411534502 | -0.201411534502 | 1.07e-13 | -488.1180705047 | 1.16e-16 | 8 | 4.69e-11 |
| IE4 2P 380 V (baixo $s$) | 0.031433799745 | 0.031433799744 | 1.14e-11 | 220.6792313412 | 3.86e-16 | 6 | 2.17e-11 |
| NEMA D 4P 460 V ($s_{\max} > 1$) | 1.802384537728 | 1.802384537687 | 2.32e-11 | 306.6114099882 | 1.85e-16 | 4 | 1.81e-13 |

### 3. Prévia estrutural de extensibilidade (M10 → M11)

Teste com `SyntheticTwoBranchRotor` ($R_{\mathrm{int}} = 0.10\,\Omega$, $X_{\mathrm{int}} = 3.00\,\Omega$, $R_{\mathrm{ext}} = 2.20\,\Omega$, $X_{\mathrm{ext}} = 0.25\,\Omega$, 220 V fase, 4 polos, 60 Hz): pico operacional $s^* = 0.02965829$ ($103.4004\text{ N}\cdot\text{m}$), vale $s^* = 0.15048245$ ($68.8452\text{ N}\cdot\text{m}$), pico alta freq. $s^* = 2.83405926$ ($274.2836\text{ N}\cdot\text{m}$).

---

## Parte B — Status do Módulo 11 (`DoubleCage`)

| Critério | Meta | Resultado | Situação |
|---|---|---|---|
| Protocolo `RotorModel` | `isinstance(DoubleCage(...), RotorModel)` | `True` | Atendido |
| Singularidade em $s = 0$ e $-0{,}0$ | $Y_r(0) = 0 + 0j$, sem `NaN`/`Inf` | Exato | Atendido |
| Quebra de simetria | Rejeitar $R_o \le R_i$ e $X_i \le X_o$ | 10 casos parametrizados | Atendido |
| Derivada analítica vs. numérica | `rtol=1e-7, atol=1e-9` | Aprovado | Atendido |
| Perdas por ramo vs. $s P_{\text{ag}}$ | `rtol=1e-12, atol=1e-12` | Aprovado | Atendido |
| Redução assintótica a `SingleCage` | $R_o = 10^{12}\,\Omega, X_o = 0$ | $O(s^2 X_i^2 / R_o) \le 1{,}01 \times 10^{-11}$ | Atendido |
| Integração com `circuit.py` e `ruff`/`pytest` | Sem regressão na suíte v1+M10 | Integrado e validado na `.venv` | Atendido |

## Previsões e Critérios de Entrada para o Módulo 12 (Curvas de Catálogo e Split Cego)

1. **Formato de dados:** definir em nota de decisão (`011` ou adendo) se `CatalogCurves` será dataclass Python em `src/motorlab/validation/` ou JSON/CSV versionado.
2. **Split cego obrigatório:** treino contém apenas escalares nominais, $I_0$, cargas parciais e escalares de partida; teste mantém isolados pontos da curva de catálogo, $C_{\text{mín}}$ e posição do pico.
3. **Incerteza de leitura visual (WEG 11407291):** propagar explicitamente $\pm 0{,}05$ pu em torque, $\pm 0{,}2$ pu em corrente e $\pm 3\%$ em velocidade nos gráficos e relatórios.
4. **Sinalização de subdeterminação:** motores sem curva completa (ex.: WEG 11407736, 5,5 kW) devem carregar metadado explícito impedindo validação silenciosa de dupla gaiola.
5. **Pendência de aprovação humana (Italo):** formalizar os limiares finais da v2.0 para posição do pico $s_{\text{máx}}$ (proposto: $\le 5$ p.p. de velocidade) e pontos de curva / $C_{\text{mín}}$ (proposto: $\le 0{,}2$ pu no torque).
