@echo off
REM Daily refresh: HANA -> staged files -> Excel workbook -> HTML dashboard. Exit code 0=OK, 2=warnings, 1=failed.
cd /d "%~dp0"
if not exist logs mkdir logs
set PY=.venv\Scripts\python.exe
if not exist %PY% set PY=python
%PY% engine\hrs_cli.py refresh report.yaml --quiet
set RC=%ERRORLEVEL%
echo %date% %time% exit=%RC%>> logs\scheduler.log
exit /b %RC%
