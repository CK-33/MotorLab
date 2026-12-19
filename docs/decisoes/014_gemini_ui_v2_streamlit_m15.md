# Decisao 014 — Integracao da UI v2.0 no Streamlit polido (M15)

- **Status:** Aprovada por Italo (19/12/2026)
- **Base:** `main` em `7029729` (pos-M14, placar real 5/10)

## Contexto
O M14 fechou a comparacao cega v1 vs v2 no `WEG_11407291` com **5/10** (ganhos expressivos em `Ip/In`, `Cp/Cn` e `eta`, mas `INSUFICIENTE` em `s_max`, curva cega, `Cmin/Cn`, `I0` e `cos phi`). Avaliamos migrar a interface para NiceGUI ou FastAPI + React agora vs polir o Streamlit existente.

## Decisao
1. **Manter Streamlit polido para encerrar a v2.0** (`.streamlit/config.toml`, `@st.fragment`, CSS enxuto de badges e Plotly interativo com barras de erro), preservando os 25 testes de UI/explicacoes existentes e as 5 abas padrao.
2. **Isolar a logica de apresentacao v2** em `src/motorlab/ui/v2_panel.py` (sem importar `streamlit`) e os novos graficos em `app/charts_v2.py`.
3. **Preservar integridade de `explicacoes.py`**: manter exatamente os 12 IDs exigidos por `tests/test_explicacoes.py` e todas as equacoes em ASCII.
4. **Transparencia cientifica na UI**: exibir o snapshot real **5/10**, o aviso de subdeterminacao do `WEG_11407736`, a separacao `Treino` vs `Teste cego` e o envelope de sensibilidade (`+-1 %`).
5. **Adiar para v3**: eventual migracao de UI (NiceGUI ou FastAPI + React) e o refinamento do estimador 7c para o vale intermediario e `I0`/`cos phi`.

## Consequencias
- Entrega rapida e de baixo risco para concluir o ciclo M10–M15 da v2.0.
- Arquitetura `core <- machines <- app` permanece pronta para trocar a camada de UI no futuro sem tocar na fisica.
