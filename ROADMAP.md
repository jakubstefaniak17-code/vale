# Roadmap VALE

## Zrealizowane programowo — 0.9.1

- [x] prawdziwy Digital Twin Three.js z oficjalnym URDF i meshami RoArm-M2-S;
- [x] deterministyczny kinematic chain J1–J4 i testy FK;
- [x] ekran DFR1262 jako tekstura 3D, prototyp bazy, mountu i kamery;
- [x] delta-time trajectory z synchronizacją, velocity/acceleration i smooth stop;
- [x] attention cascade eyes-first, filtr celu i brak ciągłego breathing;
- [x] orbit, PRODUCT/ENGINEERING, wymiary, workspace, frustum i grid;
- [x] Joint Inspector, metryki jitteru, Pose Editor i motion replay;
- [x] kontrakt RoArm JSON, provenance oraz sześć obrazów regresji wizualnej.

Następny etap hardware: finalny CAD adaptera i shellu, pomiar masy/środka ciężkości,
pełny collision envelope, kalibracja zer/kierunków oraz ostrożny test E-stop bez
obciążenia. Do tego czasu actuator pozostaje przygotowany, lecz niewłączony.

## Zrealizowane programowo — 0.9.0

- [x] jeden produktowy runtime i `RuntimeSnapshot`;
- [x] oficjalna geometria RoArm-M2-S i hierarchia J1–J4;
- [x] profil ekranu DFR1262 2400 × 1080;
- [x] delta-time MotionEngine z limitami velocity/acceleration/jerk;
- [x] wspólny ExpressionPlan, brwi i fazy turn-taking;
- [x] bezpieczny barge-in oraz ograniczona inicjatywa;
- [x] poziomy idle bez ciągłego ruchu przegubów;
- [x] Motion Test, Character Replay i compute modes;
- [x] Control Room LIVE/LAB/SYSTEM i metryki płynności;
- [x] automatyczna akceptacja 30/60/144 FPS.

Następny etap sprzętowy: finalny CAD mocowania, masa/bezwładność, collision envelope,
sterownik czterech osi RoArm, kalibracja i fizyczny acceptance. Następny etap jakości:
10-turowy test głosowy, test barge-in na mikrofonie oraz dłuższa sesja inicjatywy.

## Zrealizowane programowo — 0.8.1

- [x] produktowy układ LIVE: VALE Stage 65% i Conversation 35%;
- [x] pełny Digital Twin 2.5D z bazą, 4DOF, ekranem i kamerą;
- [x] wspólny renderer twarzy, naturalne mruganie, gaze i mikroekspresje;
- [x] lokalna interpolacja ruchu przy częstotliwości odświeżania ekranu;
- [x] oddzielny strumień kamery i wolniejszy kanał stanu kognitywnego;
- [x] tryby Simulation i Face Only;
- [x] osobne Character, Scenarios, Memory, System i History;
- [x] telemetry wydajności, testy runtime i smoke test działającego GUI.

## Zrealizowane programowo — 0.8.0

- [x] działający Ambient Companion z kamerą, tekstem, głosem i twarzą;
- [x] Control Room jako główne środowisko obserwacji i strojenia;
- [x] stan świata, relacji, pamięci i regulatory zachowania;
- [x] SocialIntent, BehaviorPlan, Observer i `NO_RESPONSE`;
- [x] semantyczne embodiment przyszłego ramienia RoArm-M2-S;
- [x] lokalny runtime z opcjonalnym cloud LLM za provider abstraction;
- [x] telemetry opóźnień i jawny degraded mode;
- [x] Character Lab, Scenario Lab, testy i dokumentacja.

Najważniejsze kroki do v0.9: pełna kinematyka i RoArm actuator, 10-turowe testy
głosowe, strojenie obecności na dłuższych sesjach oraz świadomy benchmark local/cloud.

## Zrealizowane programowo — 0.7.0

- [x] lokalny polski dialog tekst/głos bez chmury;
- [x] strukturalny kontekst, response schema i grounding względem World State;
- [x] pamięć za zgodą, usuwanie i rozdzielenie faktu od wniosku;
- [x] semantyczne zachowania twarzy/głowy z budżetem i habituacją;
- [x] GPU scheduling, jawne fallbacki, GUI, setup, benchmark i testy;
- [ ] manualny test mikrofonu/głośników oraz 20 ocen naturalności;
- [ ] fizyczna akceptacja gestów po kalibracji nieobciążonych serw.

## Zrealizowane programowo — 0.6.0

- [x] jeden entrypoint `python -m vale` i jeden Unified World State;
- [x] pełne V3.1 → Attention → MotionPlanner → wymienny Simulator/ESP32;
- [x] wspólny finalny MotionCommand i Digital Twin;
- [x] zatrzaskowy E-stop, jawne enable, heartbeat, reconnect fail-closed i watchdog;
- [x] firmware protocol v2, sekwencje, limity, neutral i udana kompilacja PlatformIO;
- [x] SAFE_BENCH_TEST, kreator kalibracji i trzy czytelne launchery Windows;
- [x] strukturalny ConversationContextPacket dla przyszłej fazy.

Przed montażem mechaniki pozostają testy stanowiskowe nieobciążonych serw, kierunków,
limitów i utraty USB. Następny etap programowy: Conversation & Cognitive Integration,
ale dopiero po fizycznej akceptacji ruchu.

## Zrealizowane — V3.1 / 0.5.1

- [x] lokalna mapa głębi i kontrola planu dla interakcji,
- [x] dynamiczny Grounding DINO uruchamiany zdarzeniowo,
- [x] eksperymentalny SmolVLM2 z ograniczonym buforem RAM i ścisłym fallbackiem,
- [x] lifecycle modeli, GPU arbiter i rezerwa dla przyszłej rozmowy,
- [x] jeden Attention Manager oraz Interaction Comfort Model,
- [x] GUI Local AI, instalator wyboru, weryfikacja SHA i benchmark sprzętowy.

Rekomendacja V4: użyć `ConversationContextPacket` jako jedynego wejścia kontekstu sceny
do osobnej warstwy dialogu. Nie przekazywać surowych klatek i nie omijać arbitra GPU.

## Zrealizowane — V3 / 0.5.0

- [x] stabilne obiekty, głębokość względna, strefy i graf sceny,
- [x] interakcje, wskazywanie, zmiany i pamięć sceny,
- [x] bezpieczne behavior intents i GUI V3,
- [x] providery opcjonalne, scheduler, budżety i rejestr licencji.

V4 nie jest planowane w tym etapie; kolejny zakres wymaga osobnej decyzji projektowej.

## Human Understanding Lab V2 — DONE programowo

Wersja 0.4.0 zawiera action recognition, semantic events, episodes, World Model,
novelty, social salience, Behavior Engine, habituację, routine candidates, SQLite,
semantic vision abstraction, fusion, replay i inspector GUI. Pozostaje stanowiskowy
test akceptacyjny i strojenie progów na żywo.

Rekomendacja dla V3: najpierw zebrać jawnie oznaczone sekwencje geometrii oraz
porównać reguły z małym modelem ONNX. Następnie można dodać lokalny semantic
reasoning nad World Model, bez streamowania obrazu i bez sterowania serwami.

## Human Perception Lab V1 — DONE programowo

Wersja 0.3.0 dodaje lokalne pose/hands, stabilny track sesyjny, historię czasową,
aktywności, gesty, HumanEvents, attention oparty na całym człowieku, mini-szkielet,
telemetrię i replay geometrii. Pozostaje wykonanie scenariuszy na żywo oraz strojenie
progów na Creative Live!Cam przed zamrożeniem parametrów.

Następny rekomendowany krok: testy eksperymentalne V1, kalibracja progów dla pokoju
użytkownika, a następnie bezpieczne podłączenie ESP32 i nieobciążonych serw. Mowa,
LLM, pamięć i osobowość pozostają poza tym etapem.

## Najbliższy krok po Motion Lab V0

Stanowiskowy prototyp: ESP32, dwa nieobciążone serwa, zewnętrzne 5 V, wspólna masa
i wąskie zakresy. Wysłać te same MotionCommand, sprawdzić neutral, znaki osi,
opóźnienie serial i fizyczny wyłącznik zasilania, dopiero potem dołączyć głowę.

## M0 — fundament repozytorium — DONE

Struktura pakietu, konfiguracja, logowanie, testy, CI, dokumentacja i uruchamianie na Windows bez terminala.

## M1 — wizja, śledzenie i ruch — IN PROGRESS

MVP działa na komputerze właściciela, ma wielokierunkowe wykrywanie twarzy, wybór kamery USB i adapter ESP32. Pozostaje walidacja nowego detektora na Creative Live!Cam, kalibracja na rzeczywistym mechanizmie, test utraty USB i strojenie regulatora.

## M2 — twarz i jawny automat zachowania

Więcej stanów twarzy, płynniejsze powieki, ruch bezczynności, priorytety zdarzeń i tryb prywatności.

## M3 — słuchanie i odpowiedź głosowa

Wymienne STT, LLM i TTS, język polski, krótkie odpowiedzi oraz jawna sygnalizacja wysyłania danych do chmury.

## M4 — pamięć lokalna

SQLite, fakty i preferencje, poziom pewności oraz polecenia zapisu, usuwania i eksportu.

## M5 — osobowość i relacja

Stałe cechy, nastrój liczbowy, relacja z osobą oraz wpływ na mimikę, ruch i długość wypowiedzi.

## M6 — proaktywność i integracje

Tryby rozmowny, cichy, DND i nocny, zdarzenia oraz narzędzia domowego asystenta.
