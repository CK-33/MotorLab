# Previsões e Critérios de Aceitação — MotorLab v2

Ambiente local auditado (`.venv`, commit `ddc8217`): **Python 3.13.0 | NumPy 2.5.5 | SciPy 1.18.1 | Matplotlib 3.11.2 | Plotly 7.2.0 | Streamlit 1.68.0 | pytest 9.2.0 | Ruff 0.17.7**.

## Status do Módulo 12 (Curvas de Catálogo e Split Cego)

| Critério | Meta | Resultado | Situação |
|---|---|---|---|
| Armazenamento em `src/` | `@dataclass(frozen=True)` em `validation/catalog_curves.py` | Implementado | Atendido (sandbox) |
| Registro de referência | Exatamente `11407291`, `11407736`, `MD-1` | 3 motores | Atendido (sandbox) |
| Sinalização de subdeterminação | `11407736` e `MD-1` marcados como `True` | `True` / `11407291` `False` | Atendido (sandbox) |
| Prevenção de *data leakage* | Bloquear qualquer chave de `FORBIDDEN_TEST_KEYS` | `ValueError` em 100% dos casos | Atendido (sandbox) |
| Limiares v2.0 formalizados | Aprovados por Italo (ADR 011) | `DEFAULT_ACCEPTANCE_V2` | Atendido (sandbox) |
| `ruff` e `pytest` completos | Sem regressão sobre `225` testes | Pendente de execução local | Aguardando deploy |

## Critérios de Entrada para o Módulo 13 (Estimador 7c)

1. **Restrição estrita de dados:** consumir exclusivamente chaves de `DEFAULT_TRAIN_KEYS` e validar com `BlindSplit.assert_no_leakage(...)` antes de otimizar.
2. **Parâmetros e função objetivo (requer ADR 012):** definir em nota de decisão peso/forma funcional do *prior* suave em $X_1/X'_2$, pesos dos resíduos, parâmetro de escala da perda robusta *soft-L1*, piso $X_{o,\min} > 0$ nas *bounds* do otimizador e método de bandas de incerteza (*multi-start* + sensibilidade ±1% vs. Jacobiano/Monte Carlo).
3. **Meta para o M14:** comparar v1 × v2 usando exatamente `DEFAULT_ACCEPTANCE_V2` ($\le 10\%$ em $I_p/I_n$ e $C_p/C_n$, $\le 5\%$ em $C_{\text{máx}}/C_n$, $\le 5$ p.p. em $s_{\text{máx}}$, $\le 0{,}20$ pu nos pontos de curva e $C_{\text{mín}}$, $\le 1$ p.p. de degradação relativa à v1 nos nominais/$I_0$/$\cos\varphi$/$\eta$).
