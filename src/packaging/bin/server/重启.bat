@echo off
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
cd /d "%~dp0.."
sc query RelayExecServer >nul 2>&1
if errorlevel 1 (
  echo [FAIL] service RelayExecServer is not installed
  pause
  exit /b 1
)
echo [1/2] stopping RelayExecServer ...
sc stop RelayExecServer >nul
:waitstop
timeout /t 1 >nul
sc query RelayExecServer | find "STOPPED" >nul
if errorlevel 1 goto waitstop
echo [2/2] starting RelayExecServer ...
sc start RelayExecServer >nul
:waitstart
timeout /t 1 >nul
sc query RelayExecServer | find "RUNNING" >nul
if errorlevel 1 goto waitstart
echo.
echo [OK] relay is running.
echo      panel: http://127.0.0.1:10100/admin/
pause
