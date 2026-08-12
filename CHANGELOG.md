# Changelog

## 0.9.1 — Hardware-grounded 3D Digital Twin

- zastąpiono ilustrację 2.5D prawdziwą sceną Three.js/WebGL z cieniami i kamerą 3D;
- zaimportowano oficjalny URDF, hierarchię i meshe Waveshare RoArm-M2-S;
- dodano deterministyczny `RobotDescription`, FK, profil hardware i jawne provenance;
- zamontowano prototyp VALE: bazę, kamerę oraz DFR1262 z twarzą jako CanvasTexture;
- dodano synchronizowane trajektorie quintic, limity dynamiki i attention cascade;
- rozbudowano LAB o orbitę, engineering view, wymiary, workspace, frustum, Joint
  Inspector i Pose Editor;
- przygotowano kontrakt `RoArmActuator` zgodny z oficjalnym protokołem JSON;
- dodano testy geometrii, FK, trajektorii, jitteru, uwagi, kolizji i renderera oraz
  sześć referencyjnych screenshotów.

## 0.9.0 — Product Integration / Natural Presence / Unified VALE

- zunifikowano semantyczną decyzję, ciało, ekran, gaze i mowę przez `ExpressionPlan`;
- dodano `ArmGeometry` oparty na oficjalnym URDF Waveshare RoArm-M2-S;
- dodano profil DFRobot DFR1262 2400 × 1080 i jawne założenia mocowania;
- zastąpiono frame-dependent interpolation silnikiem fixed-step delta-time;
- dodano limity velocity, acceleration i jerk, style ruchu i prawdziwy settled state;
- usunięto ciągłe sinusoidy z przegubów, dodano stopniowane idle;
- rozszerzono twarz o brwi, asymetrię, powieki i fazy turn-taking;
- dodano bezpieczny barge-in oraz InitiativeController z cooldownem i budżetem;
- przebudowano Control Room na LIVE, LAB i SYSTEM z tożsamością VALE;
- dodano Motion Test, Character Replay, LOCAL/HYBRID/QUALITY i metryki stabilności;
- dodano testy zgodności ruchu przy 30/60/144 FPS i kontrakty produktu.

## 0.8.1 — Control Room 2.0 / First Robot Simulation

- przebudowano LIVE w produktową scenę VALE z osobnym panelem rozmowy;
- dodano pełny Digital Twin 2.5D z bazą, czterema przegubami, kamerą i ekranem;
- BodyPose, gaze i FaceState sterują widocznym ruchem zamiast samymi etykietami;
- dodano wspólny renderer twarzy Digital Twin / Face Display, mruganie i mikrosakkady;
- dodano pełnoekranowe tryby Simulation i Face Only;
- kamera działa przez osobny strumień MJPEG, a ruch jest interpolowany lokalnie;
- diagnostykę przeniesiono do draweru oraz zakładki System;
- dodano performance telemetry, scenariusze widocznego ruchu, screenshoty i testy UI.

## 0.8.0 — Ambient Companion / Cognitive Digital Twin

- dodano nowoczesny lokalny Control Room z LIVE, SIMPLE/ADVANCED, Character Lab i Scenario Lab;
- oddzielono runtime od GUI przez serializowalny RuntimeSnapshot, EventBus i SSE;
- dodano jawne modele World/Person/Social/Self/Relationship/Internal/Memory/Behavior/Embodiment;
- dodano deterministyczny Presence Engine, SocialIntent i programowy Decision Trace;
- `NO_RESPONSE` jest pełnoprawną, testowaną decyzją;
- dodano konfigurowalny PresenceProfile i nieedytowalne wartości fundamentalne;
- dodano lokalny PresenceMemoryStore z sześcioma kategoriami oraz wymaganym evidence;
- wprowadzono BodyPose, ArmPose J1–J4, FaceState, GazeTarget i MotionStyle;
- dodano provider abstractions oraz opcjonalny OpenAI-compatible cloud LLM;
- zachowano lokalne Qwen3, Whisper, Piper, OpenCV i SQLite oraz jawny degraded mode;
- rozdzielono ładowanie audio od kolejki tekstowej, usuwając blokadę rozmowy przy starcie;
- rzeczywisty test: kamera i mikrofon działały, Qwen odpowiedział w 1,96 s;
- sesje zapisują metadata/decisions bez pełnego wideo i surowego audio.

## 0.7.0 — Cognitive & Conversation Integration

- przebudowano główne okno na prosty conversation-first chat bez kontrolek ruchu i surowej telemetrii;
- dodano szybkie odpowiedzi plain-text ze streamingiem (0,42 s do pierwszej treści, 1,10 s całość w teście);
- naprawiono ucinanie głosu przez adaptacyjny VAD, tolerancję pauzy i blokadę echa własnego TTS;
- dodano preload STT/TTS i strumieniowe odtwarzanie Piper;
- lokalny Qwen3 4B GGUF przez llama.cpp/CUDA i jawny model-missing/CPU fallback;
- `ConversationContextPacket` → zamknięty `CognitiveResponse` z fail-closed walidacją;
- faster-whisper small, energy VAD, Piper PL i tekstowy fallback;
- automat tury, interrupt, background worker i priorytet GPU dla rozmowy;
- strukturalna pamięć SQLite, polecenia zgody/usuwania i niepotwierdzone wnioski LLM;
- semantyczne reakcje, osobne brwi/squint/gaze oraz małe gesty głowy przez MotionPlanner;
- osobne Camera/Mic/Memory/Full Privacy i czyszczenie buforów;
- panel rozmowy GUI, jeden instalator Windows, realny benchmark dwóch modeli;
- 162 testy przed finalnym release QA; fizyczna akceptacja nadal oczekuje.

## 0.6.0 — Unified Embodied Perception & Motion

- scalono V3 i V3.1 do main, a integrację wykonano na aktualnej gałęzi głównej;
- utworzono jeden kanoniczny pipeline i `UnifiedWorldState`;
- podłączono pełną uwagę V3.1 do wspólnego Motion Plannera oraz Simulator/ESP32;
- dodano zatrzaskowy E-stop, jawny reset/enable, heartbeat, preflight i fail-closed reconnect;
- wprowadzono firmware protocol v2 z sekwencjami, watchdogiem, limitem i neutralem;
- dodano SAFE_BENCH_TEST, kalibrację ±1°, builder firmware i trzy launchery Windows;
- rozszerzono GUI, Local AI status, metadata-only ConversationContextPacket i testy;
- rozmowa, STT, TTS i LLM pozostają poza tym wydaniem.

## 0.5.1 — Local AI & Social Presence Lab V3.1

- rzeczywisty Depth Anything V2 Small z regionową medianą i zgodnością głębi interakcji,
- event-driven Grounding DINO oraz eksperymentalny SmolVLM2 z fail-closed JSON,
- zunifikowane Evidence, ostrożna fusion i strukturalny ConversationContextPacket,
- prawdziwy lifecycle modeli, pomiar RAM/VRAM, eviction, kolejka latest-wins i GPU arbiter,
- jeden Attention Manager, gaze decay, look-away/re-engagement, budżet reakcji i habituacja,
- panel Local AI, menu instalacji, kontrola SHA256 i benchmark Creative Live!Cam,
- uproszczony start na Windows: tylko trzy ponumerowane pliki instaluj/uruchom/sprawdź,
- 126 testów bez wymogu GPU w CI; brak STT, TTS, dialogu i pełnego LLM.

## 0.5.0 — Scene & World Understanding Lab V3

- lokalny ObjectDetectorProvider i stabilne tracki obiektów,
- jawna głębokość względna, kąty kamery i strefy pokoju,
- Scene Graph, interakcje człowiek–obiekt, wskazywanie i zmiany sceny,
- ostrożne blendshape facial cues z filtrem czasowym,
- pamięć SQLite bez obrazów oraz opcjonalna pamięć semantyczna,
- scheduler i budżet RAM/VRAM dla modeli zdarzeniowych,
- GUI V3, overlay `1..9`, Room Scan i bezpieczne intencje Attention,
- osobny instalator lekkich modeli i rejestr licencji.

## 0.4.0 — 2026-08-07

- dodano lokalny temporal action recognition nad znormalizowanym szkieletem,
- rozdzielono observation, recognized action, inference i learned pattern,
- dodano semantyczne zdarzenia, deduplikację, EpisodeBuilder i HumanWorldModel,
- dodano novelty, social salience, BehaviorIntent, cooldown i habituację,
- dodano bounded RoutineMiner oraz metadata-only SQLite,
- dodano event-driven SemanticVisionProvider, RAM-only buffer i evidence fusion,
- rozszerzono GUI, Digital Twin, telemetrię, replay i self-test,
- wersja nadal nie zapisuje obrazu i nie pozwala AI sterować serwami bezpośrednio.

## 0.3.0 — 2026-08-07

- dodano Human Perception Lab V1 z lokalnym MediaPipe Pose + Hand,
- dodano `HumanObservation`, sesyjny tracking osoby i ograniczoną historię ruchu,
- dodano temporalne sit/stand, walking/moving, approach/retreat i sudden movement,
- dodano raised hands, wave oraz proste pointing,
- rozszerzono uwagę o face/torso/body/hand z eyes-first/head-second,
- dodano HumanEvents z deduplikacją, overlay szkieletu i mini-szkielet Digital Twin,
- rozszerzono telemetrię i replay bez zapisywania obrazu,
- zachowano niezmieniony `MotionCommand`, Privacy, Emergency Stop i fallback V0,
- rozszerzono automatyczną weryfikację do 56 testów.

## 0.2.0 — 2026-08-07

- Jedno okno Motion Lab, mechaniczny digital twin i live tuning.
- RAW/VALE, attention, histereza, stability delay i lost-target hold.
- Desired/actual pose, velocity/acceleration limits i emergency stop.
- Eyes-first/head-second, camera probe, profile, CSV, replay i metryki.

## 0.1.2 — 2026-08-04

- zastąpiono pojedynczy frontalny detektor lekkim detektorem wielokierunkowym,
- dodano alternatywną kaskadę frontalną,
- dodano wykrywanie profilu prawego i lewego,
- dodano wykrywanie twarzy lekko pochylonej w obu kierunkach,
- dodano wyrównanie histogramu dla trudniejszego oświetlenia,
- dodano etykietę źródła detekcji na podglądzie kamery,
- dodano interaktywny wybór kamery przez `SELECT_VALE_CAMERA.bat`,
- dodano lokalny, ignorowany przez Git zapis wybranego indeksu kamery,
- dodano próbę kilku backendów kamery na Windows i krótki czas rozgrzewania urządzenia,
- rozszerzono testy do 20 przypadków.

## 0.1.1 — 2026-08-04

- uporządkowano repozytorium po publikacji,
- usunięto pomocniczą instrukcję wgrywania projektu,
- dodano uruchamianie instalacji, symulacji i testów przez pliki `.bat`,
- dodano `vale-self-test` działający bez kamery, okien GUI i ESP32,
- rozdzielono generowanie obrazu twarzy od wyświetlania okna,
- dodano test renderera twarzy i pełnego self-testu,
- zaktualizowano README, roadmapę i status zadań.

## 0.1.0 — 2026-08-03

- utworzono fundament repozytorium VALE,
- dodano kamerę USB i wykrywanie największej twarzy,
- dodano bezpieczny tracker pan/tilt,
- dodano symulator ruchu głowy i kontroler ESP32 przez USB,
- dodano prostą animowaną twarz z mruganiem,
- dodano firmware z watchdogiem,
- dodano ręczne narzędzie kalibracji pan/tilt,
- dodano testy, linting i CI,
- dodano dokumentację pierwszego MVP,
- potwierdzono 11 testów jednostkowych i integracyjnych; logika trackera ma 100% pokrycia.
