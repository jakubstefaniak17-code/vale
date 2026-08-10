from __future__ import annotations

from vale.hardware.actuator import Actuator
from vale.motion.models import HeadPose, MotionCommand, MotionState
from vale.motion.planner import MotionPlanner


def plan_and_dispatch(
    planner: MotionPlanner,
    actuator: Actuator,
    desired: HeadPose,
    timestamp: float,
    dt_seconds: float,
    allow_motion: bool,
    returning_to_neutral: bool = False,
) -> tuple[MotionState, MotionCommand | None]:
    """The single safety boundary shared by Digital Twin and physical execution."""
    if not allow_motion:
        planner.emergency_stop()
        return planner.update(desired, dt_seconds, slow=returning_to_neutral), None
    planner.reset_stop()
    motion = planner.update(desired, dt_seconds, slow=returning_to_neutral)
    command = MotionCommand(
        timestamp,
        motion.actual_pose.pan_deg,
        motion.actual_pose.tilt_deg,
    )
    actuator.set_pose(command, dt_seconds)
    return motion, command
