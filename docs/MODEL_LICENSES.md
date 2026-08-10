# Rejestr modeli i licencji V3

Stan sprawdzono 7 sierpnia 2026 w oficjalnych repozytoriach i kartach modeli. Pliki wag
nie są wersjonowane w repozytorium VALE. Przed dystrybucją produktu należy ponownie
sprawdzić dokładną rewizję wagi, dane treningowe i warunki komercyjne.

| Model/provider | Deklarowana licencja | Decyzja V3 |
|---|---|---|
| MediaPipe Tasks / EfficientDet-Lite0 | kod/przykłady Apache-2.0; model przez oficjalny katalog Google | lekki, pobierany osobnym instalatorem; nie redystrybuowany |
| MediaPipe Face Landmarker/blendshapes | MediaPipe Apache-2.0 + oficjalne model cards | opcjonalny CPU; nie służy do emocji/identyfikacji |
| Grounding DINO | Apache-2.0 | provider event-driven, domyślnie wyłączony |
| SAM 2 / 2.1 | checkpointy i kod Apache-2.0; część narzędzi/datasetu ma dodatkowe licencje | provider event-driven, domyślnie wyłączony |
| Depth Anything V2 Small | Apache-2.0 | jedyny dopuszczony wariant do dalszego benchmarku |
| Depth Anything V2 Base/Large/Giant | CC-BY-NC-4.0 | wykluczone z planowanego użycia komercyjnego |
| Florence-2-base-ft | MIT | provider event-driven, domyślnie wyłączony |
| SmolVLM2-500M-Video-Instruct | Apache-2.0 | provider event-driven, domyślnie wyłączony |
| Qdrant / qdrant-client local mode | Apache-2.0 | opcjonalna pamięć semantyczna, domyślnie wyłączona |
| Ultralytics YOLO | AGPL-3.0 / licencja enterprise zależnie od użycia | brak zależności i integracji |
| OpenFace 3.x | wymaga osobnej weryfikacji kodu, wag i zastosowania | brak integracji |
| Qwen3-4B-GGUF Q4_K_M | Apache-2.0 | wybrany lokalny LLM; wagi nie są redystrybuowane |
| Qwen3-1.7B-GGUF Q8_0 | Apache-2.0 | kandydat benchmarkowy, odrzucony jakościowo |
| llama.cpp / llama-cpp-python | MIT | lokalny runtime; wheel 0.3.23 CUDA/CPU |
| faster-whisper / CTranslate2 | MIT | lokalny STT CPU int8 |
| Systran faster-whisper-small | MIT (karta repo) | lokalne wagi STT |
| Piper runtime | GPL-3.0-or-later | przegląd wymagany przy dystrybucji binarnej |
| Piper pl_PL-gosia-medium | repo MIT; dataset model card CC0 | polski głos pobierany osobno |

Źródła pierwotne:

- https://github.com/IDEA-Research/GroundingDINO
- https://github.com/facebookresearch/sam2
- https://github.com/DepthAnything/Depth-Anything-V2
- https://huggingface.co/microsoft/Florence-2-base-ft
- https://huggingface.co/HuggingFaceTB/SmolVLM2-500M-Video-Instruct
- https://github.com/qdrant/qdrant-client
- https://ai.google.dev/edge/mediapipe/solutions/vision/object_detector/python
- https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python
- https://huggingface.co/Qwen/Qwen3-4B-GGUF
- https://huggingface.co/Qwen/Qwen3-1.7B-GGUF
- https://github.com/abetlen/llama-cpp-python
- https://github.com/SYSTRAN/faster-whisper
- https://github.com/OHF-Voice/piper1-gpl
- https://huggingface.co/rhasspy/piper-voices/tree/main/pl/pl_PL/gosia/medium

SAM 2 na Windows rekomenduje WSL i PyTorch 2.5.1+, dlatego nie należy instalować go
do bazowego środowiska VALE. Florence-2-base-ft ma około 0.23B parametrów; SmolVLM2
podaje około 1.8 GB pamięci GPU dla przykładowej inferencji video. To wartości źródłowe,
nie pomiar VALE.
