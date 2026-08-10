# Audio Pipeline 0.7

`SoundDeviceAudioInputProvider` dostarcza mono 16 kHz do `EnergyVoiceActivityDetector`.
Histereza start/end wycina wypowiedź, `faster-whisper-small` rozpoznaje polski lokalnie
na CPU/int8, a tekst trafia do tej samej ścieżki co pole GUI. Piper
`pl_PL-gosia-medium` generuje 22050 Hz w RAM i odtwarza przez sounddevice.

Tryb jest half-duplex. `Esc`/STOP anuluje pending audio, STT, LLM i TTS. Surowe audio nie
jest zapisywane. Brak mikrofonu/STT/TTS nie powoduje crasha: pozostaje wejście i wyjście
tekstowe. Test CI używa providerów mock; test docelowego mikrofonu/głośników jest manualny.
