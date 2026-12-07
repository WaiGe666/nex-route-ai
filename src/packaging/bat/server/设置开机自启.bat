@echo off
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%~dp0..'; $exe=Join-Path $d 'RelayServer.exe'; if (-not (Test-Path $exe)) { Write-Host '[FAIL] RelayServer.exe not found'; exit 1 }; $a=New-ScheduledTaskAction -Execute $exe -WorkingDirectory $d; $t=New-ScheduledTaskTrigger -AtStartup; $p=New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest; $s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartInterval (New-TimeSpan -Minutes 1) -RestartCount 3; Register-ScheduledTask -TaskName 'RelayExecServer' -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null"
if %errorlevel%==0 (echo [OK] autostart installed: RelayExecServer runs at boot) else (echo [FAIL] run this file as Administrator)
pause
