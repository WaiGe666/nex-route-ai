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
echo ============================================
echo   RelayExec Server uninstall
echo   - stop and delete Windows service
echo   - kill leftover process
echo   - remove config / logs / first-install info
echo   - keep exe, _internal, _app\packaging, WinSW
echo ============================================
echo.
echo [1/4] stopping service ...
sc stop RelayExecServer >nul 2>&1
timeout /t 2 >nul
taskkill /f /im RelayServer.exe >nul 2>&1
timeout /t 1 >nul
echo [2/4] deleting service ...
sc delete RelayExecServer >nul 2>&1
echo [3/4] removing runtime data ...
rd /s /q "_app\relay_server" 2>nul
rd /s /q "_app\logs" 2>nul
del /q "_app\????.txt" 2>nul
del /q "_app\WinSW.xml" 2>nul
echo [4/4] done.
echo.
echo Back to fresh state. You can double-click RelayServer.exe to install again.
echo.
pause