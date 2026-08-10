# Conversation Architecture 0.7

`ConversationOrchestrator` jest jedynym koordynatorem tury. Pobiera metadata-only
`ConversationContextPacket`, właściwe rekordy pamięci, ograniczony dialog RAM i wywołuje
wymienny `LanguageModelProvider`. Wynik przechodzi przez `CognitiveResponsePolicy`.

LLM → `CognitiveResponse` → `NonverbalBehaviorPlanner` → `FaceIntent` / `HeadGestureIntent`.
Model nie importuje ani nie tworzy `MotionCommand`. Ruch głowy trafia do istniejących
Attention, HeadTrackingController i MotionPlanner. Worker rozmowy jest niezależny od
pętli kamery, więc percepcja i tracking działają podczas inferencji.

Szczegółowy przepływ, fallbacki i automat stanów: [CONVERSATION.md](CONVERSATION.md).
