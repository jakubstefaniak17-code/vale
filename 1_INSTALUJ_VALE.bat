@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title VALE - instalacja i konfiguracja

:menu
cls
echo.
echo ============================================================
echo                 VALE - INSTALACJA I USTAWIENIA
echo ============================================================
echo.
echo   1. Instalacja zalecana
echo      Program, kamera, GUI, percepcja i lekkie modele sceny.
echo.
echo   2. Dodatkowe duze modele Local AI
echo      Opcjonalne modele dla karty NVIDIA. Wymagaja duzo miejsca.
echo.
echo   3. Wybor lub zmiana kamery
echo.
echo   0. Zamknij
echo.
choice /c 1230 /n /m "Wybierz 1, 2, 3 albo 0: "

if errorlevel 4 exit /b 0
if errorlevel 3 goto :camera
if errorlevel 2 goto :local_ai
if errorlevel 1 goto :recommended

:recommended
set "VALE_CHAINED=1"
call "scripts\setup_windows.bat"
if errorlevel 1 goto :failed
call "scripts\setup_scene_ai.bat"
if errorlevel 1 goto :failed
set "VALE_CHAINED="
echo.
echo ============================================================
echo                   VALE JEST GOTOWY
echo ============================================================
echo.
choice /c YN /n /m "Czy chcesz teraz wybrac kamere? [Y/N]: "
if errorlevel 2 goto :done
call "scripts\select_camera.bat"
goto :done

:local_ai
call "scripts\setup_local_ai.bat"
goto :return_to_menu

:camera
call "scripts\select_camera.bat"
goto :return_to_menu

:done
echo.
echo Nastepny krok: uruchom 2_URUCHOM_VALE.bat
pause
exit /b 0

:failed
set "VALE_CHAINED="
echo.
echo Instalacja nie zostala zakonczona. Zrob zdjecie komunikatu
echo widocznego powyzej, aby mozna bylo znalezc przyczyne.
pause
exit /b 1

:return_to_menu
echo.
pause
goto :menu
