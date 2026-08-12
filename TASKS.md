# Zadania

## VALE 0.9 — Product Integration / Unified Presence

- [x] analiza v0.8.1 i jedna gałąź integracyjna;
- [x] ArmGeometry z oficjalnego URDF i jawne aproksymacje VALE;
- [x] MotionState, TargetPose, MotionTrajectory, MotionLayer i style;
- [x] delta-time, fixed-step, velocity/acceleration/jerk limits;
- [x] wspólny ExpressionPlan, brwi, powieki, gaze i turn phase;
- [x] barge-in tekst/mikrofon i interruptible response;
- [x] InitiativeController z cost/value, privacy, quiet, cooldown i budget;
- [x] prompt hierarchy oraz naturalny krótki polski;
- [x] LIVE/LAB/SYSTEM, Motion Test, Character Replay, compute modes;
- [x] DFR1262 2400 × 1080 i responsywna typografia od 11 px;
- [x] testy automatyczne i dokumentacja acceptance;
- [ ] finalny CAD i fizyczna kalibracja kompletnego RoArm-M2-S;
- [ ] manualna sesja głosowa i akceptacja mechaniki.

## VALE 0.8 — Ambient Companion / Control Room

- [x] wspólne serializowalne modele stanu;
- [x] bounded EventBus i realtime SSE;
- [x] tekst, mikrofon, lokalny LLM, STT i TTS w jednym runtime;
- [x] SocialContext, regulatory InternalState i jawny SocialIntent;
- [x] Personality Policy rozdzielona od stanu i pamięci;
- [x] Observer/Decision Trace bez chain-of-thought;
- [x] lokalna pamięć presence z provenance i polityką SELF_HISTORY;
- [x] BodyPose, ArmPose, FaceState, GazeTarget i Digital Twin;
- [x] Control Room LIVE oraz SIMPLE/ADVANCED;
- [x] Character Lab z live update/reset/save/load;
- [x] Scenario Lab przez ten sam Behavior Engine;
- [x] degraded mode, status providerów i opóźnienia etapów;
- [x] test rzeczywistej kamery, mikrofonu i rozmowy na lokalnym Qwen;
- [ ] pełne IK oraz fizyczny RoArm-M2-S actuator;
- [ ] dziesięcioturowy acceptance głosowy w docelowym pokoju;
- [ ] test cloud provider po świadomym skonfigurowaniu klucza;
- [ ] scalenie v0.8 po zielonym CI.

## VALE 0.7 — Cognitive & Conversation Integration

- [x] rozpocząć gałąź 0.7 po scaleniu 0.6 do main;
- [x] lokalny Qwen3/llama.cpp ze strukturalnym `CognitiveResponse`;
- [x] kontekst sceny, niepewność, grounding i brak bezpośredniego `MotionCommand`;
- [x] pamięć SQLite z consent/delete/session-only;
- [x] STT/VAD/TTS oraz tekstowe i model-missing fallbacki;
- [x] reakcje semantyczne twarzy i gesty 2DOF przez MotionPlanner;
- [x] prywatność camera/mic/memory/full, GUI i jeden setup Windows;
- [x] realny benchmark dwóch modeli na RTX 4050;
- [x] testy automatyczne i dokumentacja acceptance;
- [ ] ręczny test mikrofonu, głośników i naturalności;
- [ ] fizyczny bench test serw po kalibracji;
- [ ] zielony CI i scalenie PR 0.7.0.

## VALE 0.6 — Unified Embodied Perception & Motion

- [x] scalić V3 i V3.1 do main przed rozpoczęciem integracji;
- [x] jedna aplikacja, jeden World State i jedna ścieżka decyzyjna;
- [x] SimulatorActuator i SerialESP32Actuator za tym samym Motion Plannerem;
- [x] latched E-stop, osobny reset/enable i fail-closed reconnect;
- [x] firmware v2 oraz BUILD SUCCESS;
- [x] SAFE_BENCH_TEST, kreator kalibracji i dokumentacja hardware;
- [x] mock serial, same-logic, attention, privacy, GPU lifecycle i V4 packet tests;
- [ ] wykonać fizyczną kalibrację dwóch nieobciążonych serw;
- [ ] wykonać test odłączenia USB i 10-minutową akceptację naturalności;
- [ ] zatwierdzić PR 0.6.0 po zielonym CI.

## V3 — ukończone

- [x] Scene World Model, ObjectTracker, SceneGraph i SQLite metadata memory
- [x] H-OI, pointing ray, scene changes, zones i room scan
- [x] facial cues z temporal smoothing bez inferencji emocji
- [x] model scheduler/manager oraz opcjonalne providery
- [x] GUI/overlay, testy syntetyczne, dokumentacja i przegląd licencji

## Human Understanding Lab V2 — wykonane programowo

- [x] Observation/Action/Inference/Pattern z jawnym źródłem dowodu.
- [x] TemporalFeatureExtractor i wymienny ActionRecognitionProvider.
- [x] Semantic events, deduplikacja, EpisodeBuilder i bounded World Model.
- [x] Novelty, social salience, BehaviorIntent, cooldown i habituacja.
- [x] Integracja BehaviorIntent → Attention bez bezpośredniego MotionCommand.
- [x] RoutineMiner, metadata-only SQLite i opt-in personal action dataset.
- [x] Event-driven SemanticVisionProvider, RAM buffer, schema validation i fusion.
- [x] GUI inspector, timeline, telemetria V2, replay V2, benchmark i dokumentacja.
- [ ] Wykonać wszystkie scenariusze `HUMAN_UNDERSTANDING_EXPERIMENTS.md` na żywo.
- [ ] Zdecydować po testach, czy V3 potrzebuje małego ONNX action modelu.

## Human Perception Lab V1 — wykonane programowo

- [x] Wymienny `HumanPoseProvider` i lokalny MediaPipe Pose + Hand.
- [x] Jawne `HumanObservation`, image/world coordinates i podstawowe punkty dłoni.
- [x] Stabilny sesyjny `PersonTrack`, primary target i API gotowe na wielu kandydatów.
- [x] Ograniczony `HumanMotionHistory` bez klatek obrazu.
- [x] Temporalny `ActivityInterpreter`, histereza sit/stand i HumanEventBus.
- [x] Walking/moving, approach/retreat, leaning i sudden movement.
- [x] Raised hands, wave i proste pointing.
- [x] Face → torso/body fallback oraz eyes-first/head-second dla gestów.
- [x] Latest-frame worker, metryki FPS/latency/drop i fail-safe V0.
- [x] Overlay FACE/POSE/HANDS/EVENTS oraz mini-szkielet w Digital Twin.
- [x] Privacy czyści percepcję; Emergency Stop zachowuje absolutny priorytet.
- [x] Rozszerzona telemetria i replay geometrii bez obrazu.
- [x] Testy syntetyczne bez kamery oraz dokumentacja eksperymentów.
- [ ] Wykonać wszystkie scenariusze na żywo z użytkownikiem i zebrać screenshoty.
- [ ] Dostroić progi gestów i sit/stand do finalnego ustawienia kamery.

## Motion Lab V0 — wykonane

- [x] Vision / Attention / Motion / Actuator / Face / UI / Telemetry.
- [x] RAW/VALE, deadzone, smoothing, histereza i motion limits.
- [x] Jedno okno, digital twin, eyes-first, blink, stop i privacy.
- [x] Profile, camera probe, recording, replay, testy i dokumentacja.
- [ ] Wykonać 9 scenariuszy fizycznie z Creative Live! Cam.
- [ ] Potwierdzić realne limity i kierunki dwóch serw.
- [ ] Zdecydować o usunięciu kopii repozytorium z `scripts/`.

## DONE

- [x] Utworzenie i publikacja repozytorium GitHub.
- [x] Struktura pakietu i centralna konfiguracja YAML.
- [x] Kamera USB i odporna obsługa błędu otwarcia.
- [x] Wykrywanie największej twarzy.
- [x] Wykrywanie twarzy frontalnej, obu profili i lekkiego pochylenia.
- [x] Interaktywny wybór kamery USB z lokalnym zapisem ustawienia.
- [x] Normalizacja przesunięcia względem środka obrazu.
- [x] Martwa strefa i wygładzanie wejścia.
- [x] Limity prędkości, przyspieszenia i mechaniczne osi.
- [x] Tryb symulacji bez ESP32.
- [x] Adapter portu szeregowego.
- [x] Firmware ESP32 z watchdogiem i ponownym ograniczeniem kątów.
- [x] Prosta twarz, źrenice i mruganie.
- [x] Narzędzie bezpiecznej kalibracji ręcznej.
- [x] Testy jednostkowe logiki śledzenia.
- [x] GitHub Actions dla Windows/Python 3.12.
- [x] Uruchamianie instalacji, symulacji i testów plikami `.bat`.
- [x] Samodzielny test instalacji bez kamery, GUI i ESP32.
- [x] Pierwsze uruchomienie symulacji na komputerze właściciela.

## IN PROGRESS

- [ ] Walidacja wielokierunkowego detektora na Creative Live!Cam.
- [ ] Weryfikacja pierwszego przebiegu GitHub Actions.
- [ ] Test na fizycznym ESP32 i mechanizmie pan–tilt.
- [ ] Kalibracja rzeczywistych limitów oraz kierunków osi.
- [ ] Test zachowania po odłączeniu USB podczas ruchu.

## TODO

- [ ] Jawny automat stanów zachowania.
- [ ] Stabilizacja celu między kolejnymi detekcjami.
- [ ] Dokładniejszy detektor DNN jako wymienny provider.
- [ ] Tryb prywatności kamera/mikrofon.
- [ ] Więcej stanów i animacji twarzy.
- [ ] STT, LLM i TTS po ustabilizowaniu ruchu.

## BLOCKED

Brak zadań zablokowanych programowo. Walidacja ruchu fizycznego wymaga złożonego sprzętu.
