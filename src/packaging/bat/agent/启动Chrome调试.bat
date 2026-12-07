@echo off
cd /d "%~dp0.."
set "CHROME="
if exist "C:\Program Files\Google\Chrome\Application\chrome.exe" set "CHROME=C:\Program Files\Google\Chrome\Application\chrome.exe"
if not defined CHROME if exist "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" set "CHROME=C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"
if not defined CHROME (echo Chrome not found. Install Chrome first. & pause & exit /b 1)
echo This will close all Chrome windows and reopen with remote debugging on port 9222.
pause
taskkill /IM chrome.exe /F >nul 2>&1
timeout /t 3 >nul
start "" "%CHROME%" --remote-debugging-port=9222 --user-data-dir="%~dp0..\chrome-profile" --no-first-run --no-default-browser-check
echo.
echo Chrome started. Debug endpoint: http://127.0.0.1:9222
echo First time: log in to the sites you need in this window.
pause
