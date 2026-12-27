# ADR 028 — Frontend Dark Repaginado em React + Vite + TypeScript (MotorLab v3.2, M28)

- **Status:** Aceito (Módulo 28)
- **Data:** 2026-12-23
- **Base local:** `83971ea` (M27 FastAPI concluído; `298` testes coletados)

## Contexto
Com a camada REST FastAPI (`/api/v1/*`) validada no M27, o usuário solicitou repaginar todas as telas do MotorLab em dark mode moderno preservando integralmente o conteúdo existente (estimação v1/v2/v3, curvas, partida dinâmica acoplada ao alimentador, envelope térmico $I^2t$, transitório `dq`, `R(T)`, `V/f`, `Xm(Im)`, contrato EngCalc v1 e guia metodológico).

## Decisão
1. Criar `frontend/` com **React 18 + Vite 6 + TypeScript 5**, sem bibliotecas pesadas de gráficos (componente `SvgLineChart` próprio responsivo e dark-native), minimizando risco de conflito no `npm install`.
2. Configurar proxy `/api -> http://127.0.0.1:8000` em `vite.config.ts` para desenvolvimento local fluido sem problemas de CORS.
3. Organizar o acervo completo em 5 telas com estado compartilhado de motor/preset:
   - **Motor & Estimação**
   - **Simulação & Curvas**
   - **Partida Dinâmica & $I^2t$** (incluindo `R(T)` frio vs. quente)
   - **Laboratório Avançado** (`dq`, `V/f`, `Xm(Im)`)
   - **EngCalc v1 & Guia** (preview/download JSON + "Como Funcionamos")
4. Manter o backend Python e o Streamlit intactos durante a revisão visual do usuário.
