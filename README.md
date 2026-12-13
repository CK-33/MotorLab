# MotorLab

Simulador de máquinas elétricas em Python.

## Convenções do projeto

- Unidades no Sistema Internacional (SI) internamente.
- Type hints obrigatórios no código-fonte e testes.
- `ruff` para linting e formatação.
- `pytest` como suíte de testes.
- Decisões de arquitetura documentadas em [ARCHITECTURE.md](ARCHITECTURE.md).

## Estrutura

```text
MotorLab/
├── src/motorlab/       # Código-fonte do pacote
├── tests/              # Testes automatizados (pytest)
├── docs/               # Documentação técnica
├── examples/           # Scripts de exemplo
├── ARCHITECTURE.md     # Fonte da verdade arquitetural
└── pyproject.toml      # Metadados e configuração de ferramentas
```

## Ambiente de desenvolvimento (Windows / PowerShell)

Com `uv`:

```powershell
uv sync --extra dev
uv run pytest
uv run ruff check .
```

Com `venv` padrão:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pytest
ruff check .
```

## Como rodar o app

```powershell
pip install -e ".[dev,app]"
streamlit run app/streamlit_app.py
```
