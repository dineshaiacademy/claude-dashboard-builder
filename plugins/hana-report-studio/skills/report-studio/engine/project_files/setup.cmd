@echo off
REM One-time setup: creates a private Python environment for this report project.
cd /d "%~dp0"
where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% -m venv .venv || (echo Python 3.9+ is required: https://www.python.org/downloads/ & exit /b 1)
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
if not exist .env copy .env.example .env >nul
echo.
echo Setup complete. Next:
echo   1. Edit .env (or set source.userstore_key in report.yaml)
echo   2. Test:     .venv\Scripts\python.exe engine\hrs_cli.py test-connection report.yaml
echo   3. Run once: refresh.cmd
echo   4. Schedule: powershell -ExecutionPolicy Bypass -File schedule_daily.ps1 -Time 06:30
