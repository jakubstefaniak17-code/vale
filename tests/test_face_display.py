from __future__ import annotations

import numpy as np

from vale.common.config import FaceConfig
from vale.face.display import RobotFaceDisplay
from vale.face.models import FaceIntent


def _display() -> RobotFaceDisplay:
    return RobotFaceDisplay(
        FaceConfig(
            window_width=320,
            window_height=200,
            blink_interval_min_seconds=2.5,
            blink_interval_max_seconds=6.0,
            blink_duration_seconds=0.16,
        )
    )


def test_face_display_draws_offscreen_frame() -> None:
    display = _display()
    display.update(0.5, -0.25, True)
    frame = display.draw(now=0.0)
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (200, 320, 3)
    assert frame.any()


def test_blink_and_squint_are_independent() -> None:
    display = _display()
    display.apply_intent(FaceIntent(eye_squint=0.6, expires_at=5.0), now=0.0)
    display._next_blink_at = 1.0
    display.draw(now=1.0)
    display.draw(now=1.08)
    assert display.state.eye_squint > 0.0
    assert display._blink_started_at == 1.0


def test_brows_interpolate_smoothly() -> None:
    display = _display()
    display.apply_intent(FaceIntent(left_brow=0.8, right_brow=-0.4, expires_at=5.0), now=0.0)
    display.draw(now=0.1)
    first_left = display.state.left_brow
    first_right = display.state.right_brow
    display.draw(now=0.2)
    assert 0.0 < first_left < display.state.left_brow < 0.8
    assert -0.4 < display.state.right_brow < first_right < 0.0


def test_expired_surprise_returns_face_to_baseline() -> None:
    display = _display()
    display.apply_intent(
        FaceIntent(eye_openness=1.16, left_brow=0.5, right_brow=0.5, expires_at=1.0),
        now=0.0,
    )
    for step in range(5):
        display.draw(now=step * 0.1)
    surprised_openness = display.state.eye_openness
    surprised_brow = display.state.left_brow
    for step in range(30):
        display.draw(now=2.0 + step * 0.1)
    assert surprised_openness > 1.0
    assert surprised_brow > 0.0
    assert abs(display.state.eye_openness - 1.0) < 0.01
    assert abs(display.state.left_brow) < 0.01
    assert abs(display.state.right_brow) < 0.01
