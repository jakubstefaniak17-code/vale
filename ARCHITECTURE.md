# Architektura VALE 0.8

## Główny przepływ

```text
Camera / Microphone / Text / Scenario
                ↓
            Observation
                ↓
 WorldState + PersonState + SocialContext
                ↓
 MemoryContext + InternalState + RelationshipState
                ↓
       Presence Engine / Observer
                ↓
            SocialIntent
                ↓
 BehaviorPlan (speech + face + gaze + BodyPose)
                ↓
         EmbodimentState
         ├── Control Room Digital Twin
         └── Motion Planner → Safety Limits → Actuator
```

## Granice modułów

`ControlRoomRuntime` jest właścicielem aktualnego snapshotu. Kamera, rozmowa i GUI
nie współdzielą mutowalnych obiektów: Control Room czyta serializowalny
`RuntimeSnapshot`, a polecenia przekazuje przez jawne endpointy. `EventBus` ma
ograniczone kolejki, więc wolny interfejs nie może zatrzymać percepcji lub rozmowy.

Modele stanu znajdują się w `vale.control_room.models`. Obejmują wymagane struktury:
`Observation`, `WorldState`, `PersonState`, `SocialContext`, `SelfState`,
`RelationshipState`, `InternalState`, `MemoryContext`, `BehaviorPlan`,
`EmbodimentState` i `DecisionTrace`.

## Presence Engine

`PresenceEngine` aktualizuje regulatory płynnie i deterministycznie. Najpierw wybiera
`SocialIntent`, następnie tworzy `BehaviorPlan`. `NO_RESPONSE` jest pełnoprawną
decyzją. Observer zapisuje jawne kody, np. `privacy_gate`,
`response_candidate_rejected`, `attention_selected` i `behavior_plan`. Nie zapisuje
ani nie próbuje ujawniać prywatnego toku rozumowania modelu.

Osobowość składa się z konfigurowalnego `PresenceProfile`, bieżącego stanu, kontekstu
relacji i polityki odpowiedzi. Fundamentalne wartości są stałe i nie są suwakami.

## Providery

Istnieją granice `LLMProvider`, `STTProvider`, `TTSProvider`, `EmbeddingProvider` i
`VisionProvider`. Produkcyjny runtime wybiera lokalny llama.cpp lub opcjonalny
OpenAI-compatible cloud LLM. Audio pozostaje lokalne. Brak providera powoduje jawny
tryb ograniczony, nie awarię całej aplikacji.

## Pamięć

`ConversationMemoryStore` zachowuje zgodny z v0.7 przepływ rozmowy. Dodatkowy
`PresenceMemoryStore` przechowuje sześć kategorii pamięci z importance, confidence,
privacy level, timestamp, last confirmed, decay rate i evidence. `SELF_HISTORY`
wymaga identyfikatora prawdziwego zdarzenia lub logu.

## Embodiment i bezpieczeństwo

`BehaviorPlan` zawiera semantyczne `BodyPose`, `FaceState`, `GazeTarget`, styl ruchu i
akcję mowy. Digital Twin mapuje je na cztery wizualne przeguby RoArm-M2-S. Jest to
symulacja semantyczna, nie pełne IK. Istniejąca ścieżka fizyczna pozostaje:

```text
semantic intent → Motion Planner → limits / E-stop → SimulatorActuator lub ESP32
```

Model językowy nigdy nie steruje przegubami bezpośrednio.

## Realtime API

- `GET /api/state` — pełny snapshot;
- `GET /api/events` — Server-Sent Events;
- `GET /api/camera.jpg` — ulotna klatka z overlay;
- `POST /api/chat`, `/api/microphone`, `/api/stop`, `/api/privacy`;
- `POST /api/scenario` — ta sama polityka zachowania;
- `GET/POST /api/profile` oraz reset/save/load.

Serwer nasłuchuje wyłącznie na `127.0.0.1` domyślnie.
