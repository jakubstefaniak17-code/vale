@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Brak srodowiska VALE. Najpierw uruchom SETUP_VALE.bat.
  pause
  exit /b 1
)
echo Instalacja lokalnego runtime GPU (pierwsze uruchomienie moze potrwac)...
".venv\Scripts\python.exe" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto :install_error
".venv\Scripts\python.exe" -m pip install -e ".[local-ai]"
if errorlevel 1 goto :install_error
".venv\Scripts\python.exe" -m vale.app.local_ai_setup
pause
exit /b 0

:install_error
echo BLAD: nie udalo sie zainstalowac lokalnego runtime AI.
echo Sprawdz polaczenie z internetem i wolne miejsce na dysku.
pause
exit /b 1
