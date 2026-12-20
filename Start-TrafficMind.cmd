@echo off
setlocal
cd /d "%~dp0backend"
"..\.venv\Scripts\python.exe" -B -m tools.command_center
if errorlevel 1 pause
