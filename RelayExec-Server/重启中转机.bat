@echo off
cd /d "%~dp0"
set "TEMP=%~dp0.temp"
if not exist "%TEMP%" mkdir "%TEMP%"
echo [1/3] stopping old relay on port 10100 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=Get-NetTCPConnection -LocalPort 10100 -State Listen -ErrorAction SilentlyContinue; if($c){ Stop-Process -Id ($c.OwningProcess | Select-Object -First 1) -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2 }"
echo [2/3] starting relay ...
start "Relay" /min python "%~dp0scripts\run_server.py"
echo [3/3] waiting for relay to answer ...
set /a tries=0
:waitrelay
timeout /t 2 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{ $r=Invoke-WebRequest 'http://127.0.0.1:10100/healthz' -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -eq 200){ exit 0 } else { exit 1 } }catch{ exit 1 }"
if %errorlevel%==0 goto relay_ok
set /a tries+=1
if %tries% geq 15 goto relay_fail
goto waitrelay
:relay_ok
echo.
echo [OK] relay is running.
echo      panel: http://127.0.0.1:10100/admin/
goto relay_end
:relay_fail
echo.
echo [FAIL] relay did not answer on port 10100 after 30s.
echo        check the Relay window for errors.
:relay_end
pause
