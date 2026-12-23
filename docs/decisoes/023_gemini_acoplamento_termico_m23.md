# ADR 023 — Acoplamento Termico R(T) (M23)

- **Status:** Aceito (v3.1)
- **Base:** M22 validado (`283` testes coletados, commit pendente de lock `.git/index.lock`)

## Contexto
Com a camada dinamica `v3.0-beta` fechada (M19–M22), a fase `v3.1` adiciona fisica operacional. Na pratica, resistencias medidas a frio (20/25 C) aumentam ~35–42% em regime nominal classe F (115 C), alterando corrente de partida, conjugado acelerador e tempo de partida.

## Decisao
Criar `src/motorlab/machines/induction/thermal_resistance.py` com:
- Constantes IEEE Std 112 / IEC 60034-1 (`T_k = 234.5 C` cobre, `225.0 C` aluminio).
- Ajuste independente de estator e rotor (`adjust_stator_rotor_resistances`).
- Geracao de `MotorDynamicSpec` corrigido em temperatura (`build_dynamic_spec_at_temperature`) e comparador direto frio vs quente (`compare_cold_vs_hot_start`).

## Limitacoes
- A temperatura e considerada constante durante a partida (sem EDO termica transitoria distribuida).
