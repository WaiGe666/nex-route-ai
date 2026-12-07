@echo off
cd /d "%~dp0.."
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0..\packaging\gui\console-setup.ps1"
