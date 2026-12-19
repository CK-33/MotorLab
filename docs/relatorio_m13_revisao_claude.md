# Mini-Relatório Científico — Módulo 13 (Estimador 7c — Dupla Gaiola)

- **Projeto:** MotorLab v2
- **Módulo:** M13 — `src/motorlab/machines/induction/estimation/double_cage_7c.py`
- **Autor:** Gemini (sob governança de Italo Gustavo Souza)
- **Revisão independente solicitada:** Claude
- **Data:** 2026-12-19
- **ADR associada:** `docs/decisoes/012_gemini_estimador_7c_dupla_gaiola_m13.md`

## 1. Objetivo e Escopo

Estimar $(R_1, X_1, X_m, R_o, X_o, R_i, X_i)$ para o modelo `DoubleCage` usando **exclusivamente** os escalares de treino validados por `BlindSplit.assert_no_leakage`, sem modificar `refine.py` nem outros módulos da v1/M10/M11/M12.

## 2. Formulação Numérica

1. **Vetor de resíduos normalizados:** erros relativos $(y_{\text{pred}}/y_{\text{target}}) - 1$ em $I_n$, $\cos\varphi_n$, $P_n$, $\eta_n$, $I_0$, $I_p/I_n$, $C_p/C_n$, $C_{\text{máx}}/C_n$ (e eventuais pontos de carga parcial), mais prior suave $\sqrt{0{,}05}\,(X_1 / X_{\text{eff}}(0) - 1{,}0)$.
2. **Reparametrização por folgas positivas:** $\Delta R_o = R_o - R_i > 0$ e $\Delta X_i = X_i - X_o > 0$, com $X_o \ge 0{,}01\,\Omega$, convertendo restrições lineares acopladas em *box bounds* simples.
3. **Otimização robusta:** `scipy.optimize.least_squares` com método TRF (*Trust Region Reflective*), `loss="soft_l1"`, `f_scale=1.0`, `x_scale="jac"`.
4. **Cálculo rápido de $C_{\text{máx}}$:** avaliação nodal vetorizada em grade híbrida log-linear (40 pontos log em $[10^{-3}, 0{,}1]$ + 90 pontos lineares em $[0{,}105, 1{,}0]$).
5. **Bandas de incerteza:** *multi-start* determinístico (`seed=42`, `n_starts=8`, corte de custo $1{,}15\,c_{\text{best}}$) + sensibilidade $\pm 1\%$ em `ip_in`, `cp_cn`, `cmax_cn` e `i0_a`.

## 3. Técnicas Computacionais e Matemáticas Utilizadas

- **Trust Region Reflective (TRF) com `soft-L1`:** minimização robusta de mínimos quadrados não lineares com limites de caixa e escalonamento automático pelo Jacobiano (`x_scale="jac"`).
- **Reparametrização por folgas estritamente positivas:** garante quebra de simetria $R_o > R_i > 0$ e $X_i > X_o \ge 0{,}01\,\Omega$ em cada iteração viável sem penalidades artificiais.
- **Regularização Tikhonov suave (prior em $X_1/X_{\text{eff}}(0)$):** reduz colinearidade entre dispersões de estator e rotor quando apenas dados escalares estão disponíveis.
- **Amostragem *multi-start* determinística + análise de sensibilidade local ($\pm 1\%$):** captura não-unicidade e degenerescência sem assumir linearidade Gaussiana do Jacobiano.
- **Solver nodal em admitância vetorizada + grade híbrida log-linear:** reutiliza a formulação livre de singularidade em $s=0$ do M10/M11.

## 4. Achado Empírico de Identificabilidade (Round-Trip Sintético)

No teste com motor sintético (380 V, 60 Hz, 4P, `r1=0,65`, `x1=1,35`, `xm=36,0`, `DoubleCage(2,40, 0,45, 0,55, 1,80)`):
- `cost = 0,000e+00`, `6/6` *multi-starts* convergidos, todos os resíduos escalares zerados.
- Envelopes (`multi-start` + $\pm 1\%$): `r1` `[0,6393; 0,6608]`, `x1` `[1,2673; 1,2948]`, `xm` `[35,7258; 36,4199]`, `r_i` `[0,5353; 0,5513]`, `x_i` `[1,7835; 1,9107]`, **`r_o` `[2,4228; 2,7956]`**, **`x_o` `[0,4422; 0,6586]`**.
- **Interpretação:** a gaiola externa apresenta maior incerteza relativa que a interna e o estator quando ajustada apenas com escalares — validando diretamente a necessidade do teste cego contra curvas no M14.

## 5. Pontos para Revisão do Claude

1. Verificar se o peso do prior $\lambda = 0{,}05$ e o piso $X_o \ge 0{,}01\,\Omega$ produzem comportamento fisicamente razoável no motor real WEG `11407291` (a ser avaliado no M14).
2. Confirmar se o *cálculo rápido* de $C_{\text{máx}}$ em 130 pontos deve ser refinado com `breakdown_torque` (`brentq`) apenas na pós-validação do melhor candidato no M14.
