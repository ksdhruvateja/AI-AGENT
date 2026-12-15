@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
 py -3 -m venv .venv || goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import sys; assert sys.version_info >= (3,12), 'Install Python 3.12 or newer'" || goto failed
"%PY%" -m pip install -r requirements.txt || goto failed
"%PY%" -m playwright install chromium || goto failed
"%PY%" install.py || goto failed
exit /b 0
:failed
echo Setup failed. Check the error above and see README.md.
pause
exit /b 1
