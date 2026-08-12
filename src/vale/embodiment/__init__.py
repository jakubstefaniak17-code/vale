"""Unified physical embodiment model used by simulation and future hardware."""

from vale.embodiment.expression import ExpressionPlan, ExpressionPlanner, FaceActionUnits
from vale.embodiment.geometry import ArmGeometry, DisplayHardwareProfile
from vale.embodiment.motion import (
    MotionEngine,
    MotionLayer,
    MotionState,
    MotionStyleProfile,
    MotionTrajectory,
    TargetPose,
)

__all__ = [
    "ArmGeometry",
    "DisplayHardwareProfile",
    "ExpressionPlan",
    "ExpressionPlanner",
    "FaceActionUnits",
    "MotionEngine",
    "MotionLayer",
    "MotionState",
    "MotionStyleProfile",
    "MotionTrajectory",
    "TargetPose",
]
