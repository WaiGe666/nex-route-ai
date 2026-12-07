@echo off
schtasks /delete /tn "RelayExecAgent" /f >nul 2>&1
schtasks /delete /tn "TIS_RelayAgent" /f >nul 2>&1
echo [OK] scheduled task removed (RelayExecAgent, TIS_RelayAgent)
echo If you installed the WinSW service, also run as admin: sc stop RelayExecAgent ^&^& sc delete RelayExecAgent
pause
