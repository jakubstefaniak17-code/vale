@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - weryfikacja

if not exist ".venv\Scripts\python.exe" (
    echo VALE nie jest jeszcze zainstalowany. Uruchamiam instalacje...
    call "scripts\setup_windows.bat"
    if errorlevel 1 exit /b 1
)

echo.
echo [1/3] Test instalacji
".venv\Scripts\vale-self-test.exe"
if errorlevel 1 goto :error

echo.
echo [2/3] Testy automatyczne
".venv\Scripts\python.exe" -m pytest --cov=vale --cov-report=term-missing
if errorlevel 1 goto :error

echo.
echo [3/3] Kontrola kodu
".venv\Scripts\ruff.exe" check .
if errorlevel 1 goto :error

echo.
echo Wszystkie kontrole zakonczone pomyslnie.
pause
exit /b 0

:error
echo.
echo Weryfikacja wykryla problem. Szczegoly sa powyzej.
pause
exit /b 1
