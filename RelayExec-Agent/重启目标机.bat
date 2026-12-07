@echo off
cd /d "%~dp0"
set "TEMP=%~dp0.temp"
if not exist "%TEMP%" mkdir "%TEMP%"
echo [1/3] stopping old agent on port 10101 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$c=Get-NetTCPConnection -LocalPort 10101 -State Listen -ErrorAction SilentlyContinue; if($c){ Stop-Process -Id ($c.OwningProcess | Select-Object -First 1) -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 2 }"
echo [2/3] starting agent ...
start "Agent" /min python "%~dp0scripts\run_agent.py"
echo [3/3] waiting for agent local api ...
set /a tries=0
:waitagent
timeout /t 2 >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "try{ $r=Invoke-WebRequest 'http://127.0.0.1:10101/status' -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -eq 200){ exit 0 } else { exit 1 } }catch{ exit 1 }"
if %errorlevel%==0 goto agent_ok
set /a tries+=1
if %tries% geq 15 goto agent_fail
goto waitagent
:agent_ok
echo.
echo [OK] agent is running.
echo      check the relay panel - Servers page should show Online.
goto agent_end
:agent_fail
echo.
echo [FAIL] agent did not answer on port 10101 after 30s.
echo        check logs/agent.log for errors.
:agent_end
pause
