# Scene Graph V3

Węzły grafu mają typ `PERSON`, `OBJECT` albo `ZONE`. Krawędzie opisują:

- położenie: `LEFT_OF`, `RIGHT_OF`, `ABOVE`, `BELOW`, `OVERLAPPING`;
- względną głębokość i dystans obrazu: `NEAR`, `FAR`, `IN_FRONT_OF`, `BEHIND`;
- zawieranie/podparcie: `INSIDE`, `ON`;
- kontekst człowieka: `NEAR_HAND`, `HELD_BY`, `TOUCHED_BY`, `POINTED_AT_BY`,
  `LOOKED_AT_BY`.

Każda krawędź ma timestamp, confidence i opcjonalne dowody. Relacje wynikające tylko
z geometrii obrazu mają niższy confidence niż bezpośrednia, czasowo potwierdzona
obserwacja. Graf jest przebudowywany z aktywnych tracków, dlatego nie przechowuje
ukrytych klatek ani masek.

`SceneGraphBuilder` jest deterministyczny i działa bez modelu ML, więc ten sam moduł
obsługuje obraz na żywo, replay metadanych i testy syntetyczne.
