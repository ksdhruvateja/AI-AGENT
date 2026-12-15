@echo off
rem Stops OmniDesk cleanly: any email being sent finishes first, then the server and its supervisor exit.
rem After a clean stop the next start shows no "unclean shutdown" alert.
set "D=%OMNI_DATA%"
if "%D%"=="" set "D=%LOCALAPPDATA%\OmniDesk\Data"
echo stopped by Stop.cmd> "%D%\stopped.flag"
type nul > "%D%\stop.request"
echo Asked OmniDesk to stop cleanly. Waiting up to 60 seconds...
powershell -NoProfile -Command "for($i=0;$i -lt 60;$i++){ if(-not (Test-NetConnection 127.0.0.1 -Port 8792 -InformationLevel Quiet -WarningAction SilentlyContinue)){ 'OmniDesk stopped cleanly.'; exit 0 }; Start-Sleep 1 }; 'OmniDesk is still running. Check its window.'; exit 1"
pause
