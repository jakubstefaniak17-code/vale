@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - sprawdzenie instalacji

echo.
echo ============================================================
echo                 VALE - SPRAWDZENIE INSTALACJI
echo ============================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [BRAK] VALE nie jest jeszcze zainstalowany.
    echo Uruchom najpierw 1_SETUP_VALE.bat i wybierz opcje 1.
    pause
    exit /b 1
)

echo [1/4] Sprawdzam podstawowe komponenty...
".venv\Scripts\vale-self-test.exe"
if errorlevel 1 goto :error

echo.
echo [2/4] Sprawdzam pliki uruchomieniowe...
if not exist ".venv\Scripts\vale.exe" goto :error
if not exist ".venv\Scripts\vale-camera-select.exe" goto :error
echo Pliki uruchomieniowe sa gotowe.

echo.
echo [3/4] Sprawdzam lokalna rozmowe i Control Room 0.8...
".venv\Scripts\python.exe" tools\verify_conversation_ai.py
if errorlevel 1 goto :error

echo.
echo [4/4] Sprawdzam opcjonalne modele Local AI...
".venv\Scripts\python.exe" -m vale.app.local_ai_verify
if errorlevel 1 goto :error

echo.
echo ============================================================
echo              INSTALACJA DZIALA PRAWIDLOWO
echo ============================================================
echo Brak opcjonalnego modelu nie jest bledem.
echo Aby uruchomic program, wybierz 2_START_VALE.bat.
pause
exit /b 0

:error
echo.
echo Wykryto problem. Zrob zdjecie calego komunikatu powyzej.
pause
exit /b 1
