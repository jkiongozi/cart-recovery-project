@echo off
REM Double-click to test the agent with the real AI on different customer and cart scenarios.
REM Uses a small amount of OpenAI credit. Results: data\scenario_results_live.csv and data\live_test_log.txt
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -u test_scenarios.py --live > data\live_test_log.txt 2>&1
type data\live_test_log.txt
echo.
echo Finished. Results saved to data\scenario_results_live.csv
pause
