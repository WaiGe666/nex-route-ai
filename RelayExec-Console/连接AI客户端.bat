@echo off
cd /d "%~dp0"
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0packaging\gui\console-setup.ps1"
