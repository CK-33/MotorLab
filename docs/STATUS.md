# MotorLab — STATUS

- **Versao:** v2.0 (M15 entregue em pacote — aguardando deploy local)
- **Base local:** `main` em `7029729` (`[ahead 2]` de `origin/main`, sem `git push`)
- **Testes:** `256` coletados antes do M15 (`237` nao-UI + `19` UI/catalogo; `6` explicacoes); `+4` em `tests/test_ui_v2.py`
- **Lint:** `ruff check .` e `ruff format --check .` limpos (84 arquivos antes do M15)

## Modulos v2.0
- M10 (`875e461`): `RotorModel`, `SingleCage`, solver nodal e extremos
- M11 (`ddc8217`): `DoubleCage` com quebra de simetria (`Ro > Ri`, `Xi > Xo`)
- M12 (`98691bd`): `CatalogCurves`, `BlindSplit`, limiares ADR `011`
- M13 (`c6def02`): estimador `double_cage_7c.py` (`soft_l1`, multi-start, envelope)
- M14 (`7029729`): `scripts/validacao.py` -> placar real **5/10** no `WEG_11407291`
- M15 (este pacote): `.streamlit/config.toml`, `v2_panel.py`, `app/charts_v2.py`, `tests/test_ui_v2.py`

## Proximos passos
- Bateria multimotores (reais de folhas oficiais + sintetica) para fechamento da v2.0
- v3: refinamento do vale/`I0`/`cos phi` e avaliacao de UI (NiceGUI ou FastAPI+React)
