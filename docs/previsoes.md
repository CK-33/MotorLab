# Previsões e Critérios de Aceitação — MotorLab v2

Ambiente local auditado (`.venv`, commit `c6def02`): **Python 3.13.0 | NumPy 2.5.5 | SciPy 1.18.1 | Matplotlib 3.11.2 | Plotly 7.2.0 | Streamlit 1.68.0 | pytest 9.2.0 | Ruff 0.17.7**.

## Status do Módulo 14 (Validação Cega v1 × v2)

| Critério (`WEG 11407291`) | Resultado v2 (7c cego, sandbox) | Limiar v2.0 | Status |
|---|---|---|---|
| $I_p / I_n$ | −6,6% (v1: −28%) | $\le 10\%$ | **APROVADO** |
| $C_p / C_n$ | +0,6% (v1: −67%) | $\le 10\%$ | **APROVADO** |
| $C_{\max} / C_n$ | +3,4% | $\le 5\%$ | **APROVADO** |
| Posição do pico ($s_{\max}$) | 0,170 (erro 8,0 p.p.; v1: ~0,095) | $\le 5$ p.p. | **INSUFICIENTE** |
| Conjugado mínimo ($C_{\min}/C_n$) | 2,61 (erro +0,56 pu vs. 2,05) | $\le 0{,}20$ pu | **INSUFICIENTE** |
| Pontos de curva (torque) | erro máx +1,04 pu ($n/n_s=0{,}41$) | $\le 0{,}20$ pu | **INSUFICIENTE** |
| `WEG 11407736` (5,5 kW) | Sem curva completa | Flag explícita | **SUBDETERMINADO** |

*(Os erros exatos de degradação nominal vs. v1 serão gravados localmente em `docs/relatorio_validacao.md` ao rodar `python scripts/validacao.py`.)*

## Critérios de Entrada para o Módulo 15 (Integração UI Streamlit)

1. Preservar `core ← machines ← app` e integridade de `tests/test_explicacoes.py` (referências válidas + LaTeX 100% ASCII e balanceado).
2. Exibir na UI seletor de rotor (`SingleCage` × `DoubleCage`), bandas de incerteza, pontos de catálogo com barras de erro, separação visual treino/teste e aviso automático de **subdeterminação** para motores como `WEG 11407736`.
3. Declarar honestamente em `ui/explicacoes.py` os limites encontrados no M14 (partida aprovada vs. vale intermediário insuficiente apenas com escalares).
