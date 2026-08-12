# VALE 0.9.2 — Embodiment Calibration & Motion Lab

VALE 0.9 jest jednym lokalnym produktem łączącym rozmowę, percepcję, osobowość,
pamięć, inicjatywę i cyfrowe ciało przyszłego robota. Główny ekran składa się z dwóch
rzeczy: żywego modelu VALE oraz rozmowy. Laboratoria ruchu, charakteru i diagnostyka
są dostępne osobno i używają dokładnie tego samego runtime.

## Uruchomienie na Windows

1. Przy pierwszym użyciu uruchom `1_SETUP_VALE.bat`.
2. Uruchom `2_START_VALE.bat`.
3. Otworzy się `http://127.0.0.1:8765`.

`3_START_VALE_HARDWARE.bat` jest wyłącznie narzędziem stanowiskowym po wykonaniu
kalibracji i nie jest potrzebny do zwykłego uruchomienia produktu.

Nie trzeba otwierać PowerShella. Jeżeli przeglądarka nie otworzy się automatycznie,
wpisz powyższy adres w Chrome, Edge lub przeglądarce Codex.

## Co jest nowe w 0.9.2

- jawny łańcuch ramek `WORLD → BASE → J1 → J2 → J3 → J4 → DISPLAY_MOUNT → DISPLAY_FACE`;
- stały model głowy `VALE_HEAD_V01`; kamera widza 3D nie może zmieniać geometrii robota;
- rozdzielone kąty logiczne, URDF i sprzętowe, w tym oficjalne `hand = π - J4`;
- tryb EoAT wrist ma jawny zakres 1.08–5.20 rad; logiczne J4=0° odpowiada
  sprzętowemu centrum π, a konfiguracja custom tool pozostaje wyłączona do CAD;
- `HeadPoseSolver` przelicza cel uwagi 3D na ograniczoną pozę całego ramienia J1–J4;
- `MECHANICAL_HOME` jest odrębny od pozycji `VALE_NEUTRAL`, która jest definiowana
  jako pozycja i orientacja ekranu;
- LAB ma syntetyczne cele 3D, wektor przodu ekranu, promień celu, błąd kątowy,
  pauzę, krok, reset i prędkości 0.1×–1×;
- tracking twarzy tworzy filtrowany `AttentionTarget` w ramie BASE, zamiast
  bezpośrednio sterować pan/tilt albo kątem J4.

Pełny raport kalibracji, źródła i nierozwiązane założenia są w
`docs/EMBODIMENT_CALIBRATION_V092.md`.

## Fundament 0.9.1

- Stage jest prawdziwą sceną Three.js/WebGL opartą na oficjalnym URDF i meshach
  Waveshare RoArm-M2-S, nie ilustracją CSS;
- ekran DFR1262 jest fizycznym elementem łańcucha J1–J4, a twarz jego CanvasTexture;
- LAB oferuje orbitę, widok inżynierski, wymiary, workspace, frustum, Joint Inspector
  i Pose Editor;
- pozycje są skalibrowane do prawdziwej geometrii, a synchronizowana trajektoria
  quintic zasila ten sam kontrakt, który obsłuży przyszły `RoArmActuator`;
- źródła, rewizje i wszystkie założenia prototypowe opisuje
  `docs/ROARM_DIGITAL_TWIN.md`.

Pozostałe warstwy rozmowy, percepcji i osobowości pochodzą z 0.9 bez redesignu.

## Fundament 0.9

- jeden `ExpressionPlan` koordynuje ciało, wzrok, brwi, powieki, mowę i fazę tury;
- jeden silnik delta-time składa pozę semantyczną, gaze i ograniczone gesty;
- ruch ma limity prędkości, przyspieszenia i jerk oraz zachowuje się tak samo przy
  30, 60 i 144 FPS;
- Digital Twin używa hierarchii J1–J4 oraz wymiarów z oficjalnego URDF RoArm-M2-S;
- ekran ma profil DFRobot DFR1262, 2400 × 1080; mocowanie i offset kamery są jawnie
  opisanymi założeniami VALE do czasu finalnego CAD;
- Face v2 ma brwi, asymetrię, powieki, gaze, mruganie i stany turn-taking;
- inicjatywa jest ograniczona przez wartość, koszt przerwania, cooldown, budżet,
  prywatność, tryb cichy i zajętość użytkownika;
- wpisanie lub rozpoczęcie słuchania w trakcie odpowiedzi działa jako barge-in;
- Control Room ma własną tożsamość VALE, trzy główne widoki i czytelność od 11 px;
- LAB zawiera sekwencje ruchu, scenariusze, nagrywanie/odtwarzanie zachowania i
  regulatory charakteru;
- SYSTEM udostępnia tryby `LOCAL`, `HYBRID`, `QUALITY`, opóźnienia i metryki ruchu.

## Jedna architektura

```text
Camera / microphone / text / scenario
                 ↓
  World + relationship + memory + state
                 ↓
     SocialIntent / InitiativeController
                 ↓
            BehaviorPlan
                 ↓
           ExpressionPlan
        ↙          ↓           ↘
      face    unified motion   speech
                    ↓
     simulator or safety-gated hardware
```

LLM wybiera treść i reakcję semantyczną. Nie generuje bezpośrednio kątów serw ani
`MotionCommand`. Ruch fizyczny nadal musi przejść przez planner, limity, E-stop i
actuator.

## Tryby obliczeń

- `LOCAL` — prywatność i modele dostępne na tym komputerze;
- `HYBRID` — lokalna percepcja/audio/pamięć oraz opcjonalny zdalny LLM;
- `QUALITY` — preferencja najlepszego skonfigurowanego modelu rozmowy.

Tryb nie omija zgody, prywatności ani bezpiecznych fallbacków. Bez modeli aplikacja
uruchamia się w trybie ograniczonym, a rozmowa tekstowa i Digital Twin pozostają
dostępne. Zmiana trybu zapisuje lokalną preferencję w `data/compute_mode.txt`; wybór
providera jest stosowany przy kolejnym uruchomieniu, żeby nie przerywać aktywnej
rozmowy ani przeładowywać modelu w tle.

## Ważne ograniczenie sprzętowe

VALE 0.9.2 jest zaawansowanym Digital Twin i runtime kalibracyjnym, ale nie jest jeszcze
gotowym sterownikiem fizycznego RoArm-M2-S z ekranem. Geometria została urealniona,
jednak mocowanie ekranu, masa, bezwładność, zasilanie, kolizje, końcowe limity i
kalibracja prawdziwych osi wymagają CAD oraz testów stanowiskowych. Samo podłączenie
mechaniki nie może automatycznie włączyć ruchu.

## Prywatność i bezpieczeństwo

- tryb prywatności zatrzymuje mikrofon i usuwa kontekst wizualny;
- nie są zapisywane pełne wideo ani surowe audio;
- pamięć `SELF_HISTORY` wymaga dowodu prawdziwego zdarzenia;
- inicjatywa nie może ominąć privacy/quiet/suppression;
- połączenie sprzętowe jest fail-closed i wymaga jawnego `ENABLE MOTION`;
- model językowy nigdy nie jest źródłem bezpośredniej komendy serwa.

## Uruchamianie techniczne

```text
python -m vale
python -m vale.app.control_room --no-browser
pytest
ruff check .
mypy src/vale
vale-self-test
```

## Dokumenty

- [ARCHITECTURE.md](ARCHITECTURE.md)
- [docs/PRODUCT_INTEGRATION_V090.md](docs/PRODUCT_INTEGRATION_V090.md)
- [docs/V0_9_ACCEPTANCE.md](docs/V0_9_ACCEPTANCE.md)
- [docs/CONTROL_ROOM.md](docs/CONTROL_ROOM.md)
- [HARDWARE.md](HARDWARE.md)
- [DECISIONS.md](DECISIONS.md)
- [CHANGELOG.md](CHANGELOG.md)
