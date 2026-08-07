from __future__ import annotations

from tests.test_tracker import motion_config
from vale.motion.models import HeadPose
from vale.motion.planner import MotionPlanner


def test_planner_limits_velocity_and_acceleration() -> None:
    config = motion_config()
    planner = MotionPlanner(config)
    previous_velocity = 0.0
    for _ in range(20):
        state = planner.update(HeadPose(120, 110), 0.02)
        assert abs(state.velocity.pan_deg_s) <= config.maximum_speed_deg_per_second
        assert (
            abs(state.acceleration.pan_deg_s2) <= config.maximum_acceleration_deg_per_second2 + 1e-6
        )
        assert abs(state.velocity.pan_deg_s - previous_velocity) <= (
            config.maximum_acceleration_deg_per_second2 * 0.02 + 1e-6
        )
        previous_velocity = state.velocity.pan_deg_s


def test_planner_emergency_stop_freezes_pose() -> None:
    planner = MotionPlanner(motion_config())
    planner.update(HeadPose(120, 90), 0.1)
    before = planner.actual_pose
    planner.emergency_stop()
    state = planner.update(HeadPose(60, 90), 0.1)
    assert state.actual_pose == before
    assert state.velocity.pan_deg_s == 0.0
