from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np


class CameraSource:
    def __init__(self, source: int | str, width: int, height: int) -> None:
        self._source = source
        self._width = width
        self._height = height
        self._capture: cv2.VideoCapture | None = None

    def open(self) -> None:
        if isinstance(self._source, int):
            capture = cv2.VideoCapture(self._source, cv2.CAP_DSHOW)
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self._width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        else:
            path = Path(self._source)
            if not path.exists():
                raise RuntimeError(f"Video file does not exist: {path}")
            capture = cv2.VideoCapture(str(path))

        if not capture.isOpened():
            capture.release()
            raise RuntimeError(f"Cannot open video source {self._source!r}")
        self._capture = capture

    def read(self) -> np.ndarray:
        if self._capture is None:
            raise RuntimeError("Camera is not open")
        ok, frame = self._capture.read()
        if not ok or frame is None:
            if isinstance(self._source, str):
                self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = self._capture.read()
            if not ok or frame is None:
                raise RuntimeError("Camera frame capture failed")
        return frame

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None


class OfflineCameraSource:
    """Produces neutral frames when no camera is available in simulation mode."""

    def __init__(self, width: int, height: int, reason: str) -> None:
        self._width = width
        self._height = height
        self._reason = reason

    def open(self) -> None:
        return None

    def read(self) -> np.ndarray:
        frame = np.zeros((self._height, self._width, 3), dtype=np.uint8)
        cv2.putText(
            frame,
            "CAMERA OFFLINE",
            (24, self._height // 2 - 8),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (220, 220, 220),
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            self._reason[:70],
            (24, self._height // 2 + 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            (140, 140, 140),
            1,
            cv2.LINE_AA,
        )
        return frame

    def close(self) -> None:
        return None
