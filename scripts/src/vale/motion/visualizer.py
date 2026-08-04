from __future__ import annotations

import cv2
import numpy as np

from vale.common.config import MotionConfig
from vale.motion.models import HeadPose


class MotionVisualizer:
    def __init__(self, config: MotionConfig, width: int = 420, height: int = 320) -> None:
        self._config = config
        self._width = width
        self._height = height
        self._window_name = "VALE Motion Simulation"

    def draw(self, pose: HeadPose) -> np.ndarray:
        canvas = np.zeros((self._height, self._width, 3), dtype=np.uint8)
        pan_norm = self._normalize(
            pose.pan_deg,
            self._config.pan.minimum_deg,
            self._config.pan.maximum_deg,
        )
        tilt_norm = self._normalize(
            pose.tilt_deg,
            self._config.tilt.minimum_deg,
            self._config.tilt.maximum_deg,
        )

        center_x = self._width // 2 + int(pan_norm * self._width * 0.22)
        center_y = self._height // 2 + int(tilt_norm * self._height * 0.18)
        radius = min(self._width, self._height) // 5

        cv2.line(
            canvas,
            (self._width // 2, 35),
            (self._width // 2, self._height - 35),
            (70, 70, 70),
            1,
        )
        cv2.line(
            canvas,
            (35, self._height // 2),
            (self._width - 35, self._height // 2),
            (70, 70, 70),
            1,
        )
        cv2.circle(canvas, (center_x, center_y), radius, (220, 220, 220), 2)
        cv2.line(
            canvas,
            (center_x, center_y),
            (center_x + int(pan_norm * radius), center_y + int(tilt_norm * radius)),
            (220, 220, 220),
            3,
        )
        cv2.putText(
            canvas,
            f"PAN {pose.pan_deg:.1f}  TILT {pose.tilt_deg:.1f}",
            (20, self._height - 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (190, 190, 190),
            1,
            cv2.LINE_AA,
        )
        return canvas

    def render(self, pose: HeadPose) -> None:
        cv2.imshow(self._window_name, self.draw(pose))

    @staticmethod
    def _normalize(value: float, minimum: float, maximum: float) -> float:
        midpoint = (minimum + maximum) / 2.0
        half_range = (maximum - minimum) / 2.0
        if half_range <= 0:
            return 0.0
        return max(-1.0, min(1.0, (value - midpoint) / half_range))
