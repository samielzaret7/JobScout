@echo off
REM Double-click to launch the Job Scout Tracker dashboard.
REM First run installs dependencies; later runs start instantly.
cd /d "%~dp0"
set PYTHONDONTWRITEBYTECODE=1
python -m pip install -q -r requirements.txt
python -m streamlit run app.py
pause
