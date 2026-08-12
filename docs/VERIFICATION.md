# Weryfikacja VALE 0.5.1

## Local AI & Social Presence V3.1

Automatyczna bramka obejmuje 126 testów, Ruff, mypy strict, compileall i self-test.
Ciężkie providery są zastępowane atrapami, dlatego CI nie wymaga GPU ani wag. Lokalnie
`3_SPRAWDZ_VALE.bat` sprawdza CUDA, nazwę GPU, VRAM oraz SHA256 wszystkich wybranych
modeli. Benchmark Creative Live!Cam jest opisany w `LOCAL_AI_BENCHMARKS.md`.

## Scene & World Understanding V3

Automatyczna bramka obejmuje 116 testów, Ruff i mypy strict. Testy V3 sprawdzają
stabilność ID, graf, depth fallback, strefy, interakcje, wskazywanie, facial cues,
SQLite bez obrazów, privacy clear, model budgets oraz brak bezpośredniej komendy ruchu.

Po instalacji modeli wykonaj procedurę kamerową z `docs/SCENE_EXPERIMENTS.md`.
Brak modelu sceny jest obsługiwanym fallbackiem i nie może zepsuć V2.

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

## Weryfikacja v0.9.2 — 2026-08-12

- `pytest`: 249/249 testów zakończonych powodzeniem;
- `ruff check .`: bez błędów;
- `mypy src/vale`: bez błędów w 140 plikach źródłowych;
- walidacja składni obu modułów JavaScript: poprawna;
- lokalny runtime zwrócił kontrakt wersji `0.9.2`;
- test przeglądarkowy potwierdził działanie celu syntetycznego LEFT 30,
  `PAUSE`, `STEP`, osobnych kątów LOGICAL/URDF/HARDWARE i brak błędu modułu;
- backend i render Three.js zgodnie raportowały błąd kierunku ekranu rzędu 1–2°;
- po obrocie kamery ORBIT wektor `DISPLAY_FACE forward` pozostał identyczny.

Weryfikacja nie obejmuje ruchu fizycznego. Transform adaptera `VALE_HEAD_V01`, masa,
środek ciężkości, kolizje i limity obciążeniowe wymagają pomiaru CAD i stanowiska.
