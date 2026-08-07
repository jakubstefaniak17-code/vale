# VALE Human Understanding Lab V2

Wersja 0.4.0 dodaje język pośredni pomiędzy lokalną percepcją V1 a przyszłą
rozmową: observations, actions, events, episodes, world state i patterns.

## Pipeline

`HumanObservation → TemporalFeatureExtractor → TemporalActionRecognizer →`
`SemanticEventEngine → EpisodeBuilder → HumanWorldModel → Novelty/SocialSalience →`
`BehaviorEngine → BehaviorAttentionAdapter → istniejący bezpieczny motion pipeline`

Równoległy `SemanticVisionWorker` jest wywoływany tylko przez wybrane zdarzenia.
Domyślny provider to `disabled`. Nigdy nie należy do pętli ruchu.

## Poziomy wiedzy

- `OBSERVATION`: bezpośrednia geometria, widoczność, zmiana centroidu lub skali.
- `ACTION`: wynik analizy temporalnej, np. `STANDING_UP` albo `HAND_TO_MOUTH`.
- `INFERENCE`: ostrożna interpretacja, np. `POSSIBLE_DRINKING_OR_EATING`.
- `LEARNED_PATTERN`: statystycznie powtarzalna sekwencja, np. `pattern-003`.

Każdy dowód ma źródło: geometry, temporal_model, semantic_vision, derived albo
pattern. `UNKNOWN` jest poprawnym wynikiem i ma pierwszeństwo przed pewnym błędem.

## Rozpoznawane działania

Rdzeń obsługuje: idle, standing up, sitting down, walking, reaching, hand to face,
hand to mouth, waving, pointing, both hands raised, stretching oraz ostrożny
`working_at_desk_motion`. Typing, drinking, eating i phone use pozostają kandydatami,
dopóki nie ma dostatecznych dowodów temporalnych lub obiektowych.

Backend `temporal-rules-v1` analizuje sekwencje 1–5 sekund znormalizowanych cech
szkieletu. Nie dodaje PyTorch ani ONNX Runtime. Interfejs `ActionRecognitionProvider`
pozwala później podmienić go na mały TCN/ST-GCN/ONNX bez przebudowy pipeline.

## GUI

Panel HUMAN UNDERSTANDING pokazuje osobno OBSERVED, ACTION i INFERENCE oraz
confidence, novelty, social salience, epizod, routine candidate, BehaviorIntent,
attention i krótki event timeline. Dzięki temu widać, dlaczego VALE zareagował lub
wybrał `IGNORE`.

## Prywatność i bezpieczeństwo

Nie są zapisywane zdjęcia, wideo, audio, embeddingi twarzy ani dane biometryczne.
World Model i kolejki są ograniczone. SQLite przechowuje tylko metadane wzorców.
Krótkie klatki dla VLM istnieją wyłącznie w RAM i są czyszczone przez Privacy.

Understanding zwraca tylko `BehaviorIntent`. Nie importuje aktuatora i nie tworzy
`MotionCommand`. Emergency Stop oraz limity mechaniczne pozostają niżej w istniejącym
pipeline i mają bezwzględny priorytet.

## Telemetria i replay

CSV rozszerzono o primary/semantic action, confidence, novelty, social salience,
behavior intent, episode, routine i latency. `replay_understanding()` uruchamia V2
ponownie na zapisanej geometrii i stanach bez obrazu.
