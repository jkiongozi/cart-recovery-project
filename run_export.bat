@echo off
REM Double-click to export recommendations with cart details, explanations and incentive costs.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python export_recommendations.py
pause
