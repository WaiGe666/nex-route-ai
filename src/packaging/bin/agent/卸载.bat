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
echo   RelayExec Agent uninstall
echo   - stop and delete Windows service
echo   - kill leftover process and chrome
echo   - remove config / logs / chrome profile / app window profile
echo   - keep exe, _internal, _app\packaging, WinSW
echo ============================================
echo.
echo [1/4] stopping service ...
sc stop RelayExecAgent >nul 2>&1
timeout /t 2 >nul
taskkill /f /im RelayAgent.exe >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | Where-Object { $_.CommandLine -match 'RelayExec-Agent' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -in @('msedge.exe','chrome.exe','brave.exe','vivaldi.exe') -and $_.CommandLine -match 'window-profile' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
timeout /t 1 >nul
echo [2/4] deleting service ...
sc delete RelayExecAgent >nul 2>&1
echo [3/4] removing runtime data ...
rd /s /q "_app\relay_agent" 2>nul
rd /s /q "_app\logs" 2>nul
rd /s /q "_app\chrome-profile" 2>nul
rd /s /q "_app\window-profile" 2>nul
del /q "_app\????.txt" 2>nul
del /q "_app\WinSW.xml" 2>nul
echo [4/4] done.
echo.
echo Back to fresh state. You can double-click RelayAgent.exe to install again.
echo.
pause