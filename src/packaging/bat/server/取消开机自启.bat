@echo off
schtasks /delete /tn "TIS_Relay" /f >nul
if %errorlevel%==0 (echo [OK] autostart removed) else (echo [INFO] task not found)
pause
