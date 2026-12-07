@echo off
schtasks /delete /tn "RelayExecServer" /f >nul 2>&1
schtasks /delete /tn "TIS_Relay" /f >nul 2>&1
echo [OK] scheduled task removed (RelayExecServer, TIS_Relay)
echo If you installed the WinSW service, also run as admin: sc stop RelayExecServer ^&^& sc delete RelayExecServer
pause
