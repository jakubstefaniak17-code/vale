@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE 0.9.1 - Hardware-Grounded Digital Twin

if not exist ".venv\Scripts\python.exe" (
  echo VALE is not installed. Run 1_SETUP_VALE.bat first.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m vale.app.control_room
if errorlevel 1 pause
