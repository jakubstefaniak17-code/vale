from __future__ import annotations

import numpy as np

from vale.common.config import FaceConfig
from vale.face.display import RobotFaceDisplay


def test_face_display_draws_offscreen_frame() -> None:
    config = FaceConfig(
        window_width=320,
        window_height=200,
        blink_interval_min_seconds=2.5,
        blink_interval_max_seconds=6.0,
        blink_duration_seconds=0.16,
    )
    display = RobotFaceDisplay(config)
    display.update(0.5, -0.25, True)
    frame = display.draw(now=0.0)
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (200, 320, 3)
    assert frame.any()
