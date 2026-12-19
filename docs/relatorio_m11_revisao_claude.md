# Mini-Relatório Científico — Módulo 11 (Dupla Gaiola Equivalente)

- **Projeto:** MotorLab v2
- **Módulo:** M11 — `DoubleCage` em `src/motorlab/machines/induction/rotor.py`
- **Autor:** Gemini (sob governança de Italo Gustavo Souza)
- **Revisão independente solicitada:** Claude
- **Data:** 2026-12-18
- **ADR associada:** `docs/decisoes/010_gemini_dupla_gaiola_m11.md`

## 1. Objetivo e Escopo

Implementar o modelo de rotor de dupla gaiola equivalente em paralelo como implementação concreta do protocolo `RotorModel` (introduzido no M10), preservando:
1. Compatibilidade total com `SingleCage` e com as APIs da v1.
2. Ausência de singularidade em $s = 0$ e $s = -0{,}0$ sem `if/else` em caminhos críticos.
3. Quebra estrita de simetria entre gaiola externa $(R_o, X_o)$ e interna $(R_i, X_i)$.
4. Decomposição exata de correntes e perdas no cobre por gaiola.

## 2. Formulação Matemática

$$Y_o(s) = \frac{s}{R_o + j s X_o}, \qquad Y_i(s) = \frac{s}{R_i + j s X_i}, \qquad Y_r(s) = Y_o(s) + Y_i(s)$$

Restrição de quebra de simetria: $R_o > R_i > 0$ e $X_i > X_o \ge 0$, implicando $\tau_i = X_i/R_i > X_o/R_o = \tau_o$.

Parâmetros efetivos ($s / Y_r(s) = R_{\text{eff}}(s) + j s X_{\text{eff}}(s)$) sem divisão por $s$:

$$R_{\text{eff}}(s) = \frac{R_o R_i (R_o + R_i) + s^2 (R_o X_i^2 + R_i X_o^2)}{(R_o + R_i)^2 + s^2 (X_o + X_i)^2}$$

$$X_{\text{eff}}(s) = \frac{X_o R_i^2 + X_i R_o^2 + s^2 X_o X_i (X_o + X_i)}{(R_o + R_i)^2 + s^2 (X_o + X_i)^2}$$

Perdas por ramo para $m = 3$ fases:

$$P_{\text{rcl},o} = 3 |I_o|^2 R_o, \qquad P_{\text{rcl},i} = 3 |I_i|^2 R_i, \qquad P_{\text{rcl},o} + P_{\text{rcl},i} = s P_{\text{ag}}$$

## 3. Pontos Específicos para Revisão do Claude

1. **Identificabilidade / restrição $X_o \ge 0$ vs. $X_o > 0$:** foi adotado $X_o \ge 0$ para permitir a redução assintótica limpa ($R_o \to \infty, X_o = 0$). Verificar se no estimador 7c (M13) convém impor um piso positivo $X_o \ge X_{o,\min} > 0$ apenas nas *bounds* do otimizador, mantendo `DoubleCage` mais geral.
2. **Estabilidade numérica em parâmetros extremos:** na redução assintótica com $R_o = 10^{12}\,\Omega$, `denom` atinge $\sim 10^{24}$ (`float64` suporta até $\sim 10^{308}$ sem overflow), e o resíduo em $R_{\text{eff}}(s=2)$ é exatamente $1{,}01 \times 10^{-11}\,\Omega \approx s^2 X_i^2 / R_o$. Não há cancelamento subtrativo no numerador (todos os termos são não negativos para $s \in \mathbb{R}$).
3. **Ausência de acoplamento mútuo:** o modelo usa dois ramos em paralelo sem reatância mútua explícita entre gaiolas. Documentar adequadamente em `ui/explicacoes.py` no M15.
4. **Cobertura de testes em relação ao repositório real:** no sandbox não há `circuit.py`/`thevenin.py`/`torque_speed.py`. Os 22 casos executados validaram `rotor.py` diretamente; a validação integrada (com `solve_operating_point`, `verify_power_balance` e `find_stationary_extrema`) fica indicada no `PROMPT_DEPLOY_M11.md`.

## 4. Resumo Quantitativo de Verificação

- **Exemplo ilustrativo avaliado:** $R_o = 1{,}80\,\Omega$, $X_o = 0{,}45\,\Omega$, $R_i = 0{,}35\,\Omega$, $X_i = 1{,}60\,\Omega$ ($\tau_o = 0{,}2500$, $\tau_i = 4{,}5714$; parâmetros didáticos ilustrativos — **não** representam ajuste do WEG 11407291).
- Em $s = 0$: $R_{\text{eff}}(0) = 0{,}2930\,\Omega$, $X_{\text{eff}}(0) = 1{,}1334\,\Omega$.
- Em $s = 1$: $R_{\text{eff}}(1) = 0{,}6837\,\Omega$ (+133,3% pelo efeito pelicular), $X_{\text{eff}}(1) = 0{,}7609\,\Omega$ (−32,9% pela migração de corrente para a gaiola externa).
- Em $s = 1$, a gaiola externa absorve 46,9% da soma $|I_o|+|I_i|$ e responde por 80,0% das perdas no cobre do rotor ($P_{\text{rcl},o}/P_{\text{rcl}}$).
- Razão $|I_o|/|I_i|$ cresce monotonicamente com $s$ em todo o domínio motor ($0 < s \le 1$).
- Identidade $P_{\text{rcl},o} + P_{\text{rcl},i} = s P_{\text{ag}}$ satisfeita com `rtol=1e-12, atol=1e-12`.
- Testes em `tests/test_rotor_double_cage.py`: **22/22 execuções aprovadas** (13 funções `test_*`).
