# Benchmark lokalnej rozmowy VALE 0.7

Data: 2026-08-10. Sprzęt: Windows 11, Intel i5-13420H, 15,6 GB RAM, NVIDIA RTX 4050
Laptop 6140 MB, sterownik 592.82. Runtime: `llama-cpp-python 0.3.23`, CUDA wheel,
context 4096, odpowiedź maks. 160 tokenów. Surowy raport:
`docs/benchmarks/conversation_models_2026-08-10.json`.

| Model | Kwantyzacja | Rozmiar | Licencja | Rola |
|---|---:|---:|---|---|
| Qwen3 1.7B | Q8_0 | 1,75 GB | Apache-2.0 | kandydat szybkościowy |
| Qwen3 4B | Q4_K_M | 2,38 GB | Apache-2.0 | kandydat jakościowy |

Po zaostrzeniu promptu i skróceniu limitu odpowiedzi wynik finalny wyniósł:

| Model | Schemat | Jakość | Mediana | Szybkość | VRAM w turze |
|---|---:|---:|---:|---:|---:|
| Qwen3 1.7B Q8_0 | 7/8 (87,5%) | 5/8 (62,5%) | 6,49 s | 11,17 tok/s | ok. 3,60 GB |
| Qwen3 4B Q4_K_M | 8/8 (100%) | 7/8 (87,5%) | 6,96 s | 11,52 tok/s | ok. 4,37 GB |

1.7B nadal powtórzył pytanie, wygenerował sprzeczną odpowiedź i raz uciął JSON po
osiągnięciu limitu. 4B poprawnie odmówił zgadywania cechy poza kamerą, rozpoznał obiekty,
sprzeciw i niepewność; słabszy był jeden dobór reakcji społecznej (`CURIOUS` zamiast
potwierdzenia osiągnięcia). Pełny tekst każdej odpowiedzi jest w surowym JSON.

Decyzja: **Qwen3-4B-Q4_K_M**. Ma wyższą jakość i kompletność przy podobnej medianie.
Model 1.7B pozostaje diagnostyczny i nie jest wybierany przez konfigurację produkcyjną.

STT `faster-whisper-small` załadowano na CPU/int8. Piper `pl_PL-gosia-medium` wygenerował
dwa fragmenty audio 22050 Hz w RAM. WER i odsłuchowy MOS wymagają nagrań/oceny człowieka
i są jawnie wpisane do acceptance checklist.

Źródła:

- https://huggingface.co/Qwen/Qwen3-4B-GGUF
- https://huggingface.co/Qwen/Qwen3-1.7B-GGUF
- https://huggingface.co/Systran/faster-whisper-small
- https://huggingface.co/rhasspy/piper-voices/tree/main/pl/pl_PL/gosia/medium
- https://github.com/abetlen/llama-cpp-python
