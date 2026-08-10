# Architektura VALE 0.7

## Jeden kanoniczny przepływ

```text
Camera
  ↓
Face + Pose + Hands + Human Tracking
  ↓
Temporal Action Understanding
  ↓
Objects + Depth + Scene Graph + Interaction + Pointing + Facial Cues
  ↓
Local AI / Evidence Fusion
  ↓
UnifiedWorldState
  ↓
Behavior + Social Presence
  ↓
AttentionManager (jeden właściciel celu)
  ↓
HeadTrackingController (eyes-first / head-second)
  ↓
MotionPlanner (limity, prędkość, przyspieszenie)
  ↓
MotionCommand
├── SimulatorActuator → Digital Twin
└── SerialESP32Actuator → USB → firmware → serwa
```

Równoległa warstwa poznawcza konsumuje snapshot, ale nie omija Attention ani Plannera:

```text
UnifiedWorldState → ConversationContextPacket → Local LLM → CognitiveResponse
  → ResponsePolicy → NonverbalBehaviorPlanner
  ├── FaceIntent → FaceIntentArbiter → RobotFaceDisplay
  └── HeadGestureIntent → HeadPose → Attention/Tracking → MotionPlanner → MotionCommand

Microphone → VAD → faster-whisper → ConversationOrchestrator → Piper → Speakers
                         ↕
               structured SQLite memory
```

Kanoniczny entrypoint to `python -m vale`; oba launchery uruchamiają właśnie ten sam
program. Wybór actuatora następuje dopiero na końcu. Percepcja, AI ani GUI nie wysyłają
komend bezpośrednio do serw.

## Źródło prawdy

`UnifiedWorldState` jest niezmiennym snapshotem konsumowanym przez GUI i przyszłą
warstwę rozmowy. Zawiera stan człowieka, sceny, zachowania, uwagi, prywatności, ruchu,
actuatora i ostatnich zdarzeń. Modele modułowe pozostają wewnętrzne i są scalane do
tego snapshotu.

## Granice bezpieczeństwa

`plan_and_dispatch()` jest wspólną granicą Motion Planner → Actuator. Przy Privacy,
E-stopie, rozłączeniu lub wyłączonym ruchu nie powstaje żaden `MotionCommand` dla
actuatora. E-stop jest zatrzaskowy; reset nie włącza ruchu. Po reconnect ruch zawsze
jest wyłączany.

Hobby serwa nie zapewniają wiarygodnego feedbacku. API rozróżnia `commanded_pose`
i `estimated_pose`; system nie deklaruje sterowania closed-loop.

## Granica V4

`ConversationContextPacket` zawiera tylko metadane: obecność/postawę/akcję osoby,
cel uwagi i powód, ważne obiekty, interakcje, zdarzenia, stan robota, pewność i
niepewność. Nie zawiera obrazu, tensorów landmarków, map segmentacji ani ukrytego
rozumowania.
