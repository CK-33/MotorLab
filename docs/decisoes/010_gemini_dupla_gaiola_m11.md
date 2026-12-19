# ADR 010 — Modelo de Rotor de Dupla Gaiola Equivalente (`DoubleCage`, M11)

- **Status:** Proposto (aguardando revisão científica do Claude e aprovação final do Italo)
- **Data:** 2026-12-18
- **Autor:** Gemini (implementação)
- **Revisor previsto:** Claude (física, identificabilidade e invariantes)
- **Módulo:** M11 — `src/motorlab/machines/induction/rotor.py`

## 1. Contexto

O Módulo 10 introduziu o protocolo estrutural `RotorModel` e a classe `SingleCage` formulada em admitância $Y_r(s) = s / (R'_2 + j s X'_2)$, eliminando a singularidade em $s = 0$ e preservando compatibilidade com a v1. Contudo, a gaiola simples com parâmetros constantes subestima severamente a partida de motores de barras profundas / categoria N (no WEG W22 IR3 7,5 kW código 11407291: $C_p/C_n$ em −67% e $I_p/I_n$ em −28%, com pico deslocado de $s \approx 0{,}25$ para $s \approx 0{,}095$).

## 2. Decisão Técnica

Adicionar a classe imutável (`@dataclass(frozen=True)`) `DoubleCage` em `src/motorlab/machines/induction/rotor.py` e reexportá-la em `src/motorlab/machines/induction/__init__.py`, mantendo `RotorModel` e `SingleCage` intactos.

### 2.1. Formulação em Admitância

Todos os parâmetros são referidos ao estator:
- Gaiola externa (alta resistência, baixa reatância de dispersão):
  $$Y_o(s) = \frac{s}{R_o + j s X_o}$$
- Gaiola interna (baixa resistência, alta reatância de dispersão):
  $$Y_i(s) = \frac{s}{R_i + j s X_i}$$
- Admitância equivalente total (satisfaz `RotorModel`):
  $$Y_r(s) = Y_o(s) + Y_i(s)$$
- Derivada analítica exata:
  $$\frac{dY_r}{ds} = \frac{R_o}{(R_o + j s X_o)^2} + \frac{R_i}{(R_i + j s X_i)^2}$$

Em $s = 0$ (e $s = -0{,}0$, normalizado para $+0{,}0$ por `_coerce_slip`), $Y_o(0) = Y_i(0) = Y_r(0) = 0 + 0j$ exatos, sem `NaN` ou `Inf`.

### 2.2. Quebra de Simetria de Permutação

O modelo em paralelo é invariante à troca $(R_o, X_o) \leftrightarrow (R_i, X_i)$. Para eliminar não-identificabilidade por permutação no futuro estimador 7c (M13), `DoubleCage.__post_init__` impõe:

$$R_o > R_i > 0 \qquad \text{e} \qquad X_i > X_o \ge 0$$

Consequência física imediata: as constantes de tempo ficam estritamente ordenadas, $\tau_i = X_i/R_i > X_o/R_o = \tau_o$, garantindo dominância da gaiola interna em baixo escorregamento e redistribuição progressiva de corrente para a gaiola externa em alto escorregamento.

*Nota sobre $X_o \ge 0$:* permite o caso limite teórico $X_o = 0$ (redução assintótica exata para `SingleCage(R_i, X_i)` quando $R_o \to \infty$), mantendo a restrição estrita $X_i > X_o$.

### 2.3. Parâmetros Efetivos Sem Divisão por $s$

A impedância equivalente escalada $s / Y_r(s) = R_{\text{eff}}(s) + j s X_{\text{eff}}(s)$ é avaliada em forma algébrica fechada, válida inclusive em $s = 0$:

$$R_{\text{eff}}(s) = \frac{R_o R_i (R_o + R_i) + s^2 (R_o X_i^2 + R_i X_o^2)}{(R_o + R_i)^2 + s^2 (X_o + X_i)^2}$$

$$X_{\text{eff}}(s) = \frac{X_o R_i^2 + X_i R_o^2 + s^2 X_o X_i (X_o + X_i)}{(R_o + R_i)^2 + s^2 (X_o + X_i)^2}$$

Em $s = 0$, recupera-se exatamente o paralelo em corrente contínua $R_{\text{eff}}(0) = \frac{R_o R_i}{R_o + R_i}$ e $X_{\text{eff}}(0) = \frac{X_o R_i^2 + X_i R_o^2}{(R_o + R_i)^2}$.

### 2.4. Decomposição de Correntes e Perdas no Cobre

Fornece os métodos auxiliares:
- `branch_admittances(s) -> (Y_o, Y_i)`
- `branch_currents(v_gap, s) -> (I_o, I_i)` com $I_k = V_{\text{gap}} Y_k(s)$
- `branch_copper_losses(v_gap, s, phases=3) -> (P_rcl_o, P_rcl_i)` com $P_{\text{rcl},k} = m |I_k|^2 R_k$

Identidade conservativa verificada numericamente: $P_{\text{rcl},o} + P_{\text{rcl},i} = s P_{\text{ag}} = s \cdot m |V_{\text{gap}}|^2 \operatorname{Re}(Y_r(s))$.

## 3. Redução à Gaiola Simples e Limitações

- Como $R_o > R_i$ e $X_i > X_o$ impõem $\tau_i > \tau_o$, dois ramos finitos estritamente separados não degeneram identicamente em um `SingleCage` para todo $s$.
- A redução exata ocorre no limite assintótico $R_o \to \infty$, $X_o = 0$, onde $Y_r(s) \to Y_i(s)$. A perturbação residual em $R_{\text{eff}}(s)$ escala com $s^2 X_i^2 / R_o$ (para $R_o = 10^{12}\,\Omega$, $X_i = 1{,}6\,\Omega$ e $s = 2$: $\approx 1{,}01 \times 10^{-11}\,\Omega$).
- **Subdeterminação:** com 4 parâmetros de rotor em vez de 2, motores sem curva completa (como WEG W22 5,5 kW, código 11407736) ficam subdeterminados; isso será sinalizado explicitamente no M12/M13/M15.
- **Indutância mútua entre gaiolas:** não incluída neste modelo equivalente desacoplado (padrão de circuito equivalente clássico de dupla gaiola sem acoplamento mútuo explícito entre barras).

## 4. Verificação Executada

- **Testes unitários:** `tests/test_rotor_double_cage.py` — 13 funções `test_*` (22 execuções parametrizadas), cobrindo referência numérica, invariantes físicos (efeito pelicular, redistribuição de corrente, balanço de perdas por ramo) e redução assintótica para `SingleCage`.
- **Ambiente do sandbox:** `Python 3.11`, `NumPy 2.1.3`, `SciPy 1.15.2` (testado isoladamente sobre `rotor.py`; integração completa com `circuit.py`, `thevenin.py`, `torque_speed.py`, `ruff` e `pytest` deve ser validada no repositório local via `docs/PROMPT_DEPLOY_M11.md`).
