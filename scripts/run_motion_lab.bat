@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\vale-motion-lab.exe" (
  echo VALE nie jest zainstalowany.
  echo Uruchom najpierw 1_INSTALUJ_VALE.bat i wybierz opcje 1.
  pause
  exit /b 1
)
".venv\Scripts\vale-motion-lab.exe"
if errorlevel 1 pause
