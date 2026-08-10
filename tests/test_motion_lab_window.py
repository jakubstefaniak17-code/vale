from __future__ import annotations

import numpy as np

from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionState,
    TrackingMode,
)
from vale.ui.motion_lab_window import MotionLabWindow, _ascii_ui


def test_opencv_ui_transliterates_polish_text() -> None:
    assert _ascii_ui("Widzę żółty kubek. Naciśnij C.") == "Widze zolty kubek. Nacisnij C."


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
    assert canvas.shape == (760, 1180, 3)
    assert canvas[250, 126].any()  # conversation avatar is visible
    assert canvas[650, 1050].any()  # composer and send action are visible
