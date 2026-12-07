@echo off
cd /d "%~dp0.."
echo RelayExec Server installer
echo This will ask for administrator rights.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','%~dp0..\packaging\install-exe.ps1','-Platform','server'"
