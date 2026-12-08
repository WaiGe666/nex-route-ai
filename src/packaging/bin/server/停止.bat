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
echo stopping RelayExecServer ...
sc stop RelayExecServer >nul 2>&1
timeout /t 2 >nul
echo killing leftover process ...
taskkill /f /im RelayServer.exe >nul 2>&1
timeout /t 1 >nul
echo.
echo [OK] relay stopped (config kept).
pause