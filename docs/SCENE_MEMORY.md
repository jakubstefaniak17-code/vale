# Pamięć sceny i prywatność

SQLite zapisuje tylko metadane. Tabele: `scene_objects`, `scene_observations`,
`scene_tracks`, `scene_zones`, `scene_relations`, `scene_interactions`, `scene_changes`,
`scene_episodes`, `scene_routines`, `expression_events`. Schemat celowo nie ma kolumn
`image`, `frame`, `pixels` ani `blob`.

Plik domyślny to `data/scene/world.sqlite` i jest ignorowany przez Git. Pamięć zawiera
identyfikatory lokalne, etykiety obiektów, ramki znormalizowane, głębokość względną,
confidence, relacje i czasy. Nie zapisuje tożsamości twarzy ani szablonu biometrycznego.

`LocalSemanticMemory` daje prosty, bez-zależnościowy fallback podobieństwa tekstowego.
Opcjonalny `qdrant_local` może zostać dołączony przez provider; jest domyślnie wyłączony
i nie wymaga serwera. Embedding Provider musi pozostać lokalny.

Włączenie prywatności zatrzymuje wnioskowanie wizualne, czyści bufory i tracki, i nie
wykonuje zapisu aktualnej klatki. Użytkownik może usunąć pamięć, kasując lokalny plik
SQLite przy zamkniętej aplikacji.
