# ADR 029 — Paridade de UX com Streamlit, Guias por Página e Launcher 1-Clique (M29)

- **Data:** 2026-12-23
- **Autor:** Gemini (revisão a partir dos testes manuais do usuário + código Streamlit original)
- **Status:** Empacotado para deploy local

## Contexto
Após a subida local do M28 (`frontend/`), a revisão manual revelou lacunas importantes frente à versão Streamlit:
1. O fluxo exigia dois terminais manuais (`uvicorn` + `npm.cmd run dev`), gerando erros `HTTP 500:` vazios quando a API ainda estava offline.
2. Na tela *Motor & Estimação*, parâmetros de circuito equivalente e dados de placa apareciam juntos; o default de placa misturava MD-1 (8,5 kW) com dados WEG W22 (15 A), causando erro `HTTP 400`.
3. Faltava o painel completo de **Ponto de Operação** (12 grandezas, banner contextual, regiões sombreadas `Frenagem`/`Motor`/`Gerador`, tabela de perdas, `Relatório / Imprimir`).
4. Faltavam os 5 perfis de carga em *Simulação & Curvas* e *Partida Dinâmica & I²t*, além de rótulos em português claro e motivo explícito de reprovação térmica.
5. No *Laboratório Avançado*, trocar o seletor de modo `dq` não atualizava o rótulo do resultado anterior; na saturação, `sweep_no_load_saturation` retornava tupla `(i0_linear, i0_sat)`.
6. O guia *Como funcionamos* estava ausente/resumido.

## Decisões
1. **Launcher 1-clique (`Iniciar_MotorLab.bat`)**: FastAPI passa a servir `frontend/dist/` na porta `8000` com fallback SPA, eliminando a necessidade de dois terminais.
2. **Três novas rotas em `/api/v1`**:
   - `POST /api/v1/motors/operating-point` (12 KPIs + veredito + tabela de perdas);
   - `POST /api/v1/estimation/tests` (ensaios IEEE Std 112);
   - `POST /api/v1/reports/markdown` (relatório auditável + `@media print`).
3. **Fontes exclusivas de parâmetros**: sub-abas `Digitar valores`, `Calcular a partir de ensaios (IEEE 112)` e `Estimar a partir de placa / catálogo` com selos obrigatórios (`Medida`, `Inferida`, `Assumida`, `Calculada`).
4. **Guias por página**: `Como usar` + `Como funcionamos` ao final de cada uma das 5 telas, consumindo diretamente `motorlab.ui.explicacoes.SECTIONS`.
5. **Correção de saturação e `dqResultMode`**: desempacotamento correto da tupla `(i0_linear, i0_sat)` e travamento do modo exibido no resultado `dq`.
