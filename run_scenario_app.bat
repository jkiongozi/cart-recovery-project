@echo off
REM Double-click to open the scenario testing app in your browser.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
streamlit run scenario_app.py
pause
