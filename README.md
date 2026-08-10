# VALE 0.6 — Unified Embodied Perception & Motion

VALE jest lokalnym mózgiem percepcyjno-ruchowym robota biurkowego. Jedna aplikacja
łączy kamerę, rozpoznawanie człowieka i sceny, model świata, uwagę społeczną,
bezpieczne planowanie ruchu oraz wymienny Digital Twin lub ESP32.

## Quick start — Windows

1. Uruchom dwuklikiem `1_SETUP_VALE.bat` i wybierz instalację zalecaną.
2. Uruchom dwuklikiem `2_START_VALE.bat`.

Gotowe. Nie potrzebujesz PowerShella ani ręcznego wpisywania poleceń. Zwykły start
zawsze używa bezpiecznego symulatora Digital Twin.

Trzeci przycisk, `3_START_VALE_HARDWARE.bat`, jest wyłącznie dla przygotowanego ESP32
i dwóch nieobciążonych serw. Najpierw wykonuje preflight, używa wąskiego profilu
`SAFE_BENCH_TEST`, a ruch włącza dopiero po wpisaniu `ENABLE MOTION`.

## Co działa po jednym starcie

- kamera USB, twarz, pose, dłonie i śledzenie osoby;
- temporalne akcje i gesty, w tym machanie i wskazywanie;
- wykrywanie oraz stabilne ID obiektów, względna głębia i strefy;
- Scene Graph, interakcje człowiek–obiekt, pointing i facial cues;
- Depth Anything, jeśli jest zainstalowany, albo jawny fallback;
- Grounding DINO i SmolVLM jako lokalne modele zdarzeniowe;
- Evidence Fusion, Unified World State i Social Presence;
- jeden Attention Manager, eyes-first/head-second i komfortowe look-away;
- jeden Motion Planner z deadzone, wygładzaniem, limitami prędkości, przyspieszenia
  i zakresów mechanicznych;
- dokładnie ten sam końcowy `MotionCommand` dla Digital Twin lub ESP32;
- Privacy oraz zatrzaskowy E-stop z oddzielnym resetem i włączeniem ruchu;
- metadane dla przyszłego `ConversationContextPacket`, bez surowego obrazu.

## Sterowanie w aplikacji

- `Q` / `Esc` — zakończ;
- `E` — zatrzaśnij E-stop;
- `X` — zresetuj E-stop, ale pozostaw ruch wyłączony;
- `M` — jawnie włącz ruch po resecie;
- `P` — Privacy: zatrzymaj percepcję i ruch oraz wyczyść bufory;
- `1`–`9` — warstwy diagnostyczne sceny.

## Pierwsze uruchomienie sprzętu

1. Nie montuj ciężkiej głowy. Użyj dwóch nieobciążonych serw, osobnego poprawnego
   zasilania 5 V i wspólnej masy z ESP32.
2. Wgraj firmware z `firmware/esp32`.
3. Uruchom `tools/windows/SERVO_CALIBRATION.bat` i wykonuj tylko kroki ±1°.
4. Sprawdź zapisany `config/hardware_calibrated.yaml`.
5. Uruchom `3_START_VALE_HARDWARE.bat`.
6. Miej dostępny fizyczny wyłącznik zasilania serw.

Nie zasilaj serw z niewłaściwego pinu USB/ESP32. Szczegóły, okablowanie, watchdog,
E-stop i test odłączenia USB opisuje [HARDWARE.md](HARDWARE.md).

## Stan wydania

Software, mock transportu i firmware są weryfikowane automatycznie bez kamery, GPU
i ESP32. Akceptacja fizycznego mechanizmu pozostaje osobnym testem stanowiskowym:
`PHYSICAL ACCEPTANCE PENDING` do czasu wykonania kalibracji na realnych serwach.

Rozmowa, STT, TTS, językowy LLM i osobowość nie należą do 0.6.0. Następna faza może
korzystać wyłącznie ze strukturalnego `ConversationContextPacket`.

Dokumenty: [ARCHITECTURE.md](ARCHITECTURE.md), [HARDWARE.md](HARDWARE.md),
[docs/FEATURE_MATRIX.md](docs/FEATURE_MATRIX.md) oraz [docs/PROTOCOL.md](docs/PROTOCOL.md).
