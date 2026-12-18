# Mini-Relatório Científico — Revisão Física e Numérica (MotorLab v2, Módulo 10)

**Objetivo:** submeter à revisão técnica independente as equações governantes, as técnicas
computacionais, os algoritmos matemáticos e as evidências numéricas do **Módulo 10** antes de
avançar para **M11 (dupla gaiola / efeito pelicular)**.

## 1. Modelo físico e convenções

- Circuito equivalente T trifásico (ou $m$-fásico genérico via `phases`), referido ao estator,
  em regime permanente senoidal equilibrado e frequência fundamental $f_1$.
- Convenção de escorregamento: $s = (\omega_s - \omega_m)/\omega_s$, com $\omega_s = 4\pi f_1 / p$.
- Referência angular: $V_{ph} \in \mathbb{R}_{\ge 0}$ (ângulo $0^\circ$).
- Ramo magnetizante: $Y_m = G_c - j B_m$ ($R_c$ opcional; $X_m = \infty$ suportado).
- Ramo rotórico: abstraído via protocolo `RotorModel` retornando $Y_r(s) = G_r(s) + j B_r(s)$ [S].
- `SingleCage`: $Y_r(s) = s / (R_2' + j s X_2')$, com $R_2' > 0$ e $X_2' \ge 0$.
- Hipóteses fora do M10: saturação magnética, variação térmica de $R_1/R_2'$, efeito pelicular
  (M11), harmônicos de inversor e transitórios eletromagnéticos.

## 2. Algoritmos matemáticos e técnicas computacionais

1. **Parametrização por admitância ($Y_r(s)$ e $Y_m$):**
   - Remove a singularidade $R_2'/s$ em $s = 0$ na raiz do modelo.
   - Forma de Thévenin $1/(1 + Z_1 Y_m)$ e forma nodal $Y_{in} = (Y_m + Y_r)/(1 + Z_1(Y_m + Y_r))$
     evitam divisões por `inf` em todo o domínio $s \in \mathbb{R}$.
   - Estende-se linearmente a múltiplos ramos paralelos: $Y_r = \sum_k Y_{r,k}$ e
     $P_{ag} = m |E_1|^2 \operatorname{Re}\{Y_r\}$.
2. **Formulação racional e regra do quociente reduzida:**
   - $T_{em}(s) = K \cdot N(s)/D(s)$, com $N(s) = G_r(s)$ e $D(s) = |1 + Z_{th} Y_r(s)|^2 > 0$.
   - Resolve $g(s) = N'(s) D(s) - N(s) D'(s) = 0$, eliminando divisão por $D(s)^2$ e preservando
     escalamento equilibrado próximo a $s = 0$ e para alto $|s|$.
3. **Diferenças finitas centrais com passo adaptativo ótimo:**
   - $h(s) = \min(\epsilon^{1/3} \max(|s|, 10^{-4}),\; 0.5|s|)$, onde
     $\epsilon^{1/3} \approx 6.055 \times 10^{-6}$ equilibra truncamento $O(h^2)$ e
     arredondamento $O(\epsilon/h)$.
   - A trava $h \le 0.5|s|$ impede cruzar $s = 0$ (essencial para futuros modelos dependentes de
     $|s|$ em M11+).
4. **Isolamento (*bracketing*) por grade híbrida log-linear:**
   - `geomspace(1e-5, 0.1, 150, endpoint=False)` + `linspace(0.1, 2.0, 250)` (espelhada via
     `-grid[::-1]` no modo gerador).
   - Resolve picos estreitos de motores IE3/IE4 sem sacrificar resolução na faixa $0.1 - 2.0$.
5. **Refinamento por método de Brent (`scipy.optimize.brentq`):**
   - Tolerâncias `xtol = rtol = 1e-12`, `maxiter = 100`.
   - Convergência garantida dentro de cada intervalo com troca de sinal $g(a)g(b) < 0$;
     classificação `max`/`min` pelo sinal de $g$ nos extremos do intervalo (sem derivada 2ª).
   - Deduplicação de raízes em raio $10^{-9}$ e expansão automática da janela até `s = 50.0`
     se nenhum pico interior for encontrado em `s_max_search`.

## 3. Resumo de verificação numérica

- **17 / 17** testes unitários aprovados em execução direta (`Python 3.10.16`, `NumPy 1.26.3`,
  `SciPy 1.12.0`).
- Resíduos de LKC $\le 2.01 \times 10^{-14}\text{ A}$ e balanço de potência no estator
  $\le 1.46 \times 10^{-11}\text{ W}$.
- Erro relativo em $T_{\max}$ entre $1.16 \times 10^{-16}$ e $3.86 \times 10^{-16}$ (piso de
  máquina) e em $s_{\max}$ entre $1.07 \times 10^{-13}$ e $2.32 \times 10^{-11}$, em 4–9
  iterações de `brentq`.
- Teste sintético de 2 ramos em paralelo encontrou corretamente 2 máximos e 1 vale (`min`)
  sem alterar `torque_speed.py`.

## 4. Pontos específicos para revisão crítica

1. **Efeito de $|s|$ em $P_{cu2}$ para M11+:** verificar se a identidade $P_{cu2} = s P_{ag}$
   permanece válida para cada ramo individual em modo gerador ($s < 0$, quando $P_{ag} < 0$ e
   $P_{cu2} = s P_{ag} > 0$, consistente fisicamente!) e se há restrição quando $R_2(s)$ depender
   de $|s|$ via funções hiperbólicas ou de Bessel.
2. **Escopo da busca multimodal:** em `breakdown_torque`, se houver um pico local em
   $(0, s_{\mathrm{max\_search}}]$ e outro maior fora dessa janela, o loop não expande após
   encontrar o primeiro pico. Confirmar se a recomendação de `s_max_search >= 3.0` (ou busca
   adaptativa adicional para M11) é suficiente.
3. **Perdas rotacionais em $s = 1$:** `torque_shaft` retorna `None` quando $\omega_m = 0$ e
   $P_{\mathrm{rot}} > 0$ (pois perda constante em Watts implicaria torque infinito). Confirmar
   se esse contrato está alinhado com a convenção futura de relatórios e UI.
