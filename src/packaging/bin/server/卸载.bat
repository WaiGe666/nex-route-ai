@echo off
setlocal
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
echo   - stop service and WAIT until it is stopped
echo   - kill service host + RelayServer process
echo   - delete service, re-check leftovers
echo   - remove config / logs / first-install info
echo   - keep exe, _internal, _app\packaging, WinSW
echo ============================================
echo.
echo [1/5] stopping service ...
sc stop RelayExecServer >nul 2>&1
for /l %%i in (1,1,15) do (
  sc query RelayExecServer >nul 2>&1
  if errorlevel 1 goto stopped
  sc query RelayExecServer | find "STOPPED" >nul 2>&1
  if not errorlevel 1 goto stopped
  ping -n 2 127.0.0.1 >nul
)
:stopped

echo [2/5] killing service host and server process ...
powershell -NoProfile -Command "$s = Get-CimInstance Win32_Service -Filter \"Name='RelayExecServer'\" -ErrorAction SilentlyContinue; if ($s -and $s.ProcessId -and $s.ProcessId -ne 0) { Stop-Process -Id $s.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='WinSW.exe'\" | Where-Object { $_.ExecutablePath -like '*RelayExec-Server*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
taskkill /f /t /im RelayServer.exe >nul 2>&1
ping -n 2 127.0.0.1 >nul

echo [3/5] deleting service ...
sc delete RelayExecServer >nul 2>&1
for /l %%i in (1,1,15) do (
  sc query RelayExecServer >nul 2>&1
  if errorlevel 1 goto deleted
  ping -n 2 127.0.0.1 >nul
)
:deleted

echo [4/5] killing leftovers again ...
taskkill /f /t /im RelayServer.exe >nul 2>&1
ping -n 2 127.0.0.1 >nul

echo [5/5] removing runtime data ...
rd /s /q "_app\relay_server" 2>nul
rd /s /q "_app\logs" 2>nul
del /q "_app\????.txt" 2>nul
del /q "_app\WinSW.xml" 2>nul
rd /s /q "_app" 2>nul

powershell -NoProfile -Command "$p = Get-Process RelayServer -ErrorAction SilentlyContinue; if ($p) { $p | Select-Object Id,ProcessName,Path | Format-Table -AutoSize }" 2>nul

echo.
echo Done. You can now delete this folder (close this window first).
echo If it still says in use:
echo   taskkill /f /t /im RelayServer.exe
echo   Get-Process RelayServer -ErrorAction SilentlyContinue
echo   netstat -ano ^| findstr ":10100"
echo.
pause
