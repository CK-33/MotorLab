# ADR 019 — Dinamica Eletromecanica Acoplada a Rede (M19)

- **Author:** Gemini
- **Date:** 2026-12-23
- **Status:** Proposed (local deploy pending)
- **Context:** Abre a fase `v3.0-beta` de simulacao dinamica e destrava a integracao `1.3` dinamica do **EngCalc v1**. O calculo de partida anterior operava sob tensao fixa nos terminais, ignorando a queda `dV(t)` provocada pela corrente de partida no alimentador (rede + transformador + cabo).
- **Decision:** Criar a nova camada `src/motorlab/dynamics/` com `electromechanical.py` resolvendo o divisor de tensao fasorial exato a cada passo do integrador `scipy.integrate.solve_ivp(method="RK45")` com deteccao de evento (`target_speed_ratio`), deteccao de travamento (`stalled`), integral `I^2t` e energia dissipada no rotor. Compativel com qualquer `RotorModel` (`SingleCage`, `DoubleCage`, `DeepBarContinuous`).
- **Rejected Alternatives:** Aproximacao simplificada `T ~ V^2` com `dV` fixo (subestima o acoplamento em alimentadores fracos).
- **Impact:** Zero quebra de compatibilidade com v1/v2; base direta para `M20` (metodos de partida no tempo) e `M21` (`I^2t` / rotor bloqueado).
- **Verification:** `ruff check .`, `ruff format --check .`, `pytest -q tests/test_electromechanical.py`, `pytest -q --collect-only` (`274` = `271 + 3`).
- **Next:** M20 (`dynamics/starting_methods.py`: DOL, Y-D, autotransformador e soft-starter).
- **Open uncertainties:** Transitorios subciclo (assimetria CC de inrush e comutacao Y-D) ficam para `M22` (`dq` 5a ordem).
