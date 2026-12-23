# ADR 016 — Diagnostico Multimodal, Unicidade e Perdas Rotacionais `P_rot(P_n, p)` (M16)

- **Author:** Gemini
- **Date:** 2026-12-22
- **Status:** Proposed (local deploy pending)
- **Context:** A bateria real multifabricante (WEG W22 0,37–7,5 kW + ABB M3BP 37–75 kW) comprovou dois limites estruturais do pos-processamento da v2.0: (1) `argmax` unico mascara picos bimodais (`ABB 75 kW`: `0,569 -> 0,046`; `SYN_HIGH_45k_4P`: `67,20 p.p.`) e omite o indicador `n_acc/n_run` (`1/8` em ABB 37 e 75 kW/50 Hz); (2) assumir `P_rot = 0` penaliza `eta` em `+4,12%` (0,37 kW/6P) e `+7,07%` (0,75 kW/2P).
- **Decision:** Introduzir o modulo puro `diagnostics_v3.py` sem alterar `double_cage_7c.py`, `SingleCage`, `DoubleCage` ou qualquer criterio da ADR `011`. `estimate_rotational_loss_w(..., mode="auto")` e explicitamente rotulado como correlacao empirica assumida (com modo `"zero"` preservado e `"explicit"` para ensaio IEEE Std 112).
- **Rejected Alternatives:** Alterar silenciosamente `P_rot` dentro do `7c` sem antes medir lado a lado (postergado para M17).
- **Impact:** Zero quebra de compatibilidade; prepara M17 (`7d`) e M19 (dinamica acoplada a rede).
- **Verification:** `ruff check .`, `ruff format --check .`, `pytest -q tests/test_diagnostics_v3.py`, `pytest -q --collect-only` (`264` = `260 + 4`).
- **Next:** M17 (estimador `7d` com `partial_load_points` e ancora opcional de vale `C_min/s_min`).
- **Open uncertainties:** Coeficientes de `P_rot(P_n, p)` sao qualitativos ate calibracao com dados de ensaio IEEE Std 112.
