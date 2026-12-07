@echo off
cd /d "%~dp0.."
sc query RelayExecAgent >nul 2>&1
if %errorlevel%==0 (
  echo Service mode detected - restarting Windows service, needs admin...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-Command','Restart-Service RelayExecAgent -Force; Get-Service RelayExecAgent | Select-Object Name,Status'"
  goto end
)
echo [1/3] stopping RelayAgent ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-Process RelayAgent -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep -Seconds 2"
echo [2/3] starting RelayAgent ...
start "" "%~dp0..\RelayAgent.exe"
echo [3/3] waiting for port 10101 ...
set /a tries=0
:wait
timeout /t 2 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort 10101 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %errorlevel%==0 goto ok
set /a tries+=1
if %tries% geq 15 goto fail
goto wait
:ok
echo.
echo [OK] agent is running.
echo      check the relay panel - Servers page should show Online.
goto end
:fail
echo.
echo [FAIL] agent did not listen on 10101 after 30s.
:end
pause
