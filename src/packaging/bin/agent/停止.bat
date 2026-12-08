@echo off
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
cd /d "%~dp0.."
sc query RelayExecAgent >nul 2>&1
if errorlevel 1 (
  echo [INFO] service RelayExecAgent is not installed
  pause
  exit /b 0
)
echo stopping RelayExecAgent ...
sc stop RelayExecAgent
:waitstop
timeout /t 1 >nul
sc query RelayExecAgent | find "STOPPED" >nul
if errorlevel 1 goto waitstop
echo.
echo [OK] agent stopped.
pause
