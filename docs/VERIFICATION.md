# Weryfikacja VALE 0.1.1

Data przeglądu: 2026-08-04.

## Wykonane kontrole

- kompilacja wszystkich modułów Pythona,
- import krytycznych zależności,
- test konfiguracji YAML,
- test ładowania detektora Haar,
- test bezpiecznych limitów trackera,
- test symulowanego kontrolera głowy,
- test kamery zastępczej `CAMERA OFFLINE`,
- test generowania obrazu twarzy bez otwierania okna,
- test wizualizatora ruchu,
- pełny zestaw pytest z raportem pokrycia,
- start pełnej pętli symulacji w wirtualnym środowisku graficznym,
- ograniczenie głównej pętli do skonfigurowanego `target_fps`.

## Wynik lokalny

- 13 testów zakończonych powodzeniem,
- tracker: 100% pokrycia,
- testy wykonane bez fizycznej kamery, ESP32 i serw,
- środowisko kontrolne: Python 3.13.5, OpenCV 4.13.0, NumPy 2.3.5, PyYAML 6.0.3.

Projekt deklaruje Python 3.12+; docelowy workflow GitHub Actions używa Pythona 3.12 na Windows.

## Ograniczenia weryfikacji

Nie wykonano jeszcze:

- testu obrazu z rzeczywistej kamery na komputerze właściciela,
- testu okien OpenCV na Windows,
- kompilacji firmware przez PlatformIO,
- testu komunikacji z fizycznym ESP32,
- testu serw i mechanizmu pan–tilt,
- testu odłączenia USB podczas ruchu.

Wynik potwierdza poprawność warstwy programowej i symulacyjnej, ale nie zastępuje walidacji sprzętowej.
