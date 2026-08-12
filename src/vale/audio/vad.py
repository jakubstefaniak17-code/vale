from __future__ import annotations

import math

import numpy as np

from vale.audio.models import AudioChunk, VoiceActivity


class EnergyVoiceActivityDetector:
    """Dependency-free local VAD with start/end hysteresis."""

    def __init__(
        self,
        threshold_rms: float = 0.018,
        start_blocks: int = 2,
        end_blocks: int = 18,
    ) -> None:
        self.threshold_rms = threshold_rms
        self.start_blocks = start_blocks
        self.end_blocks = end_blocks
        self._speech_blocks = 0
        self._silence_blocks = 0
        self._active = False
        self._noise_floor = threshold_rms / 3.0

    def process(self, chunk: AudioChunk) -> VoiceActivity:
        samples = np.asarray(chunk.samples, dtype=np.float32)
        rms = math.sqrt(float(np.mean(samples * samples))) if samples.size else 0.0
        started = ended = False
        if not self._active and rms < self.threshold_rms:
            self._noise_floor = self._noise_floor * 0.96 + rms * 0.04
        start_threshold = max(self.threshold_rms, self._noise_floor * 2.8)
        active_threshold = max(self.threshold_rms * 0.55, self._noise_floor * 1.8)
        threshold = active_threshold if self._active else start_threshold
        if rms >= threshold:
            self._speech_blocks += 1
            self._silence_blocks = 0
            if not self._active and self._speech_blocks >= self.start_blocks:
                self._active = True
                started = True
        else:
            self._silence_blocks += 1
            self._speech_blocks = 0
            if self._active and self._silence_blocks >= self.end_blocks:
                self._active = False
                ended = True
        return VoiceActivity(started, ended, self._active, rms)

    def reset(self) -> None:
        self._speech_blocks = 0
        self._silence_blocks = 0
        self._active = False
        self._noise_floor = self.threshold_rms / 3.0
