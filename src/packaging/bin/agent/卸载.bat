@echo off
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
cd /d "%~dp0.."
echo ============================================
echo   RelayExec Agent uninstall
echo   - stop and delete Windows service
echo   - remove runtime data / logs / config / chrome profile
echo   - keep exe, _internal, _app\packaging, WinSW
echo ============================================
echo.
echo [1/4] stopping service ...
sc stop RelayExecAgent >nul 2>&1
timeout /t 2 >nul
echo [2/4] deleting service ...
sc delete RelayExecAgent >nul 2>&1
echo [3/4] removing runtime data ...
rd /s /q "_app\relay_agent" 2>nul
rd /s /q "_app\logs" 2>nul
rd /s /q "_app\chrome-profile" 2>nul
del /q "_app\首次安装.txt" 2>nul
del /q "_app\WinSW.xml" 2>nul
echo [4/4] done.
echo.
echo Package is back to fresh state:
echo   RelayAgent.exe  _internal\   _app\packaging\   _app\WinSW.exe   先看我.md
echo.
pause
