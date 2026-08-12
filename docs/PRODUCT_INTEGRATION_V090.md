# VALE 0.9 — Product Integration

## Źródła i zakres

Implementacja łączy działające elementy 0.7–0.8.1 zamiast tworzyć drugi runtime.
Geometria ramienia pochodzi z oficjalnego `roarm_m2.xacro` Waveshare. Profil ekranu
pochodzi ze specyfikacji DFRobot DFR1262. Wymiary uchwytu i kamery są jawnie opisane
jako założenie VALE.

## Główne kontrakty

- `ArmGeometry` — kinematyczne wymiary i limity;
- `TargetPose` — cztery cele osi;
- `MotionLayer` — ograniczony offset semantyczny/gaze/gesture;
- `MotionTrajectory` — testowalna sekwencja keyframes;
- `MotionState` — cel, pozycja, velocity, acceleration i settled;
- `MotionStyleProfile` — tempo oraz limity;
- `FaceActionUnits` — brwi, powieki, squint, gaze i energia mowy;
- `ExpressionPlan` — wspólny plan twarzy, ciała i tury;
- `InitiativeController` — decyzja value vs interruption cost.

## Usunięta przyczyna drżenia

0.8.1 dodawał niezależne sinusoidy do J1–J4 i liczył stałe wygładzenie na założone
60 FPS. 0.9 ma jeden wektor celu i integrator o stałym kroku 240 Hz. Częstotliwość
ekranu wpływa wyłącznie na liczbę wywołań renderera, nie na trajektorię.

## Product i Lab

LIVE zawiera Stage oraz Conversation. LAB zawiera jawne sekwencje ruchu, pełne
scenariusze, nagrywanie/odtwarzanie ekspresji i regulatory charakteru. SYSTEM zawiera
tryb obliczeń, providery, opóźnienia, pamięć, historię i metryki.

## Granice ukończenia

Gotowe programowo: runtime, Digital Twin, geometria, planowanie ekspresji, turn-taking,
inicjatywa, interfejs i testy. Oczekuje na hardware: finalny ekranowy CAD, prawdziwy
actuator RoArm-M2-S, kolizje, momenty, zasilanie i fizyczna kalibracja czterech osi.
