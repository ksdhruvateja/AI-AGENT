@echo off
cd /d "%~dp0"
py -3 -m pip install --user "pypdf>=6.1"
if errorlevel 1 pause
