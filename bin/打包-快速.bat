@echo off
cd /d "%~dp0.."
echo ============================================
echo   RelayExec quick build (packages only)
echo   (reuses existing exe; use 打包.bat if code changed)
echo ============================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\tools\relay-build.ps1" release
if errorlevel 1 goto fail
echo.
echo ============================================
echo   DONE
echo   packages: %CD%\packages
echo ============================================
dir /b "%CD%\packages\*.zip"
goto end
:fail
echo.
echo [FAIL] build failed, see messages above
:end
pause
