# VALE 0.7 — lokalna rozmowa i reakcje ucieleśnione

## Co działa

VALE 0.7 prowadzi krótką rozmowę po polsku, korzystając wyłącznie z modeli uruchamianych
na komputerze użytkownika. Tekst można wpisać w GUI, a opcjonalnie użyć mikrofonu i
lokalnego głosu. Model językowy otrzymuje wyłącznie strukturalny
`ConversationContextPacket`: widoczne obiekty, interakcje, stan człowieka, zdarzenia,
uwagę, stan robota oraz jawny poziom pewności. Nie otrzymuje klatek kamery.

Domyślny pakiet:

- LLM: Qwen3-4B-GGUF Q4_K_M, llama.cpp/CUDA;
- STT: faster-whisper small, CPU int8, język polski;
- TTS: Piper `pl_PL-gosia-medium`, 22,05 kHz;
- pamięć: strukturalne rekordy w istniejącym SQLite sceny.

Modele i biblioteki CUDA zajmują łącznie około 8 GB. Są pobierane podczas instalacji i
po niej nie wymagają internetu. Brak LLM nie
zatrzymuje kamery, percepcji, Digital Twin ani bezpiecznego sterowania — panel wyświetla
`MODEL MISSING`, a rozmowa przechodzi w jawny fallback. Brak STT/TTS oznacza tryb tekstowy.

## Uruchomienie bez terminala

1. Dwuklik `1_SETUP_VALE.bat` → opcja 1.
2. Dwuklik `2_START_VALE.bat`.
3. W oknie naciśnij `C`, wpisz wiadomość i zatwierdź Enterem.

Sterowanie rozmową:

- `C` — pole tekstowe;
- Enter — wyślij;
- `L` lub przycisk `MIC` — mikrofon on/off;
- `Esc` lub przycisk `STOP` — natychmiast zatrzymaj STT/LLM/głos;
- `P` — pełna prywatność;
- `O` — prywatność kamery;
- `K` — pamięć trwała on/off.

## Kontrakt odpowiedzi i bezpieczeństwo ruchu

LLM nie zwraca ruchu ani kątów serw. Zwraca wyłącznie walidowany `CognitiveResponse`:

```text
speech_text, response_type, semantic_reaction, reaction_strength,
gaze_intent, gaze_target_id, memory_proposals, confidence
```

Nieznane pola, błędne enumy, nieistniejące ID obiektu, wartości poza zakresem lub pusty
tekst powodują odrzucenie albo bezpieczną korektę. `UnifiedWorldState` pozostaje źródłem
prawdy. Dla pytań o trzymany przedmiot lub ostatnie miejsce obiektu wynik sceny/pamięci
ma pierwszeństwo przed tekstem modelu.

```text
LLM → CognitiveResponse → ResponsePolicy
    → NonverbalBehaviorPlanner → FaceIntent / HeadGestureIntent
    → Attention + HeadTrackingController → MotionPlanner → MotionCommand
```

Tylko `MotionPlanner` może utworzyć `MotionCommand`. Gest głowy jest małym offsetem
`HeadPose`, który nadal przechodzi przez E-stop, limity mechaniczne, prędkości i
przyspieszenia. Utrata celu lub E-stop natychmiast przerywa gest.

## Zachowanie niewerbalne

Reakcje obejmują potwierdzenie, zgodę, sprzeciw, namysł, sceptycyzm, ciekawość,
rozbawienie, zaskoczenie, niepewność i świadomy brak reakcji. Planner stosuje budżet,
cooldown, habituację oraz wymuszony brak reakcji co piąty wybór. Priorytet twarzy to:
Privacy/Error > Listening > Thinking > Speaking > Reaction > Idle. Brwi lewe/prawe,
squint i mruganie są osobnymi kanałami. Głowa ma wyłącznie małe gesty 2DOF.

## Pamięć i prywatność

Rozmowa bieżąca pozostaje w ograniczonym buforze RAM i nie jest zapisywana do tabeli
dialogów. Trwałe rekordy są strukturalne: typ, treść, źródło, confidence, potwierdzenie,
czas, retencja i powiązane ID. Nie zapisujemy obrazu, dźwięku ani embeddingów twarzy.

Polecenia: „Zapamiętaj, że …”, „Co o mnie pamiętasz?”, „Zapomnij …”, „Zapomnij wszystko
z dzisiaj”, „Nie zapisuj tej rozmowy”, „Włącz/Wyłącz pamięć”. Wniosek LLM nigdy nie
staje się automatycznie faktem — ma typ `UNCONFIRMED`, źródło `LLM_INFERENCE` i retencję
sesyjną. Pełna Privacy zatrzymuje kamerę, mikrofon, mowę i ruch, czyści bufory RAM oraz
blokuje odczyt/zapis pamięci. Kamerę, mikrofon i pamięć można wyłączać niezależnie.

## Automat tury i zasoby

```text
IDLE → LISTENING → TRANSCRIBING → THINKING → SPEAKING → IDLE/LISTENING
  └────────────────────→ PRIVACY
THINKING/SPEAKING → INTERRUPTED
każdy etap modelu → ERROR (percepcja i motion nadal działają)
```

Audio jest half-duplex. Energy VAD ma histerezę, a STT, LLM i TTS działają poza wątkiem
GUI. Podczas generowania arbiter rezerwuje VRAM dla LLM, wstrzymuje ciężki VLM/Grounding
i ogranicza częstotliwość depth.

## Ograniczenia

- Mediana pełnej odpowiedzi Qwen3 4B na testowanym RTX 4050 wynosi około 10 s; GUI i
  śledzenie działają, ale rozmowa nie jest jeszcze natychmiastowa.
- Jakość mikrofonu i głośników wymaga testu w docelowym pokoju.
- Fizyczny ruch nadal wymaga kalibracji dwóch nieobciążonych serw i testu z `HARDWARE.md`.
