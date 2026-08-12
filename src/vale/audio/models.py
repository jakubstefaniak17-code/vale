from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class AudioChunk:
    samples: np.ndarray
    sample_rate: int
    timestamp: float


@dataclass(frozen=True, slots=True)
class Transcript:
    text: str
    language: str
    confidence: float
    latency_ms: float


@dataclass(frozen=True, slots=True)
class AudioProviderMetrics:
    latency_ms: float = 0.0
    audio_seconds: float = 0.0
    real_time_factor: float = 0.0
    error: str | None = None
    time_to_first_audio_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class VoiceActivity:
    speech_started: bool
    speech_ended: bool
    active: bool
    rms: float
