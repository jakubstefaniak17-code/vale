# VALE 0.7 — Feature Matrix

| Funkcja | Stan | Uwagi |
|---|---|---|
| Face tracking | ACTIVE | lokalnie |
| Pose / hands / person tracking | ACTIVE | MediaPipe z fallbackiem |
| Temporal actions / gestures | ACTIVE | reguły czasowe |
| Object tracking / Scene Graph | ACTIVE | stabilne ID i metadane |
| Depth Anything V2 | ACTIVE / FALLBACK | względna głębia, nie metry |
| Human-object interaction / pointing | ACTIVE | wejście do Attention |
| Facial cues | ACTIVE | bez zgadywania emocji |
| Grounding DINO | READY / EVENT | lokalny, zdarzeniowy |
| SmolVLM | READY / EVENT | bounded prompt, fail-closed |
| Evidence Fusion / Unified World | ACTIVE | jedno API snapshotu |
| Social Presence / Attention | ACTIVE | jeden właściciel celu |
| Digital Twin | ACTIVE | finalny MotionCommand |
| ESP32 actuator | SOFTWARE READY | fizyczna akceptacja oczekuje |
| E-stop / watchdog / reconnect safety | ACTIVE | reset ≠ enable |
| ConversationContextPacket | ACTIVE | metadane bez obrazu, jedyne wejście sceny do LLM |
| Local conversational LLM | ACTIVE | Qwen3 4B, constrained JSON, CUDA/CPU fallback |
| Polish STT / TTS | ACTIVE / TEXT FALLBACK | faster-whisper + Piper, local half-duplex |
| Grounded dialogue | ACTIVE | World State jako prawda; uncertainty i ID validation |
| Structured memory | ACTIVE | consent commands, no raw media, inference unconfirmed |
| Nonverbal conversation | ACTIVE | brows, squint, gaze, 2DOF gestures, budget/cooldown |
| Conversation privacy | ACTIVE | camera/mic/memory/full controls i buffer clearing |
| Physical conversation gestures | SOFTWARE READY | bench calibration nadal oczekuje |
