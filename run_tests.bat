@echo off
REM Double-click to run all offline checks and scenario tests.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python test_agent.py
python test_scenarios.py
pause
