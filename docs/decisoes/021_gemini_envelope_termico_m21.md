# ADR 021 — Envelope Termico de Partida e Exportacao de Protecao (M21)

- **Status:** Aceito (v3.0-beta)
- **Base:** `75dec3c` (M20 concluido)

## Contexto
O M19 e o M20 entregam as integrais $\int I^2 dt$ e a energia dissipada no rotor $E_{\text{rotor}}$, mas nao confrontam esses valores com os limites de rotor bloqueado do fabricante nem estruturam um contrato de exportacao para coordenacao de protecao (EngCalc 1.4).

## Decisao
Criar `src/motorlab/dynamics/thermal_envelope.py` (sem alterar M19/M20):
1. `ThermalLimits`: recebe $I_n$, $I_{\text{lr}}$, $t_{\text{frio}}$ e $t_{\text{quente}}$ (com `rotor_thermal_capacity_j` opcional — nunca inventado quando ausente).
2. `assess_thermal_envelope(...)`: classifica cada partida em `APROVADO`, `APROVADO_SO_FRIO` ou `REPROVADO`, calcula margens percentuais frio/quente e numero maximo de partidas consecutivas a frio.
3. `export_protection_bundle(...)`: gera payload `motorlab.protection_bundle.v1` JSON-serializavel com curva $I(t)$ subamostrada e limites $I^2 t$ para o EngCalc 1.4.

## Limitacoes
- A curva termica utiliza a aproximacao adiabatica classica $I^2 t = \text{cte}$ (sem resfriamento convectivo entre partidas consecutivas).
