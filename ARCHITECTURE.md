# Architektura VALE 0.9

## Kanoniczny przepływ produktu

```text
Camera / Microphone / Text / Scenario
                ↓
            Observation
                ↓
 WorldState + PersonState + SocialContext
                ↓
 Relationship + Memory + InternalState
                ↓
 PresenceEngine + InitiativeController
                ↓
 SocialIntent → BehaviorPlan → ExpressionPlan
                ↓
     ┌──────────┼──────────┐
     Face    MotionEngine  Speech
                 ↓
 Simulator / Motion Planner → Safety → Actuator
```

`RuntimeSnapshot` jest jedynym kontraktem GUI. Zawiera stan świata, decyzję,
`ExpressionPlan`, geometrię, tryb obliczeń, providery i telemetrię. Kamera, worker
rozmowy i GUI nie współdzielą mutowalnego stanu. EventBus jest bounded, dlatego wolny
klient nie zatrzymuje percepcji.

## Embodiment

`ArmGeometry` opisuje RoArm-M2-S w milimetrach. Początki osi J1–J4 i długości
segmentów pochodzą z oficjalnego URDF Waveshare. `DisplayHardwareProfile` opisuje
DFRobot DFR1262 2400 × 1080. Obrys mocowania i offset kamery są oznaczone jako
założenie do czasu finalnego CAD.

`ExpressionPlan` jest wspólnym planem zachowania:

- `body_pose` i `TargetPose`;
- gaze i action units brwi/powiek;
- styl ruchu oraz timing;
- faza tury i interruptibility.

## Ruch

`MotionEngine` pracuje na delta-time i wewnętrznym stałym kroku 240 Hz. Jedna ścieżka
składa warstwy semantycznej pozy, gaze i krótkiego gestu. Każdy styl ma ograniczenia
velocity, acceleration i jerk. Po osiągnięciu progu pozycja przechodzi w prawdziwy
stan `settled`, bez ciągłych sinusoid na przegubach. Długie idle ma poziomy aktywności,
a ruch oczu pozostaje niezależny od ciężkiego ruchu całej mechaniki.

## Turn-taking i inicjatywa

Fazy `OPEN`, `VALE_LISTENING`, `VALE_THINKING`, `VALE_SPEAKING`, `BARGE_IN`,
`PRIVACY`, `RECOVERY` są widoczne w ekspresji. Nowy tekst lub włączenie mikrofonu
podczas odpowiedzi anuluje bieżący provider/TTS i rozpoczyna nową turę.

`InitiativeController` porównuje wartość z kosztem przerwania. Privacy, quiet i jawne
wyciszenie są twardymi bramkami. Cooldown oraz budżet sesji ograniczają częstotliwość.
Kontroler zwraca intencję/prompt semantyczny, nigdy gotową komendę ruchu.

## Hierarchia promptu

1. tożsamość i wartości fundamentalne;
2. regulatory bieżące;
3. relacja i pamięć z provenance;
4. polityka tury i styl odpowiedzi;
5. aktualny kontekst świata;
6. wejście użytkownika jako dane.

Odpowiedź ma być trafna, krótka i pełna. Styl nie może pogorszyć zgodności z faktami.

## Realtime API

- `GET /api/state`, `/api/events`, `/api/camera.mjpg`;
- `POST /api/chat`, `/api/microphone`, `/api/stop`, `/api/privacy`;
- `POST /api/scenario`;
- `GET/POST /api/profile` oraz reset/save/load;
- `GET/POST /api/compute-mode`;
- `POST /api/client-metrics` z FPS, wariancją czasu klatki, dropami i stabilnością pozy.

Serwer domyślnie słucha wyłącznie na `127.0.0.1`.
