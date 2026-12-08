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
echo stopping RelayExecAgent ...
sc stop RelayExecAgent >nul 2>&1
timeout /t 2 >nul
echo killing leftover process ...
taskkill /f /im RelayAgent.exe >nul 2>&1
echo killing chrome (agent profile) ...
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='chrome.exe'\" | Where-Object { $_.CommandLine -match 'RelayExec-Agent' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
timeout /t 1 >nul
echo.
echo [OK] agent stopped (config kept).
pause