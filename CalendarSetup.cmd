@echo off
cd /d "%~dp0"
py -3 -m pip install --user google-auth-oauthlib tzdata requests
if errorlevel 1 (
 pause
 exit /b 1
)
if not exist "%LOCALAPPDATA%\OmniProDesk" mkdir "%LOCALAPPDATA%\OmniProDesk"
start "" "%LOCALAPPDATA%\OmniProDesk"
echo Place your Desktop OAuth client file here as calendar.json. Restart OmniDesk.
pause
