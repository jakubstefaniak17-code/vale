from __future__ import annotations

import pytest

from vale.common.config import AxisConfig, MotionConfig
from vale.motion.models import FaceObservation
from vale.motion.tracker import FaceTracker


def motion_config() -> MotionConfig:
    return MotionConfig(
        pan=AxisConfig(60, 120, 90, False, 20),
        tilt=AxisConfig(70, 110, 90, False, 15),
        dead_zone_x=0.1,
        dead_zone_y=0.1,
        smoothing_alpha=1.0,
        maximum_speed_deg_per_second=100,
        maximum_acceleration_deg_per_second2=1000,
        lost_target_hold_seconds=1.0,
        neutral_return_delay_seconds=2.0,
        neutral_return_speed_deg_per_second=20,
    )


def test_centered_face_keeps_neutral_pose() -> None:
    tracker = FaceTracker(motion_config())
    output = tracker.update(FaceObservation(0.02, -0.03), 0.0, 0.1)
    assert output.pose.pan_deg == pytest.approx(90)
    assert output.pose.tilt_deg == pytest.approx(90)


def test_face_right_moves_pan_positive() -> None:
    tracker = FaceTracker(motion_config())
    output = tracker.update(FaceObservation(0.8, 0.0), 0.0, 0.1)
    assert output.pose.pan_deg > 90
    assert output.pose.pan_deg <= 120


def test_axis_limits_are_never_exceeded() -> None:
    tracker = FaceTracker(motion_config())
    now = 0.0
    for _ in range(100):
        now += 0.1
        output = tracker.update(FaceObservation(1.0, 1.0), now, 0.1)
    assert output.pose.pan_deg == pytest.approx(120)
    assert output.pose.tilt_deg == pytest.approx(110)


def test_returns_to_neutral_after_target_absence() -> None:
    tracker = FaceTracker(motion_config())
    tracker.update(FaceObservation(1.0, 0.0), 0.0, 0.1)
    moved = tracker.pose.pan_deg
    assert moved > 90
    for step in range(1, 60):
        tracker.update(None, step * 0.1, 0.1)
    assert tracker.pose.pan_deg == pytest.approx(90)


def test_inverted_axis_reverses_direction() -> None:
    config = motion_config()
    inverted = MotionConfig(
        pan=AxisConfig(60, 120, 90, True, 20),
        tilt=config.tilt,
        dead_zone_x=config.dead_zone_x,
        dead_zone_y=config.dead_zone_y,
        smoothing_alpha=config.smoothing_alpha,
        maximum_speed_deg_per_second=config.maximum_speed_deg_per_second,
        maximum_acceleration_deg_per_second2=config.maximum_acceleration_deg_per_second2,
        lost_target_hold_seconds=config.lost_target_hold_seconds,
        neutral_return_delay_seconds=config.neutral_return_delay_seconds,
        neutral_return_speed_deg_per_second=config.neutral_return_speed_deg_per_second,
    )
    tracker = FaceTracker(inverted)
    output = tracker.update(FaceObservation(0.8, 0.0), 0.0, 0.1)
    assert output.pose.pan_deg < 90
