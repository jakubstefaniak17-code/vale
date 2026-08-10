@echo off
setlocal EnableExtensions
cd /d "%~dp0\..\.."
title VALE 0.6 - ESP32 Firmware Build

if not exist ".platformio-venv\Scripts\platformio.exe" (
  echo Creating an isolated PlatformIO environment...
  ".venv\Scripts\python.exe" -m venv .platformio-venv
  if errorlevel 1 goto :error
  ".platformio-venv\Scripts\python.exe" -m pip install platformio
  if errorlevel 1 goto :error
)

".platformio-venv\Scripts\platformio.exe" run -d firmware\esp32
if errorlevel 1 goto :error
echo Firmware BUILD SUCCESS.
pause
exit /b 0

:error
echo Firmware build failed. Do not flash or connect servos.
pause
exit /b 1
