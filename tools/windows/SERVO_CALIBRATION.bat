@echo off
setlocal EnableExtensions
cd /d "%~dp0\..\.."
title VALE 0.6 - Safe Servo Calibration

if not exist ".venv\Scripts\python.exe" (
  echo VALE is not installed. Run 1_SETUP_VALE.bat first.
  pause
  exit /b 1
)

echo This wizard is only for two UNLOADED servos on safe external power.
echo It never performs an automatic wide sweep.
".venv\Scripts\python.exe" -m vale.app.calibrate
if errorlevel 1 pause
