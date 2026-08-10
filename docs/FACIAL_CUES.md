# Obserwowalne sygnały mimiczne

V3 nie rozpoznaje emocji ani stanu psychicznego. Dozwolone etykiety opisują wyłącznie
widoczne cechy: `NEUTRAL`, `SMILE`, `FROWN`, `SURPRISE_LIKE`, `TENSION_LIKE`,
`EYES_WIDE`, `EYES_NARROWED`, `MOUTH_OPEN`, `BROW_RAISED`. Sufiks `_LIKE` podkreśla,
że jest to podobieństwo geometrii, nie diagnoza emocji.

Opcjonalny MediaPipe Face Landmarker zwraca blendshapes. V3 mapuje je na sygnały oraz
przybliżenia AU01, AU02, AU12 i AU26, oznaczone `_approx`. Nie są to certyfikowane
pomiary FACS. Obserwacja zawiera timestamp, face track, kandydatów, AU, confidence,
quality, occlusion, head pose i źródło.

`ExpressionSmoother` używa okna 300–500 ms i odrzuca niską jakość lub duże zasłonięcie.
Reakcja `SOCIAL_SMILE_ACK` jest subtelna, krótka, objęta cooldownem i zawsze może być
zablokowana przez prywatność/awaryjne zatrzymanie. VALE nie kopiuje mimiki użytkownika.

Model blendshapes był projektowany do sterowania awatarem/AR; jego ograniczenia obejmują
słabe światło, daleką/zasłoniętą twarz i duży obrót głowy. Nie używać do decyzji
życiowych, medycznych, zatrudnienia ani profilowania.
