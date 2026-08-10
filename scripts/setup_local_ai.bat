@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - dodatkowe modele Local AI

if not exist ".venv\Scripts\python.exe" (
    echo.
    echo Najpierw wybierz opcje 1 - Instalacja zalecana.
    exit /b 1
)

echo.
echo ============================================================
echo             DODATKOWE DUZE MODELE LOCAL AI
echo ============================================================
echo.
echo Ta opcja jest dodatkiem. VALE dziala bez niej.
echo Instalacja wymaga internetu, wolnego miejsca i karty NVIDIA.
echo.
choice /c YN /n /m "Czy kontynuowac? [Y/N]: "
if errorlevel 2 exit /b 0

echo.
echo [1/3] Instaluje obsluge GPU...
".venv\Scripts\python.exe" -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto :install_error

echo [2/3] Instaluje komponenty Local AI...
".venv\Scripts\python.exe" -m pip install -e ".[local-ai]"
if errorlevel 1 goto :install_error

echo [3/3] Wybierz modele, ktore chcesz pobrac...
".venv\Scripts\python.exe" -m vale.app.local_ai_setup %1
if errorlevel 1 goto :install_error

echo.
echo Dodatkowe modele Local AI sa gotowe.
exit /b 0

:install_error
echo.
echo BLAD: nie udalo sie zainstalowac Local AI.
echo Podstawowa wersja VALE nadal powinna dzialac.
exit /b 1
