from __future__ import annotations

from vale.app.calibrate import _clamp
from vale.common.config import AxisConfig


def test_calibration_clamps_to_mechanical_limits() -> None:
    axis = AxisConfig(60, 120, 90, False, 20)
    assert _clamp(30, axis) == 60
    assert _clamp(150, axis) == 120
    assert _clamp(95, axis) == 95
