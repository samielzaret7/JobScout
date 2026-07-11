@echo off
REM Double-click to rebuild the consolidated dated files, views/overview.html, and views/html/.
REM Needs Python + (optional) "pip install markdown". No AI model is used.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
python refresh.py
echo.
echo Done. Open ..\views\overview.html
pause
