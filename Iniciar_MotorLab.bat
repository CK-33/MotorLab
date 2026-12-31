@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PORT=8001"

if not exist ".venv\Scripts\uvicorn.exe" (
    echo [ERRO] Ambiente virtual .venv nao encontrado em %cd%
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo Compilando frontend React pela primeira vez...
    pushd frontend
    call npm.cmd run build
    popd
)

echo Iniciando MotorLab v3.2 em http://127.0.0.1:%PORT% ...
start "" cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:%PORT%"
".venv\Scripts\uvicorn.exe" motorlab.api.app:app --host 127.0.0.1 --port %PORT%
