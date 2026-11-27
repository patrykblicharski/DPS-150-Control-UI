@echo off
rem DPS-150 Control – start script for Windows.
rem Creates a virtual environment on the first run, installs dependencies and starts the app.
rem Extra arguments are passed to the app, e.g.:  run.bat --demo   or   run.bat --lang en
setlocal
cd /d "%~dp0"

where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")

if not exist ".venv\Scripts\python.exe" (
    echo [DPS-150 Control] Creating virtual environment...
    %PY% -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)

start "" ".venv\Scripts\pythonw.exe" main.py %*
exit /b 0

:error
echo.
echo [DPS-150 Control] Setup failed. Make sure Python 3.10+ is installed and on PATH:
echo   https://www.python.org/downloads/
pause
exit /b 1
