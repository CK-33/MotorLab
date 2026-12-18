# MotorLab — Status de Desenvolvimento (v1 + Roadmap v2)

## Estado da v1 (consolidado)

- Núcleo de máquina de indução trifásica com parâmetros constantes (`CircuitParameters`, `InductionMotor`, `Supply`), balanço completo de perdas (`losses.py`), partida (`starting.py`), análise de carga (`core/operating.py`), estimadores de ensaios/catálogo (`from_tests.py`, `from_catalog.py`, `refine.py`), relatórios e UI Streamlit com seção auditável `"Como funcionamos?"`.
- Suíte legada da v1: **186 testes automatizados** aprovados (`pytest -q`).

## Roadmap v2 (Módulos 10 a 18)

| Módulo | Escopo principal | Status |
| --- | --- | --- |
| **M10** | Abstração de rotor via admitância $Y_r(s)$, `SingleCage`, Thévenin, solver nodal e busca de extremos (`brentq`) | **Integrado e verificado** |
| **M11** | Modelos de rotor dependentes de escorregamento: dupla gaiola / barra profunda | Pendente (próximo) |
| **M12** | Ingestão e validação contra curvas de catálogo | Pendente |
| **M13** | Refinamento robusto / estimação de parâmetros para v2 | Pendente |
| **M14–M18** | Perfis dinâmicos de carga, auditoria/UI ("Como funcionamos?") e empacotamento final v2 | Planejado |

## Entregáveis do M10

- `src/motorlab/machines/induction/__init__.py`
- `src/motorlab/machines/induction/rotor.py` (`RotorModel`, `SingleCage`)
- `src/motorlab/machines/induction/thevenin.py` (`TheveninEquivalent`, `compute_thevenin` + compatibilidade v1)
- `src/motorlab/machines/induction/circuit.py` (`InductionCircuitParams`, `OperatingPoint`, `solve_operating_point`, `solve_sweep`, `solve_equivalent_circuit_v1`, `verify_power_balance` + compatibilidade v1 via `solve_point` delegando a $Y_r(s)$)
- `src/motorlab/machines/induction/torque_speed.py` (`build_hybrid_slip_grid`, `quotient_rule_derivative_numerator`, `find_stationary_extrema`, `breakdown_torque`, `starting_torque`, `torque_speed_curve` + adaptadores v1 `sync_omega`, `torque_of_speed`)
- `tests/test_rotor_single_cage.py` (17 casos unitários)
- `docs/decisoes/009_gemini_admitancia_rotor_m10.md`
- `docs/previsoes.md`
- `docs/relatorio_m10_revisao_claude.md`
- `MANIFEST_M10.json`

## Conciliação local e desvios documentados na integração

1. **Preservação da API v1 nos módulos compartilhados:** os módulos da v1 (`losses.py`, `operating_point.py`, `starting.py`, `estimation/from_catalog.py`, `report/`, `validation/`, `ui/explicacoes.py`, `app/`) e seus 186 testes utilizam `circuit.solve_point` (com `CircuitPoint`, `slip_from_speed`, `speed_from_slip`, `rotor_frequency`), `thevenin.{thevenin_equivalent,thevenin_torque,max_torque,starting_torque}` e `torque_speed.{sync_omega,torque_of_speed}`. Essas interfaces foram mantidas em coexistência com todas as novas APIs do M10, com `solve_point` e `thevenin_torque` delegando internamente à formulação $Y_r(s)$ (`SingleCage` + `solve_operating_point`/`solve_sweep` + `compute_thevenin`).
2. **Assinatura de `solve_equivalent_circuit_v1`:** mantida exatamente como especificada no M10 (`v_phase_v, freq_hz, poles, r1_ohm, x1_ohm, r2_ohm, x2_ohm, xm_ohm, slip, rc_ohm=None, p_rot_w=0.0`), enquanto o adaptador para `InductionMotor`/`Supply` permanece em `solve_point`.
3. **Verificação local:** `ruff check src tests`, `ruff format --check src tests` e `pytest -q` (186 testes v1 + 17 testes M10 = 203 testes).
