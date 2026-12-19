# Previsões e Critérios de Aceitação — MotorLab v2

Ambiente local auditado (`.venv`, commit `98691bd`): **Python 3.13.0 | NumPy 2.5.5 | SciPy 1.18.1 | Matplotlib 3.11.2 | Plotly 7.2.0 | Streamlit 1.68.0 | pytest 9.2.0 | Ruff 0.17.7**.

## Status do Módulo 13 (Estimador 7c — Dupla Gaiola)

| Critério | Meta | Resultado | Situação |
|---|---|---|---|
| Perda robusta | `least_squares(method="trf", loss="soft_l1", f_scale=1.0)` | Implementado | Atendido (sandbox) |
| Prior suave $X_1/X_{\text{eff}}(0)$ | $\lambda = 0{,}05$ em torno de $1{,}0$ | Implementado e testado (toggle on/off) | Atendido (sandbox) |
| Quebra de simetria + piso $X_o$ | Folgas positivas; $X_o \ge 0{,}01\,\Omega$ | Garantido por construção | Atendido (sandbox) |
| Bandas de incerteza | *Multi-start* determinístico + sensibilidade $\pm 1\%$ | Envelope contém ótimo em todos os 7 params | Atendido (sandbox) |
| Anti-vazamento | `BlindSplit.assert_no_leakage` obrigatório | Implementado | Atendido (sandbox) |
| Round-trip sintético | Resíduos escalares $< 5\%$ | `cost = 0,000e+00` (`6/6` convergidos) | Atendido (sandbox) |
| `ruff` e `pytest` completos | Sem regressão sobre `248` testes | Pendente de execução local | Aguardando deploy |

## Critérios de Entrada para o Módulo 14 (`scripts/validacao.py` → `docs/relatorio_validacao.md`)

1. Rodar estimador **v1** e **v2 (7c)** lado a lado sobre o motor oficial **`WEG 11407291`** usando **exclusivamente** treino permitido pelo `BlindSplit`.
2. Avaliar **contra o teste cego** (`torque_points`, `current_points`, `c_min_pu`, `peak_slip_range`) aplicando estritamente `DEFAULT_ACCEPTANCE_V2` (ADR 011).
3. Reportar explicitamente **aprovado** ou **insuficiente** por critério, sem flexibilizar metas.
4. Registrar explicitamente `WEG 11407736` como **subdeterminado** para dupla gaiola.
