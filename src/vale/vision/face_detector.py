from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from vale.common.config import VisionConfig
from vale.motion.models import FaceObservation


@dataclass(frozen=True, slots=True)
class FaceDetection:
    x: int
    y: int
    width: int
    height: int
    observation: FaceObservation


class HaarFaceDetector:
    def __init__(self, config: VisionConfig) -> None:
        self._config = config
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._cascade = cv2.CascadeClassifier(cascade_path)
        if self._cascade.empty():
            raise RuntimeError("OpenCV Haar cascade could not be loaded")

    def detect_largest(self, frame: np.ndarray) -> FaceDetection | None:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self._cascade.detectMultiScale(
            gray,
            scaleFactor=self._config.detection_scale_factor,
            minNeighbors=self._config.detection_min_neighbors,
            minSize=(self._config.minimum_face_size_px, self._config.minimum_face_size_px),
        )
        if len(faces) == 0:
            return None
        x, y, width, height = max(faces, key=lambda item: int(item[2]) * int(item[3]))
        frame_height, frame_width = frame.shape[:2]
        center_x = x + width / 2
        center_y = y + height / 2
        normalized_x = (center_x - frame_width / 2) / (frame_width / 2)
        normalized_y = (center_y - frame_height / 2) / (frame_height / 2)
        return FaceDetection(
            int(x),
            int(y),
            int(width),
            int(height),
            FaceObservation(float(normalized_x), float(normalized_y)),
        )
