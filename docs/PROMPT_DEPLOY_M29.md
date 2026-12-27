# Prompt de Deploy Local — MotorLab v3.2 (Módulo 29)

Execute o deploy local do **Módulo 29 (`motorlab_modulo29.zip`)** no repositório `C:\Users\GalaxyBook4\Documents\Projetos de Maluco\MotorLab`.

**Regras obrigatórias:**
- **NÃO execute `git push`.**
- **NÃO execute `git reset`, `git clean` ou comandos destrutivos.**
- Preserve exclusões/ZIPs preexistentes (`MANIFEST_M19.json`–`MANIFEST_M25.json`, `motorlab_modulo26.zip`, `motorlab_modulo27.zip`, `motorlab_modulo28.zip`).
- Use **sempre `npm.cmd`** (nunca `npm` puro) no Windows PowerShell.

## Passos
1. Verifique o estado inicial com `git status --short --branch` e `git log -n 3 --oneline`.
2. Extraia `motorlab_modulo29.zip` para `$env:TEMP\m29_extract`.
3. Valide **todos** os arquivos listados em `MANIFEST_M29.json` conferindo `size_bytes` e `sha256`. Pare imediatamente se houver divergência.
4. Copie os arquivos validados para a raiz do repositório (preservando a estrutura de pastas: `Iniciar_MotorLab.bat`, `src/motorlab/api/*`, `tests/test_api.py`, `frontend/*`, `docs/*`).
5. No diretório `frontend\`, execute:
   ```powershell
   npm.cmd run build
   ```
   (Se necessário instalar dependências ausentes, rode `npm.cmd install` primeiro.) Confirme que `frontend\dist\index.html` foi gerado sem erros de TypeScript ou Vite.
6. Na raiz do repositório, execute as validações Python:
   ```powershell
   .\.venv\Scripts\ruff.exe check src/motorlab/api tests/test_api.py
   .\.venv\Scripts\pytest.exe tests/test_api.py -q
   ```
7. Remova `$env:TEMP\m29_extract`.
8. Faça `git add` apenas dos arquivos do M29 (`Iniciar_MotorLab.bat`, `MANIFEST_M29.json`, `src/motorlab/api/`, `tests/test_api.py`, `frontend/`, `docs/decisoes/029_gemini_paridade_ux_launcher_m29.md`, `docs/PROMPT_DEPLOY_M29.md`, `docs/Mini_Relatorio_Cientifico_M29_MotorLab_v3.pdf`) e commit local:
   ```powershell
   git commit -m "feat(ui,api): full Streamlit parity, per-page guides and 1-click launcher (M29)"
   ```
   *(Se ocorrer `Permission denied` em `.git/index.lock`, pare sem apagar o lock, reporte o estado e peça para o agente Nemotron 3 Ultra concluir o commit.)*
9. Após o commit, valide rapidamente que `Iniciar_MotorLab.bat` existe na raiz e reporte o resumo final dos testes e do build. **Não faça push.**
