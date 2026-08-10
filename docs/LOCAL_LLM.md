# Local LLM 0.7

Produkcja używa oficjalnego `Qwen/Qwen3-4B-GGUF`, plik Q4_K_M, Apache-2.0, przez
`llama-cpp-python 0.3.23`. Runtime obsługuje CUDA, unload, streaming i ograniczony JSON.
Na RTX 4050 model ładuje się w około 3,2 s; finalny benchmark: 8/8 poprawnych schematów,
7/8 kryteriów jakościowych, mediana 6,96 s i około 4,37 GB VRAM w turze.

Qwen3 1.7B Q8_0 odrzucono: 7/8 schematów, 5/8 jakości, echo pytań i sprzeczna odpowiedź.
Brak modelu daje status `MODEL MISSING` i bezpieczny fallback bez zatrzymania percepcji.
Źródła i surowe wyniki: [CONVERSATION_BENCHMARK.md](CONVERSATION_BENCHMARK.md).
