@echo off
cd /d "%~dp0"
if exist "D:\OmniPro\Data\stopped.flag" del "D:\OmniPro\Data\stopped.flag"
rem Prefer the OmniDesk virtual environment (optional packages, pinned in requirements.txt).
rem Without it OmniDesk still runs on system Python with the optional features turned off.
if exist "D:\OmniPro\venv\Scripts\python.exe" (
 "D:\OmniPro\venv\Scripts\python.exe" run.py
) else (
 where py >nul 2>&1
 if errorlevel 1 (
  python run.py
 ) else (
  py -3 run.py
 )
)
if errorlevel 1 pause
