# Human–Object Interaction i wskazywanie

Silnik H-OI łączy landmarki nadgarstków z aktywnymi trackami obiektów. Wspiera stany
`REACHING`, `TOUCHING`, `PICKING`, `HOLDING`, `MOVING`, `PUTTING`, `HANDING`,
`OBJECT_TO_FACE`, `OBJECT_TO_MOUTH`. Bazowa implementacja potwierdza zbliżenie przez
co najmniej dwie klatki; nie nazywa pojedynczego kontaktu „podniesieniem”.

`PointingResolver` tworzy promień łokieć/nadgarstek–palec wskazujący. Jeżeli palec nie
jest dostępny, nadgarstek daje wynik o niższym confidence. Przecięcie z ramką obiektu
ustala cel; w przeciwnym razie pozostaje tylko kierunek `left/front/right`.

Potwierdzony cel daje intent `LOOK_AT_POINTED_OBJECT`, który `SceneAttentionAdapter`
zamienia na znormalizowany punkt uwagi. Dopiero istniejący kontroler Attention decyduje
o oczach/głowie; Scene V3 nie wysyła poleceń ruchu.
