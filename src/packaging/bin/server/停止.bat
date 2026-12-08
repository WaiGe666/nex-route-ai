@echo off
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
cd /d "%~dp0.."
sc query RelayExecServer >nul 2>&1
if errorlevel 1 (
  echo [INFO] service RelayExecServer is not installed
  pause
  exit /b 0
)
echo stopping RelayExecServer ...
sc stop RelayExecServer
:waitstop
timeout /t 1 >nul
sc query RelayExecServer | find "STOPPED" >nul
if errorlevel 1 goto waitstop
echo.
echo [OK] relay stopped.
pause
