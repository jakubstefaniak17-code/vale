# Weryfikacja VALE 0.1.2

Data przeglądu: 2026-08-04.

## Wykonane kontrole

- kompilacja wszystkich modułów Pythona,
- import krytycznych zależności,
- test konfiguracji YAML,
- test ładowania wielokierunkowego detektora Haar,
- test mapowania lewego profilu z odbitego obrazu,
- test mapowania ramki z obróconego obrazu,
- test lokalnego zapisu i odczytu wybranej kamery,
- test bezpiecznych limitów trackera,
- test symulowanego kontrolera głowy,
- test kamery zastępczej `CAMERA OFFLINE`,
- test generowania obrazu twarzy bez otwierania okna,
- test wizualizatora ruchu,
- pełny zestaw pytest z raportem pokrycia,
- automatyczny self-test bez kamery, GUI i ESP32,
- pomiar wydajności wielokierunkowego detektora na pustej klatce 640 × 480.

## Wynik lokalny

- 20 testów zakończonych powodzeniem,
- tracker: 100% pokrycia,
- detektor twarzy: 85% pokrycia,
- cały projekt: 61% pokrycia,
- self-test zakończony powodzeniem,
- wielokierunkowy detektor przetwarzał pustą klatkę kontrolną znacznie szybciej niż docelowe 20 FPS,
- środowisko kontrolne: Python 3.13.5, OpenCV 4.13.0, NumPy 2.3.5, PyYAML 6.0.3.

Projekt deklaruje Python 3.12+; docelowy workflow GitHub Actions używa Pythona 3.12 na Windows.

## Potwierdzone na komputerze właściciela

- instalacja zależności na Windows,
- uruchomienie symulacji,
- obraz z kamery,
- wykrywanie frontalnej twarzy,
- podążanie źrenic za użytkownikiem.

## Ograniczenia weryfikacji

Nie wykonano jeszcze po aktualizacji 0.1.2:

- testu obu profili i pochylenia na Creative Live!Cam,
- identyfikacji nazwy urządzenia przez system — wybór odbywa się po obrazie i indeksie,
- kompilacji firmware przez PlatformIO,
- testu komunikacji z fizycznym ESP32,
- testu serw i mechanizmu pan–tilt,
- testu odłączenia USB podczas ruchu.

Wynik potwierdza poprawność warstwy programowej i symulacyjnej. Skuteczność nowego detektora przy realnym obrocie głowy musi zostać potwierdzona przez użytkownika po instalacji aktualizacji.
