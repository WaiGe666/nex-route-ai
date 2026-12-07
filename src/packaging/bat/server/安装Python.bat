@echo off
cd /d "%~dp0.."
if not exist ".temp" mkdir ".temp"
set "SETUP=%~dp0..\.temp\python-3.12.10-amd64.exe"
echo Downloading Python 3.12.10 ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest 'https://registry.npmmirror.com/-/binary/python/3.12.10/python-3.12.10-amd64.exe' -OutFile '%SETUP%' -UseBasicParsing"
if errorlevel 1 (echo [FAIL] download failed & pause & exit /b 1)
echo Installing Python to D:\TIS\Software\Python ...
start /wait "" "%SETUP%" /quiet InstallAllUsers=1 PrependPath=1 Include_pip=1 TargetDir=D:\TIS\Software\Python
if exist "D:\TIS\Software\Python\python.exe" (echo [OK] python installed & "D:\TIS\Software\Python\python.exe" --version) else (echo [FAIL] python not found after install)
pause
