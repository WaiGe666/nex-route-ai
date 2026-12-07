@echo off
cd /d "%~dp0.."
echo ============================================
echo   RelayExec full build (exe + packages)
echo ============================================
echo.
echo [1/2] building exe (PyInstaller)...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\tools\relay-build.ps1" exe
if errorlevel 1 goto fail
echo.
echo [2/2] building packages...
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
