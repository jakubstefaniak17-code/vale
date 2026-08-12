# VALE Control Room 0.9

Wersja 0.9 ma trzy poziomy: `LIVE` (Stage + Conversation), `LAB` (Motion Test,
Scenarios, Character i Replay) oraz `SYSTEM` (compute modes, providery i metryki).
Operational typography nie schodzi poniżej 11 px, a czerwony odwrócony trójkąt jest
znakiem produktu. Jeden `RuntimeSnapshot` zasila wszystkie widoki.

Kamera jest odświeżana niezależnymi ulotnymi klatkami JPEG, a stan kognitywny przez
SSE. UI raportuje FPS, wariancję czasu klatki, dropy, błąd pozy i `settled`.

Poniższy opis 0.8 pozostaje jako historia projektu.

Control Room jest główną aplikacją roboczą VALE. Uruchamia się razem z runtime i
otrzymuje aktualizacje przez lokalny event stream bez ręcznego odświeżania.

## LIVE

W trybie SIMPLE widoczne są: rozmowa, kamera, VALE Face, bieżąca intencja, regulatory,
krótki Decision Trace i status providerów. Tryb ADVANCED dodaje opóźnienia etapów.
Kamera zawiera wyłącznie bieżącą klatkę w RAM; aplikacja nie zapisuje strumienia.

Twarz używa czarnego tła, powiek, źrenic, gaze i subtelnych stanów `REST`,
`INTERESTED`, `LISTENING`, `THINKING`, `SPEAKING`, `UNCERTAIN`, `AMUSED` i `ERROR`.
Uproszczone ramię pokazuje semantyczny BodyPose oraz J1–J4 i orientację ekranu.

## Character Lab

Suwaki aktualizują profil następnej interakcji bez restartu. `RESET` przywraca profil
bazowy, `SAVE PROFILE` zapisuje YAML, a `LOAD PROFILE` go wczytuje. Polityki braku
manipulacji, prywatności, uczciwości i prawa do ciszy nie są edytowalne.

## Scenario Lab

Zdarzenia `USER_ENTERS_ROOM`, `USER_LEAVES`, `USER_SPEAKS`,
`USER_LOOKS_AT_VALE`, `USER_LOOKS_AWAY`, `SECOND_PERSON_ENTERS`, `LOUD_SOUND`,
`NO_ACTIVITY`, `USER_INTERRUPTS` i `VALE_ERROR` wytwarzają normalne `Observation`.
Następnie przechodzą przez ten sam `PresenceEngine`, Observer i BehaviorPlan co kamera.

## Diagnostyka

Żółty status `DEGRADED` nie oznacza, że aplikacja nie działa. Panel Providers oraz
`world.self_state.degraded_reasons` pokazują, czego brakuje i jaki fallback pozostaje.
Log `data/sessions/vale-v080-*.jsonl` zawiera tylko tekst, zdarzenia i decyzje.
