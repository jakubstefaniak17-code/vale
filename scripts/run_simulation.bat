@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - symulacja

if not exist ".venv\Scripts\vale.exe" (
    echo VALE nie jest jeszcze zainstalowany. Uruchamiam instalacje...
    call "scripts\setup_windows.bat"
    if errorlevel 1 exit /b 1
)

echo Uruchamiam symulacje VALE...
".venv\Scripts\vale.exe" --simulation
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo VALE zakonczyl dzialanie z bledem %EXIT_CODE%.
    pause
)
exit /b %EXIT_CODE%
