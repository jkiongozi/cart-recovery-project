@echo off
REM Double-click to compare the agent with policies and the agent without policies.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
streamlit run compare_app.py
pause
