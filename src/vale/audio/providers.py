from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from itertools import chain
from pathlib import Path
from threading import Event, RLock
from typing import Any, Protocol

import numpy as np

from vale.audio.models import AudioChunk, AudioProviderMetrics, Transcript
from vale.conversation.models import ProviderHealth

AudioCallback = Callable[[AudioChunk], None]


class AudioInputProvider(Protocol):
    def start(self, callback: AudioCallback) -> ProviderHealth: ...

    def stop(self) -> None: ...

    def clear(self) -> None: ...

    def health(self) -> ProviderHealth: ...


class SpeechToTextProvider(Protocol):
    def load(self) -> ProviderHealth: ...

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> Transcript: ...

    def cancel(self) -> None: ...

    def unload(self) -> None: ...

    def health(self) -> ProviderHealth: ...

    def metrics(self) -> AudioProviderMetrics: ...


class SpeechSynthesisProvider(Protocol):
    def load(self) -> ProviderHealth: ...

    def speak(self, text: str) -> AudioProviderMetrics: ...

    def cancel(self) -> None: ...

    def unload(self) -> None: ...

    def health(self) -> ProviderHealth: ...

    def metrics(self) -> AudioProviderMetrics: ...


class SoundDeviceAudioInputProvider:
    """Callback microphone provider; audio exists only in bounded RAM buffers."""

    def __init__(
        self,
        sample_rate: int = 16000,
        block_seconds: float = 0.05,
        device: int | str | None = None,
    ) -> None:
        self.sample_rate = sample_rate
        self.block_seconds = block_seconds
        self.device = device
        self._stream: Any = None
        self._callback: AudioCallback | None = None
        self._error: str | None = None
        self._recent: deque[np.ndarray] = deque(maxlen=200)
        self._lock = RLock()

    def start(self, callback: AudioCallback) -> ProviderHealth:
        if self._stream is not None:
            return self.health()
        self._callback = callback
        try:
            import sounddevice as sd

            def on_audio(
                indata: np.ndarray,
                frames: int,
                callback_time: Any,
                status: Any,
            ) -> None:
                del frames, callback_time
                if status:
                    self._error = str(status)
                samples = np.asarray(indata[:, 0], dtype=np.float32).copy()
                with self._lock:
                    self._recent.append(samples)
                if self._callback is not None:
                    self._callback(AudioChunk(samples, self.sample_rate, time.monotonic()))

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                blocksize=max(1, round(self.sample_rate * self.block_seconds)),
                device=self.device,
                callback=on_audio,
            )
            self._stream.start()
        except Exception as exc:
            self._stream = None
            self._error = f"{type(exc).__name__}: {exc}"
        return self.health()

    def stop(self) -> None:
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
        self.clear()

    def clear(self) -> None:
        with self._lock:
            self._recent.clear()

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            self._stream is not None,
            "sounddevice-microphone",
            self._error or ("active" if self._stream is not None else "not started"),
        )


class FasterWhisperSTTProvider:
    def __init__(
        self,
        model: str | Path = "small",
        device: str = "cpu",
        compute_type: str = "int8",
        language: str = "pl",
    ) -> None:
        self.model_source = str(model)
        self.device = device
        self.compute_type = compute_type
        self.language = language
        self._model: Any = None
        self._cancelled = False
        self._metrics = AudioProviderMetrics()
        self._error: str | None = None

    def load(self) -> ProviderHealth:
        if self._model is not None:
            return self.health()
        try:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_source,
                device=self.device,
                compute_type=self.compute_type,
            )
            self._error = None
        except Exception as exc:
            self._model = None
            self._error = f"{type(exc).__name__}: {exc}"
        return self.health()

    def transcribe(self, samples: np.ndarray, sample_rate: int) -> Transcript:
        if sample_rate != 16000:
            raise ValueError("faster-whisper input must be 16 kHz mono audio")
        if not self.load().ready or self._model is None:
            raise RuntimeError(self._error or "STT unavailable")
        self._cancelled = False
        started = time.perf_counter()
        duration = len(samples) / 16000.0
        try:
            segments, info = self._model.transcribe(
                np.asarray(samples, dtype=np.float32),
                language=self.language,
                beam_size=3,
                vad_filter=False,
                condition_on_previous_text=False,
                initial_prompt="Naturalna rozmowa po polsku z robotem VALE.",
                without_timestamps=True,
            )
            parts: list[str] = []
            probabilities: list[float] = []
            for segment in segments:
                if self._cancelled:
                    raise RuntimeError("STT cancelled")
                parts.append(str(segment.text).strip())
                probabilities.append(max(0.0, min(1.0, 1.0 - float(segment.no_speech_prob))))
            latency = (time.perf_counter() - started) * 1000.0
            self._metrics = AudioProviderMetrics(
                latency,
                duration,
                0.0 if duration <= 0.0 else latency / 1000.0 / duration,
            )
            confidence = sum(probabilities) / len(probabilities) if probabilities else 0.0
            language = str(getattr(info, "language", self.language))
            return Transcript(" ".join(parts).strip(), language, confidence, latency)
        except Exception as exc:
            self._metrics = AudioProviderMetrics(
                (time.perf_counter() - started) * 1000.0,
                duration,
                error=f"{type(exc).__name__}: {exc}",
            )
            raise

    def cancel(self) -> None:
        self._cancelled = True

    def unload(self) -> None:
        self._model = None

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            self._model is not None,
            f"faster-whisper-{Path(self.model_source).name}",
            self._error or (f"{self.device}/{self.compute_type}" if self._model else "not loaded"),
        )

    def metrics(self) -> AudioProviderMetrics:
        return self._metrics


class PiperSpeechSynthesisProvider:
    """Local Polish Piper voice with RAM-only synthesis and cancellable playback."""

    def __init__(self, model_path: Path, use_cuda: bool = False) -> None:
        self.model_path = model_path
        self.use_cuda = use_cuda
        self._voice: Any = None
        self._metrics = AudioProviderMetrics()
        self._error: str | None = None
        self._cancelled = Event()

    def load(self) -> ProviderHealth:
        if self._voice is not None:
            return self.health()
        if not self.model_path.is_file():
            self._error = f"voice missing: {self.model_path}"
            return self.health()
        try:
            from piper import PiperVoice

            self._voice = PiperVoice.load(str(self.model_path), use_cuda=self.use_cuda)
            self._error = None
        except Exception as exc:
            self._voice = None
            self._error = f"{type(exc).__name__}: {exc}"
        return self.health()

    def speak(self, text: str) -> AudioProviderMetrics:
        if not text.strip():
            return AudioProviderMetrics()
        if not self.load().ready or self._voice is None:
            raise RuntimeError(self._error or "TTS unavailable")
        started = time.perf_counter()
        self._cancelled.clear()
        try:
            import sounddevice as sd

            chunks = iter(self._voice.synthesize(text.strip()))
            first = next(chunks, None)
            if first is None:
                raise RuntimeError("Piper returned no audio")
            sample_rate = int(first.sample_rate)
            total_samples = 0
            first_audio_at: float | None = None
            with sd.OutputStream(samplerate=sample_rate, channels=1, dtype="int16") as output:
                for chunk in chain((first,), chunks):
                    if self._cancelled.is_set():
                        raise RuntimeError("TTS cancelled")
                    audio = np.frombuffer(chunk.audio_int16_bytes, dtype=np.int16)
                    if audio.size == 0:
                        continue
                    if first_audio_at is None:
                        first_audio_at = time.perf_counter()
                    output.write(audio.reshape(-1, 1))
                    total_samples += int(audio.size)
            latency = (time.perf_counter() - started) * 1000.0
            duration = total_samples / float(sample_rate)
            self._metrics = AudioProviderMetrics(
                latency,
                duration,
                0.0 if duration <= 0.0 else latency / 1000.0 / duration,
                time_to_first_audio_ms=(
                    0.0 if first_audio_at is None else (first_audio_at - started) * 1000.0
                ),
            )
            return self._metrics
        except Exception as exc:
            self._metrics = AudioProviderMetrics(
                (time.perf_counter() - started) * 1000.0,
                error=f"{type(exc).__name__}: {exc}",
            )
            raise

    def cancel(self) -> None:
        self._cancelled.set()
        try:
            import sounddevice as sd

            sd.stop()
        except ImportError:
            pass

    def unload(self) -> None:
        self.cancel()
        self._voice = None

    def health(self) -> ProviderHealth:
        return ProviderHealth(
            self._voice is not None,
            f"piper-{self.model_path.stem}",
            self._error or ("ready" if self._voice is not None else "not loaded"),
        )

    def metrics(self) -> AudioProviderMetrics:
        return self._metrics


class TextOnlySpeechSynthesisProvider:
    def __init__(self, detail: str = "TTS bundle missing; text fallback active") -> None:
        self.detail = detail

    def load(self) -> ProviderHealth:
        return self.health()

    def speak(self, text: str) -> AudioProviderMetrics:
        del text
        return AudioProviderMetrics(error=self.detail)

    def cancel(self) -> None:
        return None

    def unload(self) -> None:
        return None

    def health(self) -> ProviderHealth:
        return ProviderHealth(False, "text-only", self.detail)

    def metrics(self) -> AudioProviderMetrics:
        return AudioProviderMetrics(error=self.detail)
