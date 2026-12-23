# Prompt de Deploy Local — Módulo 27 (FastAPI REST Backend)

**Agente de validação/deploy:** Luna (com **Nemotron 3 Ultra** apenas se o Luna travar no `git commit`).
**Regra crítica:** **NÃO execute `git push`.** Apenas commit local em `main`.

## Passos obrigatórios

1. Confirme a base atual:
   - `git status --short --branch` (esperado: `main` em `e32bf42` ou mais recente).
2. Extraia `motorlab_modulo27.zip` para uma pasta temporária (`$env:TEMP\m27_extract`).
3. Valide **todos** os arquivos listados em `MANIFEST_M27.json` conferindo `size_bytes` e `sha256` **antes** de copiar. Se qualquer hash divergir, aborte.
4. Copie os arquivos validados para o repositório local (excluindo `__pycache__`):
   - `MANIFEST_M27.json`
   - `src/motorlab/api/__init__.py`
   - `src/motorlab/api/schemas.py`
   - `src/motorlab/api/service.py`
   - `src/motorlab/api/app.py`
   - `tests/test_api.py`
   - `docs/decisoes/027_gemini_api_fastapi_m27.md`
   - `docs/PROMPT_DEPLOY_M27.md`
   - `docs/Mini_Relatorio_Cientifico_M27_MotorLab_v3.pdf`
5. Instale as dependências opcionais da API no `.venv` (caso ainda não estejam instaladas):
   - `python -m pip install "fastapi>=0.115" "uvicorn>=0.30" "pydantic>=2.7" "httpx>=0.27"`
   - (Opcional, sem alterar outros grupos do `pyproject.toml`) adicione `api = ["fastapi>=0.115", "uvicorn>=0.30", "pydantic>=2.7", "httpx>=0.27"]` em `[project.optional-dependencies]`.
6. Rode lint e formatação:
   - `ruff check .`
   - `ruff format --check .` (se precisar, rode `ruff format` apenas nos arquivos `.py` do M27 e revalide).
7. Rode os testes:
   - `pytest -q tests/test_api.py` (esperado: `4 passed`)
   - `pytest -q --ignore=tests/test_ui.py --ignore=tests/test_ui_catalog.py` (esperado: `279 passed`)
   - `pytest -q --collect-only` (esperado: `298 tests collected`)
8. Remova `$env:TEMP\m27_extract`. Mantenha `motorlab_modulo27.zip` **fora** do commit.
9. Faça `git add` apenas nos 9 arquivos do M27 (mais `pyproject.toml` se editado no passo 5) e execute:
   - `git commit -m "feat(api): add thin FastAPI REST backend for MotorLab v3.2 (M27)"`
   - **NÃO execute `git push`.**
10. Se o commit falhar por bloqueio transitório de lock/permissão, reporte o estado e deixe o `git commit` para o **Nemotron 3 Ultra** concluir.
11. Informe ao final: hash do commit, resultados de `ruff`, `pytest` e `git status --short --branch`.
