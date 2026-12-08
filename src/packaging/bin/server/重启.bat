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
sc query RelayExecServer >nul 2>&1
if errorlevel 1 (
  echo [INFO] service RelayExecServer is not installed
  pause
  exit /b 0
)
echo [1/2] stopping RelayExecServer ...
sc stop RelayExecServer >nul
:waitstop
timeout /t 1 >nul
sc query RelayExecServer | find "STOPPED" >nul
if errorlevel 1 goto waitstop
taskkill /f /im RelayServer.exe >nul 2>&1
timeout /t 1 >nul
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