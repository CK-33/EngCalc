@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\uvicorn.exe" (
  echo Nao encontrei .venv\Scripts\uvicorn.exe.
  echo Crie o ambiente virtual e instale as dependencias do projeto primeiro.
  pause
  exit /b 1
)

if not exist "web\node_modules\.bin\vite.cmd" (
  echo Nao encontrei as dependencias do frontend em web\node_modules.
  echo Instale as dependencias npm do frontend primeiro.
  pause
  exit /b 1
)

start "EngCalc API" /D "%~dp0" cmd /k ".venv\Scripts\uvicorn.exe api.main:app --reload --host 127.0.0.1 --port 8000"
start "EngCalc Web" /D "%~dp0web" cmd /k "npm.cmd run dev -- --host 127.0.0.1"

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5173"

endlocal
