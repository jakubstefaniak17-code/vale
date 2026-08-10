# Benchmark lokalnych modeli V3.1

Pomiar wykonano 10 sierpnia 2026 na rzeczywistej klatce `640x480` z Creative
Live!Cam. Klatki były przechowywane wyłącznie w RAM. Środowisko:

- Intel Core i5-13420H, 16 GB RAM,
- NVIDIA GeForce RTX 4050 Laptop GPU, 6140 MB VRAM,
- sterownik NVIDIA 592.82, driver API CUDA 13.1,
- Python 3.12.13, PyTorch 2.11.0+cu128, runtime CUDA 12.8,
- Transformers 5.14.1.

| Model | Rewizja | Cold load | Warm latency | Szczyt VRAM | Wynik |
|---|---:|---:|---:|---:|---|
| Depth Anything V2 Small | `5426e4f` | 14.54 s | mean 66.0 ms, P95 111.0 ms | 269 MB | pełna względna mapa 0–1 |
| Grounding DINO Tiny | `a2bb814` | 9.42 s | mean 423.2 ms, P95 450.8 ms | 1762 MB | person 0.88, chair 0.46, cup 0.44, laptop 0.31 |
| SmolVLM2-500M | `7b375e1` | 10.27 s | 4.97 s pierwszy test; 2.07 s drugi | 1346 MB | inferencja działa, odpowiedź nie spełniała JSON; bezpieczny `unknown` |

Po każdym `close()` pomiar `torch.cuda.memory_allocated()` wracał do 9 MB. Modele nie
były ładowane jednocześnie.

Końcowy zintegrowany test Creative Live!Cam wykonał cztery klatki przez
EfficientDet → Depth Anything → tracker → Scene Graph. Wynik: `INTEGRATED_ACCEPTANCE
True`, 8 śledzonych obiektów, 11 węzłów, 109 relacji, warm depth 33.1 ms, brak błędu i
9 MB VRAM po zamknięciu pipeline.

## Wnioski

- Depth jest wystarczająco szybki do 1–2 Hz i ma duży zapas VRAM.
- Grounding DINO nadaje się do zdarzeń, nie do każdej klatki.
- SmolVLM mieści się w pamięci, lecz karta modelu nie gwarantuje wymuszonego JSON.
  Odpowiedź `no` została prawidłowo odrzucona. V3.1 pozostawia provider jako
  eksperymentalny i fail-closed; nie osłabia walidacji do heurystycznego parsowania.
- Arbitraż powinien utrzymywać budżet aktywnych modeli do 3200 MB mimo 6140 MB
  fizycznego VRAM, aby zachować miejsce dla przyszłego LLM/STT i pulpitu Windows.

## Licencje i pochodzenie

Dokładne źródła, rewizje i sumy wag znajdują się w `config/local_ai_models.yaml`.
Grounding DINO Tiny oraz SmolVLM2 deklarują Apache-2.0. Depth Anything V2 Small
deklaruje Apache-2.0, jednak otwarte zgłoszenie upstream kwestionuje pełną przejrzystość
pochodzenia danych treningowych. Przed produktem komercyjnym potrzebny jest osobny
przegląd prawny; warianty Base/Large/Giant pozostają wykluczone jako CC-BY-NC-4.0.

## Odtworzenie

- `LOCAL_AI_VERIFY.bat` — CUDA, GPU, wersje i SHA256.
- `vale-model-benchmark --runs 4` — sekwencyjny test Depth i Grounding na kamerze.
- `pytest` — testy używają atrap providerów i nie wymagają GPU ani pobranych wag.
