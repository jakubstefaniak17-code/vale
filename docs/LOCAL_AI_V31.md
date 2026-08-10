# VALE Local AI & Social Presence Lab V3.1

![Prywatnościowy zrzut GUI V3.1](assets/local_ai_v31_gui.png)

Wersja `0.5.1` aktywuje lokalne modele sceny na GPU, ale zachowuje działający rdzeń V3
bez modelu i bez sieci. Obraz nie opuszcza komputera. Wagi znajdują się wyłącznie w
ignorowanym przez Git katalogu `models/local_ai/`.

## Uruchomienie bez terminala

1. Uruchom `1_INSTALUJ_VALE.bat` i wybierz opcję 1.
2. W tym samym instalatorze wybierz opcję 2, a następnie tylko potrzebny model.
   Instalator nie pobiera automatycznie całego zestawu.
3. Uruchom `3_SPRAWDZ_VALE.bat`. Kontrola pokazuje CUDA, GPU, VRAM i sumy SHA256.
4. Uruchom `2_URUCHOM_VALE.bat`.

Domyślny profil `FULL LOCAL AI` używa Depth Anything do względnej głębi. Grounding
DINO i SmolVLM są uruchamiane tylko przez potwierdzone zdarzenie sceny. Tryby debug:
`CORE ONLY`, `DEPTH AI`, `SEMANTIC OBJECT AI`, `VLM`, `FULL LOCAL AI` oraz
`SOCIAL PRESENCE DEBUG`.

## Granice odpowiedzialności

- Depth Anything zwraca wyłącznie głębię względną, nigdy metry.
- Region obiektu korzysta z mediany wewnętrznego fragmentu ramki, więc krawędzie i tło
  mają mniejszy wpływ na wynik.
- Kontakt dłoni z obiektem wymaga zgodności 2D, czasu i planu głębi. Nakładanie ramek
  przy różnicy co najmniej dwóch klas głębi nie jest uznawane za dotyk.
- Grounding DINO przyjmuje dynamiczny `ObjectQuery` i nie działa w pętli czasu
  rzeczywistego.
- SmolVLM dostaje maksymalnie cztery klatki z bufora RAM 2–4 s i tylko jedno z trzech
  dozwolonych pytań. Nie może pytać o tożsamość, własność, intencję ani emocję.
- Wynik VLM musi mieć dokładny schemat. Błąd, timeout, stary wynik lub zwykłe `yes/no`
  daje `unknown`.
- Evidence Fusion wymaga niezależnego dowodu głębi/trackingu/reguły czasowej dla
  `touching`, `holding` i zbliżenia do twarzy. Sam VLM nie może ogłosić picia.

## GPU i kolejka

`LocalModelManager` przechowuje estymowany i rzeczywisty RAM/VRAM, `last_used`,
priorytet i pin. Modele zdarzeniowe mogą zostać usunięte według LRU/priorytetu, ale
model przypięty nie jest wyrzucany. `GPUResourceArbiter` rozróżnia:

- `VISION_REALTIME`, `VISION_DEPTH`, `VISION_SEMANTIC`, `VISION_VLM`,
- `FUTURE_LANGUAGE_LLM`, `FUTURE_STT`.

Po zgłoszeniu priorytetu przyszłej rozmowy arbitraż blokuje nowe zadania semantic/VLM,
zmniejsza częstotliwość depth do 0.5 Hz i rezerwuje VRAM dla LLM. Kolejka zachowuje
najnowsze istotne zlecenie. Wynik starszy niż 8 s pozostaje historyczny i nie wpływa na
bieżące zachowanie.

## Social presence

Jeden `AttentionManager` jest właścicielem ostatecznego celu. Pozostałe moduły tylko
zgłaszają kandydatów: `USER_FACE`, `USER_BODY`, `USER_HANDS`, `POINTED_OBJECT`,
`HELD_OBJECT`, `NEW_OBJECT`, `SCENE_REGION`, `NEUTRAL`, `LOOK_AWAY`.

`InteractionComfortModel` wygasza długie bezpośrednie patrzenie, wprowadza krótki ruch
w bok, ponowne zaangażowanie po przerwie, budżet reakcji i habituację. Salient event
przerywa look-away. Sekwencje mikro-zachowań są anulowalne. Telemetria naturalności
jest ograniczona do bieżącej sesji; klawisz `N` ustawia kolejną ręczną ocenę 1–5.

## Prywatność i V4

Klawisz `P` zwalnia kamerę, czyści scenę, kolejkę inferencji, bufor klatek RAM, uwagę
i model komfortu. `ConversationContextPacket` zawiera tylko uporządkowane metadane:
obiekty, aliasy nadane jawnie, głębię względną, strefę, interakcje i zmiany. Nie zawiera
obrazu, dialogu, STT, TTS ani LLM. Jest bezpiecznym kontraktem danych dla V4.

Rekomendacja V4: najpierw wykorzystać `ConversationContextPacket` i istniejący
`GPUResourceArbiter`, a dopiero potem dodać osobny lokalny model językowy. Warstwa
rozmowy nie powinna uzyskać dostępu do surowej kamery ani bezpośredniego sterowania
ruchem.
