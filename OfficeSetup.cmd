@echo off
rem Omni Office: background task (at logon, restart after a crash), desktop shortcut and icon. No admin rights needed.
cd /d "%~dp0"
"D:\OmniPro\venv\Scripts\python.exe" launcher.py --install
pause
