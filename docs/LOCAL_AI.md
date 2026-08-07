# Local AI / Semantic Vision Lab

V2 działa w pełni bez VLM. `SemanticVisionProvider` ma backend disabled oraz adapter
do lokalnego callable. Worker ma pojedynczy pending request, cooldown, RAM-only ring
buffer maksymalnie 8 klatek, walidację strukturalnego JSON i fail-safe dla wyjątków.

Triggery obejmują tylko hand-to-mouth, reaching, możliwe użycie obiektu, znaczące
UNKNOWN oraz wysoką novelty. VLM nie ogląda pełnego strumienia i nie blokuje GUI,
action recognition, attention ani MotionPlanner. Privacy zatrzymuje worker i czyści
klatki natychmiast.

## Ocena backendu na 2026-08-07

Sprzęt testowy: Intel i5-13420H, 15,6 GB RAM, RTX 4050 Laptop 4 GB VRAM.
SmolVLM2-500M-Video-Instruct jest kandydatem Apache 2.0; karta modelu deklaruje
około 1,8 GB GPU RAM dla video inference. Transformers wspiera Python 3.12 i ma
Apache 2.0. Mimo zgodności nie dodano PyTorch/Transformers do instalacji domyślnej:
to duży koszt zależności, a model nie jest potrzebny dla stabilnego V2.

Źródła:

- https://huggingface.co/HuggingFaceTB/SmolVLM2-500M-Video-Instruct
- https://huggingface.co/docs/transformers/model_doc/smolvlm
- https://pypi.org/project/transformers/

Uruchomienie konkretnego modelu pozostaje eksperymentem opt-in. Przed aktywacją
należy zapisać wersję, hash wag, licencję, RAM/VRAM, pierwszą i ciepłą latencję oraz
sprawdzić wymuszony schemat JSON. Remote provider nie został dodany.

## Semantic fusion

Zgodne dowody są łączone jawnie ważoną regułą źródeł. Konflikt silnego modelu
temporalnego i VLM daje `UNKNOWN` oraz listę kandydatów, zamiast arbitralnego wyboru.
