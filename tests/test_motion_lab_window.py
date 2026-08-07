from __future__ import annotations

import numpy as np

from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionState,
    TrackingMode,
)
from vale.ui.motion_lab_window import MotionLabWindow


def test_motion_lab_composes_single_dashboard_frame() -> None:
    window = object.__new__(MotionLabWindow)
    camera = np.zeros((480, 640, 3), dtype=np.uint8)
    twin = np.zeros((500, 540, 3), dtype=np.uint8)
    motion = MotionState(
        HeadPose(95.0, 87.0),
        HeadPose(93.0, 89.0),
        HeadVelocity(4.0, -2.0),
        HeadAcceleration(20.0, -10.0),
        True,
    )
    canvas = window.draw(
        camera,
        twin,
        motion,
        TrackingMode.VALE,
        "TRACKING",
        "LOCKED",
        (0.2, -0.1),
        True,
        True,
        False,
    )
    assert canvas.shape == (900, 1280, 3)
    assert canvas[720, 1100].any()  # emergency-stop button is visible
