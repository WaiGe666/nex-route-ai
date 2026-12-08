@echo off
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
cd /d "%~dp0.."
sc query RelayExecAgent >nul 2>&1
if errorlevel 1 (
  echo [FAIL] service RelayExecAgent is not installed
  pause
  exit /b 1
)
echo [1/2] stopping RelayExecAgent ...
sc stop RelayExecAgent >nul
:waitstop
timeout /t 1 >nul
sc query RelayExecAgent | find "STOPPED" >nul
if errorlevel 1 goto waitstop
echo [2/2] starting RelayExecAgent ...
sc start RelayExecAgent >nul
:waitstart
timeout /t 1 >nul
sc query RelayExecAgent | find "RUNNING" >nul
if errorlevel 1 goto waitstart
echo.
echo [OK] agent is running.
echo      check the relay panel - Servers page should show Online.
pause
