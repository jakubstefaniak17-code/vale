@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE - wybor kamery

if not exist ".venv\Scripts\vale-camera-select.exe" (
    echo VALE nie jest jeszcze zainstalowany albo wymaga aktualizacji.
    echo Uruchamiam instalacje...
    echo Uruchom najpierw 1_INSTALUJ_VALE.bat i wybierz opcje 1.
    pause
    exit /b 1
)

echo.
echo Kolejno zobaczysz obraz z dostepnych kamer.
echo Gdy zobaczysz obraz z Creative Live!Cam, nacisnij ENTER albo Y.
echo SPACE albo N przechodzi do nastepnej kamery. Q anuluje.
echo.
".venv\Scripts\vale-camera-select.exe"
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
