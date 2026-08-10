# Object detection i stabilne tracki

Domyślny provider V3 używa MediaPipe Tasks Object Detector z EfficientDet-Lite0.
Lista klas nie jest zaszyta w trackerze; provider może zwrócić dowolną etykietę.
Docelowa lista obejmuje osobę, krzesło, sofę, stół/biurko, monitor, laptop, klawiaturę,
mysz, telefon, kubek, butelkę, książkę, drzwi, lampę, pilot, plecak/torbę i roślinę.

`ObjectTracker` kojarzy detekcje przez klasę i IoU. Identyfikatory mają postać
`cup-001`. Track jest najpierw `TENTATIVE`, następnie `CONFIRMED`, a po zaniku `LOST`.
Krótki brak detekcji nie tworzy od razu nowego obiektu. Ruch środka ramki aktualizuje
prędkość obrazu i ostrożną kategorię `MOVABLE`; brak ruchu nie wystarcza sam w sobie,
aby dowieść, że obiekt jest statyczny.

Każda obserwacja zawiera czas, confidence, znormalizowaną ramkę, provider, względną
głębokość, kąt kamery obliczony z FOV oraz aktualny pan/tilt. Współrzędne świata są
dozwolone dopiero po kalibracji kamery i mechanizmu.

Grounding DINO pozostaje opcjonalnym providerem open-vocabulary, uruchamianym tylko
na żądanie. Ultralytics YOLO nie jest zależnością projektu.
