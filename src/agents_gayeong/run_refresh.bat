@echo off
rem Catchup-Letter daily refresh (run by Windows Task Scheduler at 00:00)
rem location: project\src\agents_gayeong\run_refresh.bat
cd /d "%~dp0..\.."
call .venv\Scripts\activate.bat
python -X utf8 -m src.agents_gayeong.scheduler --once >> data\refresh_task_output_gayeong.txt 2>&1
