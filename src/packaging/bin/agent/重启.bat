@echo off
cd /d "%~dp0.."
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  echo.
  echo  [ERROR] Administrator privileges required.
  echo  Right-click this file and choose "Run as administrator".
  echo.
  pause
  exit /b 1
)
sc query RelayExecAgent >nul 2>&1
if errorlevel 1 (
  echo [INFO] service RelayExecAgent is not installed
  pause
  exit /b 0
)
echo [1/2] stopping RelayExecAgent ...
sc stop RelayExecAgent >nul
:waitstop
timeout /t 1 >nul
sc query RelayExecAgent | find "STOPPED" >nul
if errorlevel 1 goto waitstop
taskkill /f /im RelayAgent.exe >nul 2>&1
timeout /t 1 >nul
echo [2/2] starting RelayExecAgent ...
sc start RelayExecAgent >nul
:waitstart
timeout /t 1 >nul
sc query RelayExecAgent | find "RUNNING" >nul
if errorlevel 1 goto waitstart
echo.
echo [OK] agent is running.
echo      check relay panel - Servers page should show Online.
pause