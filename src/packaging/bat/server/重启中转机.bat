@echo off
cd /d "%~dp0.."
sc query RelayExecServer >nul 2>&1
if %errorlevel%==0 (
  echo Service mode detected - restarting Windows service, needs admin...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-Command','Restart-Service RelayExecServer -Force; Get-Service RelayExecServer | Select-Object Name,Status'"
  goto end
)
echo [1/3] stopping RelayServer ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Process RelayServer -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Seconds 2"
echo [2/3] starting RelayServer ...
start "" "%~dp0..\RelayServer.exe"
echo [3/3] waiting for port 10100 ...
set /a tries=0
:wait
timeout /t 2 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort 10100 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %errorlevel%==0 goto ok
set /a tries+=1
if %tries% geq 15 goto fail
goto wait
:ok
echo.
echo [OK] relay is running.
echo      panel: http://127.0.0.1:10100/admin/
goto end
:fail
echo.
echo [FAIL] relay did not listen on 10100 after 30s.
:end
pause
