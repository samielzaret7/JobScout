@echo off
REM Double-click after both Claude and Codex finish to check they wrote everything.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
python validate_run.py %1
pause
