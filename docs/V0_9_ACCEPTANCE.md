# VALE 0.9 — Acceptance

## Automatyczne kryteria

- pełny zestaw testów Python przechodzi;
- ruff i mypy przechodzą;
- pozycja po tym samym czasie jest zgodna przy 30, 60 i 144 Hz;
- velocity, acceleration i jerk nie przekraczają profilu;
- RuntimeSnapshot zawiera geometrię, ExpressionPlan i compute mode;
- privacy/quiet/busy/cooldown/budget blokują inicjatywę;
- interfejs zawiera LIVE, LAB, SYSTEM, DFR1262 i Motion Test;
- nie ma niezależnych sinusoid na przegubach.

## Manualna sesja produktu

1. Uruchom `2_START_VALE.bat` i potwierdź LIVE.
2. Obserwuj nieruchomy idle przez 60 s: brak drżenia J4 i mechanicznego „oddychania”.
3. W LAB uruchom wszystkie sekwencje ruchu i sprawdź płynny powrót.
4. Uruchom USER ENTERS, USER LOOKS AWAY, USER INTERRUPTS, VALE INITIATES i ERROR.
5. Podczas generowania odpowiedzi wpisz nową wiadomość; stara tura ma się zatrzymać.
6. Sprawdź brwi i powieki w LISTENING, THINKING, SPEAKING i ERROR.
7. Włącz privacy: kamera, mikrofon i inicjatywa mają zostać wyłączone.
8. Sprawdź widoki 1366, 1536, 1920 i 2560 px oraz ekran 2400 × 1080.
9. W SYSTEM potwierdź FPS, wariancję czasu klatki, dropped frames i pose stability.

## Status sprzętu

`PHYSICAL ACCEPTANCE PENDING`. Pozytywny test symulacji nie zezwala na automatyczne
włączenie prawdziwego ramienia.
