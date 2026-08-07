@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\vale-motion-lab.exe" (
  echo VALE is not installed. Run SETUP_VALE.bat first.
  pause
  exit /b 1
)
".venv\Scripts\vale-motion-lab.exe"
if errorlevel 1 pause
