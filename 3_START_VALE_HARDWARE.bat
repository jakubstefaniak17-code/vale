@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title VALE 0.6 - Hardware pre-flight

if not exist ".venv\Scripts\python.exe" (
  echo VALE is not installed. Run 1_SETUP_VALE.bat first.
  pause
  exit /b 1
)

set "VALE_PORT=COM3"
set /p "VALE_PORT=ESP32 port [COM3]: "
if "%VALE_PORT%"=="" set "VALE_PORT=COM3"
set "VALE_CONFIG=config/safe_bench_test.yaml"
if exist "config\hardware_calibrated.yaml" set "VALE_CONFIG=config/hardware_calibrated.yaml"

echo.
echo Running hardware pre-flight. Motion remains disabled.
".venv\Scripts\python.exe" -m vale --config "%VALE_CONFIG%" --hardware --port "%VALE_PORT%" --preflight
if errorlevel 1 (
  echo.
  echo ESP32 NOT CONNECTED OR NOT COMPATIBLE. NO MOTION.
  pause
  exit /b 1
)

echo.
echo Confirm unloaded servos, external 5V power, common ground,
echo physical power cutoff and narrow SAFE_BENCH_TEST limits.
set "VALE_CONFIRM="
set /p "VALE_CONFIRM=Type ENABLE MOTION to continue: "
if /I not "%VALE_CONFIRM%"=="ENABLE MOTION" (
  echo Motion remains disabled.
  pause
  exit /b 1
)

".venv\Scripts\python.exe" -m vale --config "%VALE_CONFIG%" --hardware --port "%VALE_PORT%" --enable-motion
if errorlevel 1 pause
