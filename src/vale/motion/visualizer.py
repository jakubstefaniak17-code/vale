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

    def draw(
        self,
        pose: HeadPose,
        desired_pose: HeadPose | None = None,
        face_frame: np.ndarray | None = None,
    ) -> np.ndarray:
        canvas = np.zeros((self._height, self._width, 3), dtype=np.uint8)
        canvas[:] = (15, 18, 22)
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

        base_x = self._width // 2
        base_y = self._height - 45
        pan_x = base_x + int(pan_norm * 48)
        pan_y = base_y - 42
        tilt_x = pan_x
        tilt_y = pan_y - 58
        head_x = tilt_x + int(pan_norm * 42)
        head_y = tilt_y + int(tilt_norm * 35) - 38

        cv2.rectangle(canvas, (base_x - 95, base_y), (base_x + 95, base_y + 25), (65, 75, 85), -1)
        cv2.ellipse(canvas, (base_x, base_y), (54, 15), 0, 0, 360, (120, 135, 148), 3)
        cv2.line(canvas, (pan_x, pan_y), (tilt_x, tilt_y), (130, 145, 155), 16)
        cv2.circle(canvas, (pan_x, pan_y), 17, (70, 150, 210), -1)
        cv2.circle(canvas, (tilt_x, tilt_y), 15, (220, 150, 65), -1)
        cv2.line(canvas, (tilt_x, tilt_y), (head_x, head_y), (130, 145, 155), 9)
        head_left, head_top = head_x - 70, head_y - 44
        cv2.rectangle(canvas, (head_left, head_top), (head_x + 70, head_y + 44), (70, 80, 90), -1)
        cv2.rectangle(
            canvas, (head_left + 8, head_top + 7), (head_x + 62, head_y + 36), (15, 18, 22), -1
        )
        if face_frame is not None:
            miniature = cv2.resize(face_frame, (124, 72))
            canvas[head_top + 8 : head_top + 80, head_left + 8 : head_left + 132] = miniature

        desired = desired_pose or pose
        desired_pan = self._normalize(
            desired.pan_deg,
            self._config.pan.minimum_deg,
            self._config.pan.maximum_deg,
        )
        desired_tilt = self._normalize(
            desired.tilt_deg,
            self._config.tilt.minimum_deg,
            self._config.tilt.maximum_deg,
        )
        marker_x = base_x + int(desired_pan * 100)
        marker_y = 38 + int(desired_tilt * 25)
        cv2.drawMarker(canvas, (marker_x, marker_y), (90, 220, 255), cv2.MARKER_CROSS, 16, 2)
        cv2.line(canvas, (base_x - 100, 38), (base_x + 100, 38), (65, 75, 85), 1)
        cv2.putText(
            canvas,
            (
                f"ACT {pose.pan_deg:.1f}/{pose.tilt_deg:.1f}  "
                f"DES {desired.pan_deg:.1f}/{desired.tilt_deg:.1f}"
            ),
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
