from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np

from vale.perception.activity import ActivityInterpreter
from vale.perception.events import HumanEventBus
from vale.perception.history import HumanMotionHistory
from vale.perception.models import (
    HumanEvent,
    HumanObservation,
    HumanState,
    ProviderMetrics,
)
from vale.perception.provider import HumanPoseProvider
from vale.perception.tracker import PersonTracker


@dataclass(frozen=True, slots=True)
class HumanPerceptionSnapshot:
    observation: HumanObservation | None
    state: HumanState
    events: tuple[HumanEvent, ...]
    metrics: ProviderMetrics
    provider_name: str
    provider_available: bool
    timestamp: float
    error: str | None = None


class HumanPerceptionWorker:
    """Latest-frame worker: new input replaces stale queued input."""

    def __init__(
        self,
        provider: HumanPoseProvider,
        inference_hz: int = 12,
        history_seconds: float = 2.5,
        lost_timeout_seconds: float = 1.0,
        target_switch_margin: float = 0.18,
    ) -> None:
        self.provider = provider
        self.inference_interval = 1.0 / max(1, inference_hz)
        self.tracker = PersonTracker(lost_timeout_seconds, target_switch_margin)
        self.history = HumanMotionHistory(history_seconds)
        self.event_bus = HumanEventBus()
        self.interpreter = ActivityInterpreter(self.history, self.event_bus)
        now = time.monotonic()
        self._snapshot = HumanPerceptionSnapshot(
            None,
            HumanState(),
            (),
            ProviderMetrics(),
            provider.name,
            provider.available,
            now,
            provider.error,
        )
        self._condition = threading.Condition()
        self._pending: tuple[np.ndarray, float] | None = None
        self._stop = False
        self._enabled = True
        self._thread: threading.Thread | None = None
        self._dropped = 0

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="vale-human-perception", daemon=True)
        self._thread.start()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def submit(self, frame: np.ndarray, timestamp: float) -> None:
        with self._condition:
            if not self._enabled or self._stop:
                return
            if self._pending is not None:
                self._dropped += 1
            self._pending = (frame.copy(), timestamp)
            self._condition.notify()

    def snapshot(self) -> HumanPerceptionSnapshot:
        with self._condition:
            return self._snapshot

    def set_enabled(self, enabled: bool) -> None:
        with self._condition:
            self._enabled = enabled
            if not enabled:
                self._pending = None
                self.tracker.clear()
                self.interpreter.reset()
                now = time.monotonic()
                self._snapshot = HumanPerceptionSnapshot(
                    None,
                    HumanState(),
                    (),
                    ProviderMetrics(dropped_frames=self._dropped),
                    self.provider.name,
                    self.provider.available,
                    now,
                    self.provider.error,
                )
            self._condition.notify_all()

    def close(self) -> None:
        with self._condition:
            self._stop = True
            self._pending = None
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self.provider.close()

    def _run(self) -> None:
        last_finished = float("-inf")
        processed_times: list[float] = []
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._stop or (self._enabled and self._pending is not None)
                )
                if self._stop:
                    return
                assert self._pending is not None
                frame, frame_timestamp = self._pending
                self._pending = None
            remaining = self.inference_interval - (time.monotonic() - last_finished)
            if remaining > 0:
                time.sleep(remaining)
            started = time.perf_counter()
            error: str | None = self.provider.error
            try:
                detections = self.provider.detect(frame, frame_timestamp)
                observation = self.tracker.update(detections, frame_timestamp)
                state = self.interpreter.update(observation, frame_timestamp)
                self.tracker.set_activity(state.activity.value)
            except Exception as exc:  # provider boundary must not terminate V0
                observation = None
                state = self.interpreter.update(None, frame_timestamp)
                error = f"{type(exc).__name__}: {exc}"
            completed = time.monotonic()
            last_finished = completed
            processed_times.append(completed)
            cutoff = completed - 1.0
            processed_times = [item for item in processed_times if item >= cutoff]
            pipeline_ms = (time.perf_counter() - started) * 1000.0
            metrics = ProviderMetrics(
                float(len(processed_times)),
                self.provider.last_pose_latency_ms,
                self.provider.last_hand_latency_ms,
                pipeline_ms,
                self._dropped,
            )
            snapshot = HumanPerceptionSnapshot(
                observation,
                state,
                self.event_bus.drain(),
                metrics,
                self.provider.name,
                self.provider.available,
                frame_timestamp,
                error,
            )
            with self._condition:
                if self._enabled:
                    self._snapshot = snapshot
                else:
                    # Privacy may have been enabled while inference was in flight.
                    # Discard the result and clear any geometry produced by that frame.
                    self.tracker.clear()
                    self.interpreter.reset()
