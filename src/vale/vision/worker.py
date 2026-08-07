from __future__ import annotations

import threading
import time
from dataclasses import dataclass

import numpy as np

from vale.vision.camera import CameraSource
from vale.vision.face_detector import FaceDetection, FaceDetector


@dataclass(frozen=True, slots=True)
class VisionSnapshot:
    frame: np.ndarray | None
    detection: FaceDetection | None
    timestamp: float
    camera_active: bool
    error: str | None = None


class CameraVisionWorker:
    """Keeps blocking camera I/O and detection away from the UI loop."""

    def __init__(
        self, camera: CameraSource, detector: FaceDetector, detection_hz: int = 12
    ) -> None:
        self.camera = camera
        self.detector = detector
        self.detection_interval = 1.0 / max(1, detection_hz)
        self._snapshot = VisionSnapshot(None, None, time.monotonic(), False)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="vale-vision", daemon=True)
        self._thread.start()

    def snapshot(self) -> VisionSnapshot:
        with self._lock:
            snapshot = self._snapshot
        frame = None if snapshot.frame is None else snapshot.frame.copy()
        return VisionSnapshot(
            frame,
            snapshot.detection,
            snapshot.timestamp,
            snapshot.camera_active,
            snapshot.error,
        )

    def close(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self.camera.close()

    def _run(self) -> None:
        try:
            self.camera.open()
            last_detection = float("-inf")
            detection: FaceDetection | None = None
            while not self._stop.is_set():
                frame = self.camera.read()
                now = time.monotonic()
                if now - last_detection >= self.detection_interval:
                    detection = self.detector.detect_largest(frame)
                    last_detection = now
                with self._lock:
                    self._snapshot = VisionSnapshot(frame, detection, now, True)
        except RuntimeError as exc:
            with self._lock:
                self._snapshot = VisionSnapshot(None, None, time.monotonic(), False, str(exc))
        finally:
            self.camera.close()
