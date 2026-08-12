# VALE 0.8.1 — Control Room 2.0 / Cognitive Digital Twin

VALE 0.8.1 jest działającym prototypem fizycznego towarzysza AI. Jedna aplikacja łączy
kamerę, wykrywanie obecności, rozmowę tekstową i głosową, pamięć, jawny stan
wewnętrzny, wybór intencji, subtelną twarz oraz symulowane ciało przyszłego robota.

## Uruchomienie na Windows

1. Przy pierwszym użyciu uruchom `1_SETUP_VALE.bat` i wybierz instalację zalecaną.
2. Uruchom `2_START_VALE.bat`.
3. VALE otworzy w domyślnej przeglądarce `http://127.0.0.1:8765`.

Nie trzeba otwierać PowerShella. Jeśli strona nie otworzy się automatycznie, wpisz
adres `http://127.0.0.1:8765` w Chrome, Edge albo przeglądarce Codex.

## Control Room 2.0

- **VALE Stage** — pełny Digital Twin 4DOF z bazą, przegubami, ekranem i kamerą;
- **Conversation** — przestronny panel tekstu, mikrofonu i streamowanej odpowiedzi;
- **Perception** — mały, rozszerzalny podgląd kamery z track ID i confidence;
- **Simulation** — pełnoekranowy widok robota do demonstracji i strojenia;
- **Face** — ten sam renderer twarzy w formacie przyszłego ekranu AMOLED;
- **State & Trace** — diagnostyka dostępna w drawerze, a nie na głównej scenie;
- **Character / Scenarios / Memory / System / History** — osobne laboratoria;
- **System** — prawdziwe FPS, tempo runtime, payload i opóźnienia providerów.

## Tryb lokalny i opcjonalna chmura

Domyślnie VALE używa lokalnego Qwen3-4B, faster-whisper, Piper, OpenCV i SQLite.
Chmura nie jest wymagana. Można jednak utworzyć lokalny plik `.env`:

```env
VALE_LLM_PROVIDER=cloud
VALE_LLM_API_KEY=twoj_klucz
VALE_LLM_MODEL=your-provider-model
VALE_LLM_BASE_URL=https://api.openai.com/v1
```

Klucz nigdy nie trafia do repozytorium. Bez klucza system uruchamia się w trybie
ograniczonym zamiast się wywracać. Obraz kamery nie jest automatycznie wysyłany do
chmury; obecny cloud provider dotyczy wyłącznie tekstowego LLM.

## Degraded mode

- brak kamery → nadal działa tekst i pozostały runtime;
- brak mikrofonu lub STT → nadal działa pole tekstowe;
- brak TTS → odpowiedź pozostaje widoczna;
- brak LLM → Control Room jasno pokazuje przyczynę;
- błąd Digital Twin → cognition i rozmowa pozostają oddzielone;
- brak ESP32 → używany jest `SimulatorActuator`.

## Bezpieczeństwo i prywatność

LLM wybiera wyłącznie semantyczną intencję. Nie może wysłać kątów przegubów ani
`MotionCommand`. Fizyczny ruch nadal musi przejść przez Motion Planner, limity,
E-stop i Actuator. Przycisk prywatności zatrzymuje mikrofon i usuwa kontekst wizualny.
VALE nie zapisuje pełnego wideo ani surowego audio; log sesji zawiera zdarzenia,
decyzje, tekst, providera i opóźnienia.

`3_START_VALE_HARDWARE.bat` pozostaje wyłącznie narzędziem stanowiskowym dla
skalibrowanego ESP32 i mechaniki. Control Room 0.8.1 używa bezpiecznego Digital Twin.

## Uruchamianie techniczne

```text
python -m vale
python -m vale.app.control_room --no-browser
pytest
ruff check .
mypy src/vale
vale-self-test
```

Wymagany jest Python 3.12. Node.js nie jest potrzebny: Control Room jest lekką,
lokalną aplikacją webową serwowaną bezpośrednio przez runtime Pythona.

## Najważniejsze dokumenty

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [docs/CONTROL_ROOM.md](docs/CONTROL_ROOM.md)
- [docs/CONTROL_ROOM_2.md](docs/CONTROL_ROOM_2.md)
- [docs/V0_8_ACCEPTANCE.md](docs/V0_8_ACCEPTANCE.md)
- [HARDWARE.md](HARDWARE.md)
- [DECISIONS.md](DECISIONS.md)
- [CHANGELOG.md](CHANGELOG.md)
