# ADR 025 — Saturacao Magnetica Nao Linear Xm(Im) (M25)

- **Status:** Aceito (v3.1)
- **Base:** `09b1b4e` (M24 concluido)

## Contexto
O circuito equivalente linear superestima $X_m$ sob sobretensao e subestima a corrente a vazio $I_0$ em regioes acima do joelho magnetico. O M25 introduz uma curva opcional suave $X_m(I_m)$ sem alterar os modelos lineares existentes.

## Decisao
Criar `src/motorlab/machines/induction/saturation.py` com:
- `SaturationCurve`: $X_m(I_m) = X_{m,\text{unsat}} / (1 + (I_m / I_{\text{sat}})^k)$ e calibrador `from_rated_point(...)`.
- `solve_saturated_operating_point(...)`: ponto fixo sub-relaxado ($\lambda=0{,}5$, `tol=1e-7`).
- `sweep_no_load_saturation(...)`: varredura comparativa $I_0$ linear vs. saturado.

## Limitacoes
- Nao acopla a saturacao das reatancias de dispersao ($X_1, X_2$) sob sobrecorrente de partida (escopo separado).
