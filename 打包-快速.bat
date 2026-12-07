@echo off
cd /d "%~dp0"
echo ============================================
echo   RelayExec quick build (packages only)
echo   (reuses existing exe; use 打包.bat if code changed)
echo ============================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\relay-build.ps1" release
if errorlevel 1 goto fail
echo.
echo ============================================
echo   DONE
echo   packages: %~dp0dist\release
echo ============================================
dir /b "%~dp0dist\release\*.zip"
goto end
:fail
echo.
echo [FAIL] build failed, see messages above
:end
pause
