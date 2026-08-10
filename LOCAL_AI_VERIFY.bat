@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Brak srodowiska VALE. Najpierw uruchom SETUP_VALE.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m vale.app.local_ai_verify
pause
