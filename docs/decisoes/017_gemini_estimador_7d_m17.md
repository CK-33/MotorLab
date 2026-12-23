# ADR 017 — Estimador `7d` com `P_rot(P_n, p)`, Carga Parcial e Ancora de Vale (M17)

- **Author:** Gemini
- **Date:** 2026-12-23
- **Status:** Proposed (local deploy pending)
- **Context:** Apos o diagnostico `M16` (`51f88cc`), e necessario avaliar lado a lado contra `7c` o impacto de: (1) incluir `P_rot(P_n, p)` nos motores pequenos/2P; (2) consumir pontos de carga parcial (50%/75%) publicados em folhas oficiais ABB/WEG; e (3) oferecer modo **opcional e rotulado** com ancora de vale (`C_min/s_min`), mantendo o modo placa pura intacto.
- **Decision:** Adicionar `double_cage_7d.py` como camada aditiva sobre `double_cage_7c.py` e `diagnostics_v3.py`. O modo `calibrated_with_cmin` nunca altera o resultado oficial `plate_only` nem relaxa a ADR `011`.
- **Rejected Alternatives:** Alterar `double_cage_7c.py` diretamente (quebraria reprodutibilidade do placar M14 `5/10`).
- **Impact:** Zero quebra de compatibilidade; destrava comparacao controlada `7c x 7d x 7d+Cmin`.
- **Verification:** `ruff check .`, `ruff format --check .`, `pytest -q tests/test_double_cage_7d.py`, `pytest -q --collect-only` (`267` = `264 + 3`).
- **Next:** M18 (incerteza estatistica via Jacobiana/bootstrap + modelo continuo de barra profunda `R2(s), X2(s)`).
- **Open uncertainties:** Quando ha `C_min` muito proximo de `C_max`, a ponderacao `valley_anchor.weight` deve ser auditada contra pontos intermediarios cegos.
