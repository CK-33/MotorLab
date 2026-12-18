# Previsões Quantitativas e Critérios de Validação — Módulo 10

Este documento registra previsões físicas e numéricas verificáveis antes e após a integração
do **M10** (`motorlab_modulo10.zip`). Os resultados abaixo foram executados em Python 3.10.16,
NumPy `1.26.3` e SciPy `1.12.0`.

## 1. Motor de referência clássico (4 polos, 60 Hz, 460 V linha Y)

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

## 2. Comparação de extremos (`brentq` + regra do quociente) vs. fórmula analítica

| Caso de teste | $s_{\max}$ numérico | $s_{\max}$ analítico | Erro rel. $s_{\max}$ | $T_{\max}$ [N·m] | Erro rel. $T_{\max}$ | Iterações `brentq` | $|g(s^*)|$ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Chapman 4P 460 V (motor) | 0.201411534504 | 0.201411534502 | 1.15e-11 | 230.8017132202 | 2.46e-16 | 9 | 3.52e-11 |
| Chapman 4P 460 V (gerador) | -0.201411534502 | -0.201411534502 | 1.07e-13 | -488.1180705047 | 1.16e-16 | 8 | 4.69e-11 |
| IE4 2P 380 V (baixo $s$) | 0.031433799745 | 0.031433799744 | 1.14e-11 | 220.6792313412 | 3.86e-16 | 6 | 2.17e-11 |
| NEMA D 4P 460 V ($s_{\max} > 1$) | 1.802384537728 | 1.802384537687 | 2.32e-11 | 306.6114099882 | 1.85e-16 | 4 | 1.81e-13 |

**Previsão confirmada:** em todos os casos, o erro relativo de $T_{\max}$ atinge o piso de
arredondamento IEEE 754 `float64` ($\sim 10^{-16}$), duas a cinco ordens de grandeza menor que
o erro em $s_{\max}$ ($\sim 10^{-11}$), conforme previsto pela platitude quadrática em torno de
$T_{em}'(s^*) = 0$.

## 3. Prévia estrutural de extensibilidade (gancho para M11 — dupla gaiola)

Teste com classe sintética `SyntheticTwoBranchRotor` ($R_{\mathrm{int}} = 0.10\,\Omega$,
$X_{\mathrm{int}} = 3.00\,\Omega$, $R_{\mathrm{ext}} = 2.20\,\Omega$,
$X_{\mathrm{ext}} = 0.25\,\Omega$, 220 V fase, 4 polos, 60 Hz), sem modificar
`torque_speed.py`:

| Tipo | $s^*$ | $n$ [rpm] | $T_{em}$ [N·m] | Iterações | $|g(s^*)|$ |
| --- | ---: | ---: | ---: | ---: | ---: |
| `max` (pico operacional) | 0.02965829 | 1746.62 | 103.4004 | 7 | 1.57e-10 |
| `min` (vale / *pull-up*) | 0.15048245 | 1529.13 | 68.8452 | 9 | 1.01e-11 |
| `max` (pico alta freq. / frenagem) | 2.83405926 | -3301.31 | 274.2836 | 7 | 7.47e-12 |

**Critério de aceitação M10 → M11:** qualquer novo modelo de rotor implementado em M11 deve
passar `isinstance(modelo, RotorModel)`, respeitar $Y_r(0) = 0 + j0$, garantir $\operatorname{Re}\{Y_r(s)\} \ge 0$
para $s \ge 0$ e reproduzir o limite `SingleCage` quando o ramo secundário tende a circuito aberto.
