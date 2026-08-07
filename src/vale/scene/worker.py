from __future__ import annotations

import threading

import numpy as np

from vale.perception.models import HumanObservation
from vale.scene.expressions import FacialExpressionProvider
from vale.scene.models import CameraPose, SceneSnapshot
from vale.scene.pipeline import SceneUnderstandingPipeline


class SceneUnderstandingWorker:
    """Latest-frame worker keeping object/expression inference outside the GUI thread."""

    def __init__(
        self,
        pipeline: SceneUnderstandingPipeline,
        expression_provider: FacialExpressionProvider,
    ) -> None:
        self.pipeline = pipeline
        self.expression_provider = expression_provider
        self._condition = threading.Condition()
        self._pending: tuple[np.ndarray, float, HumanObservation | None, CameraPose] | None = None
        self._snapshot = SceneSnapshot()
        self._enabled = True
        self._stop = False
        self._thread: threading.Thread | None = None
        self._dropped_frames = 0
        self._last_expression_at = float("-inf")

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run, name="vale-scene-v3", daemon=True)
        self._thread.start()

    def submit(
        self,
        frame: np.ndarray,
        timestamp: float,
        human: HumanObservation | None,
        camera: CameraPose,
    ) -> None:
        with self._condition:
            if not self._enabled or self._stop:
                return
            if self._pending is not None:
                self._dropped_frames += 1
            self._pending = frame.copy(), timestamp, human, camera
            self._condition.notify()

    def snapshot(self) -> SceneSnapshot:
        with self._condition:
            return self._snapshot

    @property
    def dropped_frames(self) -> int:
        return self._dropped_frames

    def set_enabled(self, enabled: bool) -> None:
        with self._condition:
            self._enabled = enabled
            if not enabled:
                self._pending = None
                self.pipeline.clear()
                self._snapshot = SceneSnapshot(privacy_active=True)
            self._condition.notify_all()

    def close(self) -> None:
        with self._condition:
            self._stop = True
            self._pending = None
            self._condition.notify_all()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self.expression_provider.close()
        self.pipeline.close()

    def _run(self) -> None:
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._stop or (self._enabled and self._pending is not None)
                )
                if self._stop:
                    return
                assert self._pending is not None
                frame, timestamp, human, camera = self._pending
                self._pending = None
            try:
                expression = None
                if timestamp - self._last_expression_at >= 0.125:
                    expression = self.expression_provider.observe(frame, timestamp)
                    self._last_expression_at = timestamp
                snapshot = self.pipeline.update(
                    frame,
                    timestamp,
                    human,
                    camera,
                    expression,
                    persist=False,
                )
            except Exception as error:  # provider boundary must not terminate the GUI
                snapshot = SceneSnapshot(
                    timestamp=timestamp,
                    provider_name=self.pipeline.detector.name,
                    provider_available=False,
                    error=f"{type(error).__name__}: {error}",
                )
            with self._condition:
                if self._enabled:
                    if self.pipeline.memory is not None:
                        self.pipeline.memory.record(snapshot)
                    self._snapshot = snapshot
                else:
                    self.pipeline.clear()
                    self._snapshot = SceneSnapshot(timestamp=timestamp, privacy_active=True)
