# Prompt de Deploy Local — Módulo 28 (Frontend React + Vite + TypeScript)

**Agente de validação/deploy:** Luna (com **Nemotron 3 Ultra** apenas se o Luna travar no `git commit`).
**Regra crítica:** **NÃO execute `git push`.** Apenas commit local em `main`.

## Passos obrigatórios

1. Confirme a base atual: `git status --short --branch` (esperado: `main` em `83971ea` ou mais recente).
2. Extraia `motorlab_modulo28.zip` para `$env:TEMP\m28_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M28.json` (`size_bytes` e `sha256`) **antes** de copiar. Se qualquer hash divergir, aborte.
4. Copie os arquivos validados para o repositório local (excluindo `node_modules` e `__pycache__`):
   - `MANIFEST_M28.json`
   - `frontend/package.json`, `frontend/tsconfig.json`, `frontend/vite.config.ts`, `frontend/index.html`
   - `frontend/src/main.tsx`, `frontend/src/styles.css`, `frontend/src/api.ts`, `frontend/src/App.tsx`, `frontend/src/components/SvgLineChart.tsx`
   - `docs/decisoes/028_gemini_frontend_react_m28.md`
   - `docs/PROMPT_DEPLOY_M28.md`
   - `docs/Mini_Relatorio_Cientifico_M28_MotorLab_v3.pdf`
5. Instale e compile o frontend (verifique se `node`/`npm` está instalado):
   - `cd frontend`
   - `npm install`
   - `npm run build` (esperado: build TypeScript + Vite concluído sem erros)
   - Volte à raiz do repo (`cd ..`).
6. Garanta que `frontend/node_modules/` e `frontend/dist/` **não** sejam commitados (adicione ao `.gitignore` apenas se ainda não estiverem ignorados).
7. Valide rapidamente o Python sem alterações:
   - `ruff check .`
   - `pytest -q --collect-only` (esperado: `298 tests collected`)
8. Remova `$env:TEMP\m28_extract` e mantenha `motorlab_modulo28.zip` **fora** do commit.
9. Faça `git add` apenas nos arquivos listados no passo 4 (e `.gitignore` se editado) e execute:
   - `git commit -m "feat(frontend): add dark React+Vite+TS UI for MotorLab v3.2 (M28)"`
   - **NÃO execute `git push`.**
10. Se o commit falhar por lock/permissão, reporte o estado e deixe o `git commit` para o **Nemotron 3 Ultra** concluir.
11. Para abrir o MotorLab v3.2 localmente depois do commit:
    - Terminal 1 (API): `uvicorn motorlab.api.app:app --reload --port 8000`
    - Terminal 2 (UI): `cd frontend && npm run dev` (abra `http://localhost:5173`).
12. Ao final, informe: hash do commit, resultado de `npm run build`, `ruff`/`pytest` e `git status --short --branch`.
