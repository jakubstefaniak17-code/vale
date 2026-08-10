@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."
title VALE 0.7 - lokalna rozmowa

if not exist ".venv\Scripts\python.exe" (
    echo Najpierw uruchom 1_SETUP_VALE.bat i wybierz instalacje zalecana.
    exit /b 1
)

echo.
echo ============================================================
echo       VALE 0.7 - LOKALNY LLM, MIKROFON I GLOS
echo ============================================================
echo Pelny pakiet CUDA i modele wymagaja okolo 8 GB wolnego miejsca.
echo Dane rozmowy nie sa wysylane do chmury.
echo.

echo [1/5] Instaluje biblioteki NVIDIA wymagane przez llama.cpp...
".venv\Scripts\python.exe" -m pip install torch --index-url https://download.pytorch.org/whl/cu128
if errorlevel 1 goto :error

echo [2/5] Instaluje lokalne audio i narzedzia modeli...
".venv\Scripts\python.exe" -m pip install -e ".[conversation]"
if errorlevel 1 goto :error

echo [3/5] Instaluje llama.cpp z obsluga NVIDIA CUDA...
".venv\Scripts\python.exe" -m pip install --upgrade llama-cpp-python==0.3.23 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cu125
if errorlevel 1 (
    echo [UWAGA] Pakiet CUDA nie zadzialal. Instaluje wolniejszy fallback CPU...
    ".venv\Scripts\python.exe" -m pip install --upgrade llama-cpp-python==0.3.23 --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
    if errorlevel 1 goto :error
)

echo [4/5] Pobieram Qwen3 4B, faster-whisper small i polski Piper...
".venv\Scripts\python.exe" tools\setup_conversation_ai.py
if errorlevel 1 goto :error

echo [5/5] Sprawdzam pakiet i uruchamiam model testowo...
".venv\Scripts\python.exe" tools\verify_conversation_ai.py --load-model
if errorlevel 1 goto :error

echo.
echo PAKIET ROZMOWY JEST GOTOWY.
echo Uruchom 2_START_VALE.bat, nacisnij C i wpisz wiadomosc.
if not defined VALE_CHAINED pause
exit /b 0

:error
echo.
echo BLAD: nie udalo sie przygotowac lokalnej rozmowy.
echo Tryb percepcji i Digital Twin nadal dzialaja bez tego pakietu.
if not defined VALE_CHAINED pause
exit /b 1
