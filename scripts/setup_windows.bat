@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - instalacja

echo.
echo ========================================
echo       VALE - przygotowanie srodowiska
echo ========================================
echo.

set "PYTHON_CMD="
py -3.12 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
if not errorlevel 1 set "PYTHON_CMD=py -3.12"

if not defined PYTHON_CMD (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)

if not defined PYTHON_CMD (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1
    if not errorlevel 1 set "PYTHON_CMD=python"
)

if not defined PYTHON_CMD (
    echo [BLAD] Nie znaleziono Pythona 3.12 lub nowszego.
    echo Zainstaluj Python 3.12+ i zaznacz opcje "Add Python to PATH".
    echo Nastepnie uruchom ten plik ponownie.
    if not defined VALE_CHAINED pause
    exit /b 1
)

echo [1/5] Uzywam: %PYTHON_CMD%
if not exist ".venv\Scripts\python.exe" (
    echo [2/5] Tworze lokalne srodowisko .venv...
    %PYTHON_CMD% -m venv .venv
    if errorlevel 1 goto :error
) else (
    echo [2/5] Srodowisko .venv juz istnieje.
)

echo [3/5] Instaluje zaleznosci projektu i lokalnej percepcji...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -e ".[dev,human]"
if errorlevel 1 goto :error

echo [4/5] Pobieram oficjalne lokalne modele MediaPipe...
".venv\Scripts\python.exe" tools\download_human_models.py
if errorlevel 1 (
    echo [UWAGA] Nie udalo sie pobrac modeli. Face tracking V0 nadal bedzie dzialal.
)

echo [5/5] Uruchamiam automatyczny test instalacji...
".venv\Scripts\vale-self-test.exe"
if errorlevel 1 goto :error

echo.
echo ========================================
echo        INSTALACJA ZAKONCZONA POMYSLNIE
echo ========================================
echo Teraz uruchom 2_URUCHOM_VALE.bat
if not defined VALE_CHAINED pause
exit /b 0

:error
echo.
echo [BLAD] Instalacja nie zostala zakonczona.
echo Sprawdz komunikaty powyzej i uruchom plik ponownie.
if not defined VALE_CHAINED pause
exit /b 1
