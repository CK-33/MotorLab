# ADR 026 — Contrato DTO puro em SI para o EngCalc v1 (M26)

- **Status:** Aceito (fechamento v3.1)
- **Base:** `d41550c` (M25 concluido)

## Contexto
Com `v3.0-alpha` (M16–M18), `v3.0-beta` (M19–M22) e `v3.1` (M23–M25) concluidos, e necessario consolidar uma fronteira limpa e versionada entre MotorLab e EngCalc v1 (etapas 1.3 dinamica de partida e 1.4 coordenacao de protecao), sem qualquer acoplamento com Streamlit/UI.

## Decisao
Criar `src/motorlab/integration/engcalc_contract.py` com:
- `ProvenancedQuantity(value, unit, origin, source, status, confidence)`.
- `StartingScenarioDTO` e `EngCalcHandoffDTO` (imutaveis, `frozen=True`, `to_dict()` / `to_json()`).
- Schema versionado `motorlab.engcalc_contract.v1`, preservando proveniencia e classificacao de queda de tensao (> 10% -> `warning`), margem termica a quente e capacidade do rotor.

## Limitacoes
- Nao substitui dados oficiais pendentes de catalogo (ex.: Siemens D 81.1 sem $I_0$ oficial permanece pendente ate obtencao da fonte).
