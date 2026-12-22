@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0app\streamlit_app.py"
if errorlevel 1 (
    echo Falha ao iniciar o EngCalc. Verifique se o ambiente .venv foi instalado corretamente.
    exit /b 1
)
