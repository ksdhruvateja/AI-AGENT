@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not defined OMNI_DATA set "OMNI_DATA=%LOCALAPPDATA%\OmniDesk\Data"
if exist "%OMNI_DATA%\stopped.flag" del "%OMNI_DATA%\stopped.flag"
if not exist ".venv\Scripts\python.exe" (
 echo Run Install.cmd first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" run.py
if errorlevel 1 pause
