@echo off
setlocal
if not defined OMNI_DATA set "OMNI_DATA=%LOCALAPPDATA%\OmniDesk\Data"
cd /d "%~dp0"
".venv\Scripts\python.exe" -m pip install google-auth-oauthlib tzdata requests
if errorlevel 1 (
 pause
 exit /b 1
)
if not exist "%OMNI_DATA%" mkdir "%OMNI_DATA%"
start "" "%OMNI_DATA%"
echo Place your Desktop OAuth client file here as calendar.json. Restart OmniDesk.
pause
