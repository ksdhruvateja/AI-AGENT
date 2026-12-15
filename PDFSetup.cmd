@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install "pypdf>=6.1"
if errorlevel 1 pause
