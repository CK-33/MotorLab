# ADR 020 — Metodos de Partida Acoplados ao Alimentador (M20)

- **Status:** Aceito (v3.0-beta)
- **Base:** `0bd29d0` (M19 concluido)

## Contexto
O M19 estabeleceu a dinamica eletromecanica acoplada ao alimentador para partida direta (DOL). Para analise real de instalacoes (e alimentacao do EngCalc 1.3), e necessario comparar partidas com tensao reduzida no mesmo motor, mesma carga e mesma impedancia de alimentador.

## Decisao
Criar `src/motorlab/dynamics/starting_methods.py` mantendo `electromechanical.py` intacto, com quatro configuracoes tipadas:
1. `DOLConfig`: partida direta de referencia.
2. `StarDeltaConfig`: impedancia equivalente na linha $3 Z_m(s)$ durante a etapa Y, comutando para $\Delta$ por `switch_speed_ratio` ou `switch_time_s`.
3. `AutotransformerConfig`: impedancia refletida $Z_m(s)/a^2$ ao primario na etapa de tap reduzido $a$, distinguindo `i_line_a` e `i_motor_a`.
4. `SoftStarterConfig`: rampa linear de tensao `v_init_pu -> 1.0` com limitacao opcional de corrente (`current_limit_a`).

Todas as formulas preservam `v_bus_pu = 1.0` exato quando `feeder.z_total == 0j`.

## Limitacoes
- Nao modela transitorio subciclo de comutacao Y-Delta nem harmonicos de tiristores do soft-starter (o transitorio `dq` sera tratado no M22).
