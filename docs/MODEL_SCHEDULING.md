# Model scheduler i budżet sprzętowy

Profil docelowy: Intel i5-13420H, 16 GB RAM, RTX 4050 Laptop z 4 GB VRAM, Windows,
Python 3.12. `InferenceScheduler` ogranicza częstotliwości niezależnie dla providerów.
`LocalModelManager` przed załadowaniem sprawdza szacowany RAM/VRAM, posiada callback
load/unload i potrafi zwolnić wszystkie modele zdarzeniowe.

Budżet domyślny to 3200 MB VRAM i 6000 MB RAM. Rezerwa VRAM pozostaje dla sterownika,
renderingu GUI i niepewności pomiaru. Modele ciężkie nie są ładowane równocześnie.

| Warstwa | Tryb | Domyślnie | Szac. VRAM |
|---|---|---:|---:|
| EfficientDet-Lite0 MediaPipe | 5 Hz CPU | włączona po instalacji | 0 MB GPU |
| Face blendshapes | 8 Hz CPU | wyłączona | 0 MB GPU |
| Grounding DINO Tiny | event | wyłączona | 1400 MB |
| SAM 2.1 Hiera Tiny | event | wyłączona | 1800 MB |
| Depth Anything V2 Small | event | wyłączona | 1200 MB |
| Florence-2-base-ft | event | wyłączona | 1800 MB |
| SmolVLM2-500M | event | wyłączona | 1800 MB |

Wartości są ostrożnymi budżetami konfiguracyjnymi, nie gwarantowanym pomiarem. Realny
benchmark na docelowym komputerze jest wymagany przed zmianą `enabled: true`.
