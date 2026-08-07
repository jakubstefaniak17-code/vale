# Roadmap VALE

## Human Perception Lab V1 — DONE programowo

Wersja 0.3.0 dodaje lokalne pose/hands, stabilny track sesyjny, historię czasową,
aktywności, gesty, HumanEvents, attention oparty na całym człowieku, mini-szkielet,
telemetrię i replay geometrii. Pozostaje wykonanie scenariuszy na żywo oraz strojenie
progów na Creative Live!Cam przed zamrożeniem parametrów.

Następny rekomendowany krok: testy eksperymentalne V1, kalibracja progów dla pokoju
użytkownika, a następnie bezpieczne podłączenie ESP32 i nieobciążonych serw. Mowa,
LLM, pamięć i osobowość pozostają poza tym etapem.

## Najbliższy krok po Motion Lab V0

Stanowiskowy prototyp: ESP32, dwa nieobciążone serwa, zewnętrzne 5 V, wspólna masa
i wąskie zakresy. Wysłać te same MotionCommand, sprawdzić neutral, znaki osi,
opóźnienie serial i fizyczny wyłącznik zasilania, dopiero potem dołączyć głowę.

## M0 — fundament repozytorium — DONE

Struktura pakietu, konfiguracja, logowanie, testy, CI, dokumentacja i uruchamianie na Windows bez terminala.

## M1 — wizja, śledzenie i ruch — IN PROGRESS

MVP działa na komputerze właściciela, ma wielokierunkowe wykrywanie twarzy, wybór kamery USB i adapter ESP32. Pozostaje walidacja nowego detektora na Creative Live!Cam, kalibracja na rzeczywistym mechanizmie, test utraty USB i strojenie regulatora.

## M2 — twarz i jawny automat zachowania

Więcej stanów twarzy, płynniejsze powieki, ruch bezczynności, priorytety zdarzeń i tryb prywatności.

## M3 — słuchanie i odpowiedź głosowa

Wymienne STT, LLM i TTS, język polski, krótkie odpowiedzi oraz jawna sygnalizacja wysyłania danych do chmury.

## M4 — pamięć lokalna

SQLite, fakty i preferencje, poziom pewności oraz polecenia zapisu, usuwania i eksportu.

## M5 — osobowość i relacja

Stałe cechy, nastrój liczbowy, relacja z osobą oraz wpływ na mimikę, ruch i długość wypowiedzi.

## M6 — proaktywność i integracje

Tryby rozmowny, cichy, DND i nocny, zdarzenia oraz narzędzia domowego asystenta.
