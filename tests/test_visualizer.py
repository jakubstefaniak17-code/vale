from __future__ import annotations

import numpy as np

from vale.common.config import AxisConfig, MotionConfig
from vale.motion.models import HeadPose
from vale.motion.visualizer import MotionVisualizer


def _config() -> MotionConfig:
    return MotionConfig(
        pan=AxisConfig(60, 120, 90, False, 20),
        tilt=AxisConfig(70, 110, 90, False, 15),
        dead_zone_x=0.1,
        dead_zone_y=0.1,
        smoothing_alpha=0.2,
        maximum_speed_deg_per_second=50,
        maximum_acceleration_deg_per_second2=100,
        lost_target_hold_seconds=1,
        neutral_return_delay_seconds=3,
        neutral_return_speed_deg_per_second=15,
    )


def test_motion_visualizer_draws_frame() -> None:
    visualizer = MotionVisualizer(_config(), width=400, height=300)
    frame = visualizer.draw(HeadPose(100, 85))
    assert isinstance(frame, np.ndarray)
    assert frame.shape == (300, 400, 3)
    assert frame.any()
