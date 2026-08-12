# VALE 0.7 — lokalna rozmowa i reakcje ucieleśnione

## Integracja 0.9

Rozmowa jest częścią tego samego `ExpressionPlan` co ciało i twarz. Hierarchia promptu
oddziela tożsamość/wartości, regulatory, relację/pamięć, politykę tury, świat i wejście
użytkownika. Nowy tekst lub mikrofon podczas generowania ma osobny numer tury i działa
jako barge-in; wynik anulowanej generacji nie może zostać opublikowany w nowej turze.
Odpowiedzi pozostają krótkie, naturalne i pełne, bez asystenckich formułek.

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
3. Wpisz wiadomość w dużym polu rozmowy i zatwierdź Enterem lub przyciskiem `Wyślij`.

Sterowanie rozmową:

- Enter — wyślij; Shift+Enter — nowa linia;
- `Włącz mikrofon` — lokalny STT on/off;
- `Przerwij odpowiedź` lub Esc — natychmiast zatrzymaj STT/LLM/głos.

Zwykły interfejs nie pokazuje kontrolek ruchu, obrazu kamery ani telemetrii. Te dane nadal
pracują w tle jako kontekst, a narzędzia techniczne pozostają poza głównym ekranem.

## Szybki tryb rozmowy

Domyślny conversation-first mode generuje zwykły tekst i strumieniuje go do GUI. Nie
każe modelowi tworzyć pełnego JSON-u reakcji przy każdej wiadomości. ResponsePolicy nadal
uziemia pytania o widzianą scenę, ale niepewność kamery nie wpływa na zwykłą rozmowę.
Ustrukturyzowany `CognitiveResponse` pozostaje dostępny dla trybu ucieleśnionego.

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

Audio jest half-duplex. Adaptacyjny Energy VAD toleruje 0,9 s naturalnej pauzy. Mikrofon
jest wyciszany podczas STT/LLM/TTS, więc robot nie rozpoznaje własnego głosu. STT i TTS
są rozgrzewane w tle, a Piper wysyła gotowe fragmenty bezpośrednio do strumienia audio.
Podczas generowania arbiter rezerwuje VRAM dla LLM.

## Ograniczenia

- Pomiar conversation-first na RTX 4050: 0,42 s do pierwszej treści i 1,10 s do pełnej
  krótkiej odpowiedzi. Złożone pytania mogą trwać dłużej.
- Piper zaczynał testowe audio po około 2,68 s. Jakość głosu pozostaje ograniczeniem
  wybranego lekkiego, lokalnego modelu.
- Jakość mikrofonu i głośników wymaga testu w docelowym pokoju.
- Fizyczny ruch nadal wymaga kalibracji dwóch nieobciążonych serw i testu z `HARDWARE.md`.
