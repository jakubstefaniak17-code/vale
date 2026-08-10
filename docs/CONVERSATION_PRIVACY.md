# Conversation Privacy 0.7

Kontrole są rozdzielone: Camera (`O`), Microphone (`L`), Memory (`K`) i Full Privacy
(`P`). Full Privacy wyłącza kamerę i visual AI, zatrzymuje mikrofon i ruch, anuluje STT,
LLM i TTS, czyści bufory audio, pending input, working dialogue, Local AI oraz reakcje.
Nie wykonuje retrieval ani memory write.

Kamera i audio nie są zapisywane. Pamięć zawiera wyłącznie metadane. Spóźniona odpowiedź
anulowanego modelu nie może nadpisać `PRIVACY` ani `INTERRUPTED`; chroni to osobny event
tury i test współbieżny.
