# ADR 009 — Abstração de Rotor por Admitância $Y_r(s)$ e Algoritmos Numéricos (Módulo 10)

- **Status:** Aceito (Módulo 10 — MotorLab v2)
- **Data:** 2026-12-16
- **Escopo:** `rotor.py`, `thevenin.py`, `circuit.py`, `torque_speed.py`, `test_rotor_single_cage.py`
- **Fora de escopo neste módulo (adiado):** modelos de dupla gaiola / barra profunda (M11),
  ajuste por curvas de catálogo (M12), refinamento robusto (M13) e integração adicional na
  interface gráfica / seção "Como funcionamos?".

## 1. Contexto e Motivação

Na v1 do MotorLab, o rotor é representado por impedância constante com escorregamento:

$$Z_r'(s) = \frac{R_2'}{s} + j X_2'$$

Essa representação gera duas limitações estruturais para a v2:
1. **Singularidade numérica em $s = 0$:** a divisão $R_2'/s$ diverge para $\pm\infty$, exigindo
   ramificações ad hoc para evitar `ZeroDivisionError`, `inf` ou `nan` na aritmética complexa.
2. **Acoplamento rígido à gaiola simples:** incluir efeito pelicular, barra profunda ou dupla
   gaiola exige somar ramos paralelos do rotor dependentes da frequência rotórica $f_2 = |s| f_1$.
   Na forma de impedância, isso requer inversões sucessivas de termos que divergem quando $s \to 0$.

## 2. Decisão Arquitetural

Introduzir o protocolo estrutural `RotorModel` (`@runtime_checkable` via `typing.Protocol`) cujo
contrato mínimo é `admittance(s) -> complex | ndarray[complex128]` retornando $Y_r(s)$ [S],
mantendo retrocompatibilidade com a v1 por meio de `SingleCage` e do adaptador
`solve_equivalent_circuit_v1(...)`.

## 3. Técnicas Computacionais e Algoritmos Matemáticos

### 3.1 Regularização algébrica exata via admitância $Y_r(s)$

Invertendo $Z_r'(s)$ antes de dividir por $s$:

$$Y_r(s) = \frac{1}{\frac{R_2'}{s} + j X_2'} = \frac{s}{R_2' + j s X_2'}$$

Separando parte real (condutância) e imaginária (susceptância):

$$G_r(s) = \frac{s R_2'}{(R_2')^2 + (s X_2')^2}, \qquad
  B_r(s) = -\frac{s^2 X_2'}{(R_2')^2 + (s X_2')^2}$$

**Propriedades:**
- Como $R_2' > 0$, o denominador nunca se anula para $s \in \mathbb{R}$.
- Em $s = 0$, $Y_r(0) = 0 + j0$ exatamente (sinal `-0.0` normalizado para `+0.0`).
- Para $s > 0$ (motor), $G_r(s) > 0$; para $s < 0$ (gerador), $G_r(s) < 0$; em ambos os casos
  $B_r(s) \le 0$ (indutivo).
- Derivada analítica exata (usada para auditoria da diferença central):
  $$\frac{dY_r}{ds} = \frac{R_2'}{(R_2' + j s X_2')^2}, \qquad
    \left.\frac{dY_r}{ds}\right|_{s=0} = \frac{1}{R_2'}$$
- **Aditividade para M11+:** $k$ gaiolas em paralelo compõem $Y_r(s) = \sum_{i=1}^k Y_{r,i}(s)$,
  e a potência de entreferro $P_{ag}(s) = m |E_1(s)|^2 \operatorname{Re}\{Y_r(s)\}$ soma
  automaticamente cada ramo sem alterações no solver de circuito.

### 3.2 Equivalente de Thévenin sem infinito (`thevenin.py`)

Em vez de $V_{th} = V_{ph} \frac{Z_m}{Z_1 + Z_m}$ (que gera `inf/inf` quando $X_m \to \infty$),
adota-se a forma em admitância do ramo magnetizante $Y_m = G_c - j B_m$:

$$V_{th} = \frac{V_{ph}}{1 + Z_1 Y_m}, \qquad Z_{th} = \frac{Z_1}{1 + Z_1 Y_m}$$

Quando $R_c$ é omitido (`None` ou `inf`), $G_c = 0$; quando $X_m = \infty$, $Y_m = 0$ e o código
retorna exatamente $V_{th} = V_{ph}$ e $Z_{th} = Z_1$ sem exceções nem `nan`.

### 3.3 Solver de circuito nodal livre de divisão por $s$ (`circuit.py`)

$$Y_{in}(s) = \frac{Y_m + Y_r(s)}{1 + Z_1 (Y_m + Y_r(s))}, \qquad
  E_1(s) = \frac{V_{ph}}{1 + Z_1 (Y_m + Y_r(s))}$$

$$I_1(s) = V_{ph} Y_{in}(s), \quad I_m(s) = E_1(s) Y_m, \quad I_2'(s) = E_1(s) Y_r(s)$$

$$P_{ag}(s) = m |E_1(s)|^2 G_r(s), \quad T_{em}(s) = \frac{P_{ag}(s)}{\omega_s}, \quad
  P_{cu2}(s) = s P_{ag}(s), \quad P_{conv}(s) = (1 - s) P_{ag}(s)$$

Nenhuma equação contém $1/s$. A função `verify_power_balance` audita numericamente LKC, LKT e
conservação de potências no estator, entreferro e eixo.

### 3.4 Regra do quociente reduzida para extremos de conjugado (`torque_speed.py`)

Escrevendo o conjugado eletromagnético diretamente via Thévenin e $Y_r(s)$:

$$T_{em}(s) = K \frac{N(s)}{D(s)}, \qquad K = \frac{m |V_{th}|^2}{\omega_s}$$

$$N(s) = G_r(s) = \operatorname{Re}\{Y_r(s)\}, \qquad
  D(s) = |1 + Z_{th} Y_r(s)|^2 > 0$$

Derivando pela regra do quociente, $T_{em}'(s) = K \frac{N'(s) D(s) - N(s) D'(s)}{D(s)^2}$.
Como $K > 0$ e $D(s) > 0$, os pontos estacionários satisfazem:

$$g(s) = N'(s) D(s) - N(s) D'(s) = 0$$

**Por que não derivar $N(s)/D(s)$ diretamente?**
1. Evita divisão por $D(s)^2$, cuja escala varia em ordens de grandeza entre $s \approx 10^{-5}$
   e $s \approx 2$, degradando o condicionamento do critério de parada da busca de raízes.
2. Permanece **agnóstico ao modelo do rotor**: funciona para `SingleCage`, dupla gaiola, barra
   profunda ou curvas interpoladas que respeitem `RotorModel`.

### 3.5 Diferença central com passo adaptativo ótimo

As derivadas $N'(s)$ e $D'(s)$ são estimadas por diferença central de 2ª ordem:

$$f'(s) \approx \frac{f(s + h) - f(s - h)}{2h}$$

Pela expansão de Taylor, o erro total combina truncamento $O(h^2)$ e arredondamento em ponto
flutuante $O(\epsilon / h)$ (onde $\epsilon \approx 2.22 \times 10^{-16}$ em IEEE 754 `float64`).
Minimizando $c_1 h^2 + c_2 \epsilon / h$, obtém-se o passo ótimo:

$$h(s) = \min\!\left(\epsilon^{1/3} \max(|s|, s_{\mathrm{floor}}),\; 0.5\,|s|\right),
  \qquad \epsilon^{1/3} \approx 6.055 \times 10^{-6}$$

A trava $h \le 0.5 |s|$ (para $s \neq 0$) garante que $s - h$ e $s + h$ permaneçam sempre no
mesmo lado de $s = 0$, evitando cruzar eventuais não suavidades de $|s|$ em modelos futuros de
efeito pelicular (M11+).

**Análise de precisão (platitude quadrática no extremo):**
Com $h \sim 10^{-6}$, o erro em $g(s)$ é $O(\epsilon^{2/3}) \sim 10^{-11}$, produzindo erro
relativo típico em $s^*$ de $\sim 10^{-11}$. Como $T_{em}'(s^*) = 0$, a expansão
$T_{em}(s^* + \delta s) = T_{em}(s^*) + \frac{1}{2} T_{em}''(s^*)(\delta s)^2$ assegura erro
relativo em $T_{\max}$ de $O((\delta s)^2) \sim 10^{-16}$ (precisão de máquina).

### 3.6 Grade híbrida log-linear (isolamento de raízes / *bracketing*)

Concatena-se:
- `np.geomspace(s_min, s_split, n_log, endpoint=False)` (ex.: $10^{-5} \to 0.1$, 150 pontos)
- `np.linspace(s_split, s_max, n_lin)` (ex.: $0.1 \to 2.0$, 250 pontos)

A parcela logarítmica resolve picos estreitos de motores de alto rendimento (IE3/IE4, com
$s_{\max}$ em torno de $0.03 - 0.10$), enquanto a parcela linear oferece cobertura uniforme para
motores padrão, NEMA D ($s_{\max} > 1$) e múltiplos extremos de dupla gaiola. Para o modo
gerador ($s < 0$), utiliza-se `-grid[::-1]`. A avaliação na grade é totalmente vetorizada em
NumPy ($O(N_{\mathrm{log}} + N_{\mathrm{lin}})$).

### 3.7 Refinamento por método de Brent (`scipy.optimize.brentq`)

Para cada intervalo adjacente $[s_i, s_{i+1}]$ com troca de sinal $g(s_i) g(s_{i+1}) < 0$,
aplica-se `brentq` (`xtol=1e-12, rtol=1e-12, maxiter=100`). O algoritmo combina interpolação
quadrática inversa, secante e bissecção com garantia de permanência no intervalo de isolamento
(*bracketed solver*): nunca diverge, não exige derivada segunda e converge tipicamente em 4 a 9
iterações nos casos de teste.

A classificação topológica (`max`, `min`, `inflection`) é decidida diretamente pela mudança de
sinal de $g(s)$ nos extremos do *bracket* (`+ → -` é máximo local; `- → +` é mínimo local),
eliminando ruído de diferenças finitas de 2ª ordem. Raízes separadas por $\le 10^{-9}$ são
deduplicadas mantendo o menor $|g(s^*)|$. Caso `breakdown_torque` não encontre pico interior até
`s_max_search`, o limite superior é expandido por fator `2.5x` até `max_expansion = 50.0`.

## 4. Riscos, Limitações e Compatibilidade

- **Janela de busca finita em curvas multimodais:** em rotores de dupla gaiola com máximo global
  muito alto ($s > 2.0$), `breakdown_torque` só encontra esse pico se `s_max_search` abranger a
  região (uma vez que o primeiro máximo interior satisfaz o critério de parada do loop de
  expansão). Recomenda-se `s_max_search >= 3.0` ao testar M11.
- **Raízes tangenciais / de ordem par:** mudanças de sinal não detectam pontos de inflexão
  estacionários onde $g$ apenas toca zero (salvo coincidência exata com um nó da grade).
- **Assinatura v1:** verificar e conciliar nomes de parâmetros de `solve_equivalent_circuit_v1`
  com a interface existente no repositório local durante a extração.
