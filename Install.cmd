@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
py -3 -X utf8 install.py
if errorlevel 1 pause
