# VALE 0.8 — raport akceptacyjny

Data weryfikacji: 2026-08-12, Windows 11, RTX 4050, Creative Live!Cam.

## Wykonane rzeczywiście

- lokalny serwer i Control Room otwarte w przeglądarce;
- kamera aktywna, obraz realtime, twarz wykryta jako `person-1`, confidence 0.82;
- uwaga przeszła `OBSERVE → ATTEND_USER`;
- lokalny Qwen3-4B odpowiedział: „Cześć. Co masz na myśli?”;
- pierwszy token: 1599,8 ms; pełna odpowiedź: 1957,7 ms;
- mikrofon SoundDevice uruchomił i zatrzymał realne wejście audio;
- LLM, Vision, STT, TTS i Memory osiągnęły status `LOCAL`;
- Character Lab zmienił humor i initiative bez restartu, następnie profil zresetowano;
- Scenario `NO_ACTIVITY` wybrał `NO_RESPONSE` i Observer zapisał
  `response_candidate_rejected`;
- GUI sprawdzono wizualnie przy rozmiarze zbliżonym do laptopa 1366×768;
- brak kamery, LLM, STT i TTS ma jawne fallbacki.

## Nieudawane ograniczenia

- pełna kinematyka odwrotna RoArm-M2-S i sterownik fizycznego ramienia nie są jeszcze
  wykonane; Digital Twin 0.8 reprezentuje semantyczne pozy J1–J4;
- Control Room pokazuje obecnie stabilny track jednej głównej twarzy, bez biometrii;
- opcjonalny cloud LLM jest zaimplementowany, ale nie testowano go bez klucza API;
- audio zostało uruchomione, lecz w tym przebiegu nie wykonywano pełnej dziesięcioturowej
  rozmowy głosowej ani oceny jakości transkrypcji w hałasie;
- fizyczne ESP32/serwa/RoArm nadal wymagają osobnej kalibracji i acceptance sprzętowego.

## Automatyczna walidacja

Nowe testy obejmują serializację stanu, przejścia intencji, `NO_RESPONSE`, pamięć,
profil osobowości, provider fallback, event bus, Scenario replay oraz HTTP/SSE API.
Pełny wynik testów i CI jest zapisywany w raporcie wydania/PR.
