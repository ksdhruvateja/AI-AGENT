@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -X utf8 check.py -v || exit /b 1
call Start.cmd
