@echo off
cd /d "%~dp0"
set "PY=python"
if exist "%~dp0pythonpath.txt" set /p PY=<"%~dp0pythonpath.txt"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$q=[char]34; $a=New-ScheduledTaskAction -Execute '%PY%' -Argument ($q + '%~dp0scripts\run_agent.py' + $q); $t=New-ScheduledTaskTrigger -AtStartup; $p=New-ScheduledTaskPrincipal -UserId SYSTEM -LogonType ServiceAccount -RunLevel Highest; Register-ScheduledTask -TaskName 'TIS_RelayAgent' -Action $a -Trigger $t -Principal $p -Force | Out-Null"
if %errorlevel%==0 (echo [OK] autostart installed: TIS_RelayAgent runs at boot) else (echo [FAIL] run this file as Administrator)
pause
