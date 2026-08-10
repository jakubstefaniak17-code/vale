from __future__ import annotations

import random
import time
from dataclasses import dataclass

import cv2
import numpy as np

from vale.common.config import FaceConfig
from vale.face.models import FaceIntent


@dataclass(slots=True)
class FaceDisplayState:
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    status: str = "NEUTRAL"
    target_visible: bool = False
    eye_openness: float = 1.0
    eye_squint: float = 0.0
    left_brow: float = 0.0
    right_brow: float = 0.0


class RobotFaceDisplay:
    def __init__(self, config: FaceConfig) -> None:
        self._config = config
        self._state = FaceDisplayState()
        now = time.monotonic()
        self._next_blink_at = now + self._next_blink_delay()
        self._blink_started_at: float | None = None
        self._window_name = "VALE Face"
        self._intent = FaceIntent()

    def update(self, gaze_x: float, gaze_y: float, target_visible: bool) -> None:
        self._state.gaze_x = max(-1.0, min(1.0, gaze_x))
        self._state.gaze_y = max(-1.0, min(1.0, gaze_y))
        self._state.target_visible = target_visible
        self._state.status = "TRACKING" if target_visible else "IDLE"

    @property
    def state(self) -> FaceDisplayState:
        return self._state

    def apply_intent(self, intent: FaceIntent, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        self._intent = intent.normalized() if intent.expires_at >= current else FaceIntent()

    def reset_expression(self) -> None:
        self._intent = FaceIntent()

    def draw(self, now: float | None = None) -> np.ndarray:
        """Build the face frame without opening a GUI window.

        Keeping drawing separate from ``cv2.imshow`` makes the face testable in CI and
        allows a future physical display adapter to reuse the same rendered frame.
        """
        current_time = time.monotonic() if now is None else now
        target = self._intent if self._intent.expires_at >= current_time else FaceIntent()
        interpolation = 0.18
        self._state.eye_openness += interpolation * (target.eye_openness - self._state.eye_openness)
        self._state.eye_squint += interpolation * (target.eye_squint - self._state.eye_squint)
        self._state.left_brow += interpolation * (target.left_brow - self._state.left_brow)
        self._state.right_brow += interpolation * (target.right_brow - self._state.right_brow)
        semantic_gaze_x = self._state.gaze_x + target.gaze_x
        semantic_gaze_y = self._state.gaze_y + target.gaze_y
        blink_amount = self._blink_amount(current_time)
        canvas = np.zeros(
            (self._config.window_height, self._config.window_width, 3), dtype=np.uint8
        )
        canvas[:] = (18, 18, 18)
        eye_y = self._config.window_height // 2
        eye_dx = self._config.window_width // 5
        eye_width = self._config.window_width // 5
        expression_open = self._state.eye_openness * (1.0 - 0.52 * self._state.eye_squint)
        eye_height = max(
            4,
            int(self._config.window_height * 0.22 * expression_open * (1.0 - blink_amount)),
        )

        for index, eye_x in enumerate(
            (
                self._config.window_width // 2 - eye_dx,
                self._config.window_width // 2 + eye_dx,
            )
        ):
            cv2.ellipse(
                canvas,
                (eye_x, eye_y),
                (eye_width // 2, eye_height // 2),
                0,
                0,
                360,
                (235, 235, 235),
                -1,
            )
            if eye_height > 14:
                pupil_x = eye_x + int(max(-1.0, min(1.0, semantic_gaze_x)) * eye_width * 0.16)
                pupil_y = eye_y + int(max(-1.0, min(1.0, semantic_gaze_y)) * eye_height * 0.18)
                pupil_radius = max(5, eye_height // 5)
                cv2.circle(canvas, (pupil_x, pupil_y), pupil_radius, (20, 20, 20), -1)
            brow_value = self._state.left_brow if index == 0 else self._state.right_brow
            brow_y = eye_y - max(22, self._config.window_height // 7) - int(brow_value * 14)
            brow_tilt = int(brow_value * (8 if index == 0 else -8))
            cv2.line(
                canvas,
                (eye_x - eye_width // 3, brow_y + brow_tilt),
                (eye_x + eye_width // 3, brow_y - brow_tilt),
                (205, 205, 205),
                max(2, self._config.window_height // 70),
                cv2.LINE_AA,
            )

        cv2.putText(
            canvas,
            self._state.status,
            (16, self._config.window_height - 18),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (160, 160, 160),
            1,
            cv2.LINE_AA,
        )
        return canvas

    def render(self) -> None:
        cv2.imshow(self._window_name, self.draw())

    def close(self) -> None:
        cv2.destroyWindow(self._window_name)

    def _next_blink_delay(self) -> float:
        return random.uniform(
            self._config.blink_interval_min_seconds,
            self._config.blink_interval_max_seconds,
        )

    def _blink_amount(self, now: float) -> float:
        if self._blink_started_at is None and now >= self._next_blink_at:
            self._blink_started_at = now
        if self._blink_started_at is None:
            return 0.0

        elapsed = now - self._blink_started_at
        duration = self._config.blink_duration_seconds
        if elapsed >= duration:
            self._blink_started_at = None
            self._next_blink_at = now + self._next_blink_delay()
            return 0.0
        progress = elapsed / duration
        return 1.0 - abs(2.0 * progress - 1.0)
