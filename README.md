# VALE 0.7 — Cognitive Conversation & Embodied Motion

VALE jest lokalnym mózgiem percepcyjno-ruchowym robota biurkowego. Jedna aplikacja
łączy kamerę, rozpoznawanie człowieka i sceny, model świata, uwagę społeczną,
bezpieczne planowanie ruchu, lokalną rozmowę po polsku oraz wymienny Digital Twin lub ESP32.

## Quick start — Windows

1. Uruchom dwuklikiem `1_SETUP_VALE.bat` i wybierz instalację zalecaną. Pobierze ona
   lokalny Qwen3, polski STT, polski głos i biblioteki CUDA (około 8 GB na dysku).
2. Uruchom dwuklikiem `2_START_VALE.bat`.

Gotowe. Nie potrzebujesz PowerShella ani ręcznego wpisywania poleceń. Zwykły start
zawsze używa bezpiecznego symulatora Digital Twin.

Trzeci przycisk, `3_START_VALE_HARDWARE.bat`, jest wyłącznie dla przygotowanego ESP32
i dwóch nieobciążonych serw. Najpierw wykonuje preflight, używa wąskiego profilu
`SAFE_BENCH_TEST`, a ruch włącza dopiero po wpisaniu `ENABLE MOTION`.

## Co działa po jednym starcie

- kamera USB, twarz, pose, dłonie i śledzenie osoby;
- lokalna rozmowa tekstowa i głosowa po polsku, bez API key i bez chmury;
- strukturalny kontekst sceny, pamięć za zgodą i jawne poziomy niepewności;
- semantyczne reakcje twarzy, brwi, oczu, spojrzenia i małe gesty głowy;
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
- `ConversationContextPacket` bez surowego obrazu jako jedyne wejście sceny do LLM.

## Rozmowa w aplikacji

Główne okno jest conversation-first: pokazuje wyłącznie avatar VALE, historię rozmowy,
status lokalnego modelu oraz normalne pole wiadomości. Nie zawiera suwaków ruchu,
Digital Twin, surowej telemetrii ani skrótów laboratoryjnych.

- wpisz wiadomość i naciśnij Enter lub `Wyślij`;
- Shift+Enter dodaje nową linię;
- `Włącz mikrofon` uruchamia lokalne rozpoznawanie mowy;
- `Przerwij odpowiedź` lub Esc zatrzymuje STT, LLM i głos;
- podczas odpowiedzi głosowej mikrofon jest automatycznie wyciszony, aby VALE nie
  rozpoznawał własnego głosu;
- F12 pozostaje ukrytym awaryjnym zatrzymaniem ruchu dla uruchomienia sprzętowego.

Narzędzia strojenia ruchu pozostają dostępne jako osobne narzędzia laboratoryjne i nie
są częścią zwykłego ekranu rozmowy.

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

Rozmowa 0.7.0 jest programowo gotowa i zweryfikowana na RTX 4050. W conversation-first
mode pierwsza treść testowej odpowiedzi pojawiła się po 0,42 s, a pełna odpowiedź po
1,10 s. Ustrukturyzowany tryb laboratoryjny pozostaje wolniejszy i jest używany tylko,
gdy potrzebna jest reakcja ucieleśniona. Fizyczna akceptacja serw nadal jest osobnym
testem stanowiskowym.

Dokumenty: [ARCHITECTURE.md](ARCHITECTURE.md), [HARDWARE.md](HARDWARE.md),
[docs/FEATURE_MATRIX.md](docs/FEATURE_MATRIX.md) oraz [docs/PROTOCOL.md](docs/PROTOCOL.md).
Rozmowa: [docs/CONVERSATION.md](docs/CONVERSATION.md), benchmark:
[docs/CONVERSATION_BENCHMARK.md](docs/CONVERSATION_BENCHMARK.md), akceptacja:
[docs/CONVERSATION_ACCEPTANCE.md](docs/CONVERSATION_ACCEPTANCE.md).
