# ADR 027 — Camada HTTP REST Fina em FastAPI (MotorLab v3.2, M27)

- **Status:** Aceito (Módulo 27)
- **Data:** 2026-12-23
- **Base local:** `e32bf42` (M26 concluído; `294` testes coletados)

## Contexto
O usuário decidiu pular diretamente para **FastAPI + React** (v3.2), repaginando toda a camada visual sem perder nenhum conteúdo existente do MotorLab (estimação v1/v2/v3, curvas, partida acoplada ao alimentador, envelope térmico I²t, transitório `dq`, `R(T)`, `V/f`, saturação `Xm(Im)`, contrato EngCalc v1 e textos de metodologia).

## Decisão
1. Criar `src/motorlab/api/` como adaptador **fino e sem Streamlit**, reutilizando diretamente `motorlab.ui.model`, `motorlab.dynamics.*`, `motorlab.machines.induction.*`, `motorlab.integration.engcalc_contract` e `motorlab.validation.*`.
2. Expor todas as rotas sob `/api/v1/` com CORS habilitado para o servidor de desenvolvimento Vite (`localhost:5173` / `127.0.0.1:5173`).
3. Não modificar nenhum arquivo existente do núcleo ou do Streamlit neste módulo; a instalação das dependências `fastapi`, `uvicorn` e `httpx` fica isolada como extra opcional `api` no `pyproject.toml`.
4. Proteger `tests/test_api.py` com `pytest.importorskip("fastapi")` e `pytest.importorskip("httpx")` para não quebrar ambientes sem o extra `api` instalado.

## Consequências
- `M28 (React + Vite + TypeScript)` pode consumir `/api/v1/*` imediatamente via OpenAPI (`/docs`).
- Todos os cálculos permanecem em uma única fonte de verdade (`motorlab`), preservando proveniência e guardas numéricos (ex.: `SingleCage(r2_ohm=..., x2_ohm=...)` e `feeder.z_total == 0j -> v_t_pu = 1.0`).
