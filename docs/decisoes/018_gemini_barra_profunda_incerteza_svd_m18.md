# ADR 018 — Barra Profunda Continua `R2(s), X2(s)` e Incerteza SVD (M18)

- **Author:** Gemini
- **Date:** 2026-12-23
- **Status:** Proposed (local deploy pending)
- **Context:** Fechando a fase `v3.0-alpha`, faltavam duas pecas do roadmap: (1) um modelo alternativo continuo de barra profunda com apenas 3 parametros fisicos para comparar contra `DoubleCage` (4 parametros); e (2) um estimador de covariancia/colinearidade via Jacobiana SVD para substituir o envelope fixo `+-1%` quando `Ro/Ri` e mal condicionado.
- **Decision:** Adicionar `deep_bar.py` (`DeepBarContinuous`, aderente ao protocolo `RotorModel`, com serie de Taylor para `xi < 0.05` e forma assintotica para `xi > 20`) e `uncertainty_v3.py` (`finite_diff_jacobian` + `compute_jacobian_uncertainty` via SVD truncada).
- **Rejected Alternatives:** Inversao direta de `(J^T J)^-1` (falha numericamente sob colinearidade severa).
- **Impact:** Zero quebra de compatibilidade; encerra a trilha `v3.0-alpha` (M16–M18) e prepara o inicio imediato de **M19** (dinamica eletromecanica acoplada a rede).
- **Verification:** `ruff check .`, `ruff format --check .`, `pytest -q tests/test_deep_bar_and_uncertainty_v3.py`, `pytest -q --collect-only` (`271` = `267 + 4`).
- **Next:** M19 (`dynamics/electromechanical.py`).
- **Open uncertainties:** Calibracao comparativa `DeepBarContinuous x DoubleCage` em curva digitalizada (M26).
