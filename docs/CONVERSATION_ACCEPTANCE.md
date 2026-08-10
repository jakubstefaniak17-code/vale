# VALE 0.7 — acceptance checklist

## Automatycznie potwierdzone

- [x] zamknięty schemat `CognitiveResponse` i fail-closed parsing;
- [x] nieistniejący obiekt nie może zostać celem spojrzenia;
- [x] wysoka niepewność obniża confidence i jest wypowiadana;
- [x] odpowiedź o trzymanym przedmiocie pochodzi z World State;
- [x] pamięć jawna, usuwanie, session-only i niepotwierdzone wnioski LLM;
- [x] pełna Privacy nie wywołuje modelu i nie zapisuje dialogu;
- [x] automat tur, interrupt i VAD hysteresis;
- [x] cooldown, budget, habituation i naturalny `NO_REACTION`;
- [x] priorytety FaceIntent i oddzielne brwi/squint;
- [x] gest głowy zwraca tylko `HeadPose`; conversation nie importuje `MotionCommand`;
- [x] GPU arbiter blokuje ciężki VLM podczas rozmowy;
- [x] LLM, STT i TTS mają jawne fallbacki;
- [x] testy regresji wcześniejszych wersji pozostają zielone.

## Potwierdzone na komputerze docelowym 2026-08-10

- [x] Windows 11, Intel i5-13420H, 15,6 GB RAM;
- [x] RTX 4050 Laptop 6140 MB, CUDA offload aktywny;
- [x] Qwen3 4B ładuje się lokalnie w ok. 3,1 s;
- [x] dwa modele wykonały po osiem pełnych tur strukturalnych;
- [x] faster-whisper small ładuje się na CPU/int8;
- [x] Piper generuje polskie audio 22050 Hz w RAM;
- [x] brak API key i brak połączenia z chmurą po instalacji.

## Do wykonania ręcznie przez użytkownika

- [ ] 10 rozmów tekstowych w GUI, w tym przerwanie `Esc`;
- [ ] 10 wypowiedzi z mikrofonem: cisza, krótka i długa fraza;
- [ ] odsłuch polskiego Piper na docelowych głośnikach;
- [ ] przełącz Camera/Mic/Memory/Full Privacy i potwierdź etykiety;
- [ ] zrób screenshot LISTENING, THINKING, SPEAKING i PRIVACY;
- [ ] oceń 20 reakcji niewerbalnych w skali 1–5; część tur ma nie mieć gestu;
- [ ] osobno: fizyczna kalibracja serw, E-stop i utrata USB według `HARDWARE.md`.

Stan fizyczny pozostaje `PHYSICAL ACCEPTANCE PENDING`, dopóki testy mechaniki nie
zostaną podpisane.
