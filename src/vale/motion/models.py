from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class TrackingMode(StrEnum):
    RAW = "RAW"
    VALE = "VALE"


@dataclass(frozen=True, slots=True)
class FaceObservation:
    center_x_normalized: float
    center_y_normalized: float
    confidence: float = 1.0
    face_size_normalized: float = 0.0
    timestamp: float = 0.0


@dataclass(frozen=True, slots=True)
class HeadPose:
    pan_deg: float
    tilt_deg: float


@dataclass(frozen=True, slots=True)
class HeadVelocity:
    pan_deg_s: float = 0.0
    tilt_deg_s: float = 0.0


@dataclass(frozen=True, slots=True)
class HeadAcceleration:
    pan_deg_s2: float = 0.0
    tilt_deg_s2: float = 0.0


@dataclass(frozen=True, slots=True)
class MotionCommand:
    timestamp: float
    pan_deg: float
    tilt_deg: float
    emergency_stop: bool = False

    @property
    def pose(self) -> HeadPose:
        return HeadPose(self.pan_deg, self.tilt_deg)


@dataclass(frozen=True, slots=True)
class MotionState:
    desired_pose: HeadPose
    actual_pose: HeadPose
    velocity: HeadVelocity
    acceleration: HeadAcceleration
    moving: bool

    @property
    def commanded_pose(self) -> HeadPose:
        return self.desired_pose

    @property
    def estimated_pose(self) -> HeadPose:
        """Estimated pose only; hobby servos do not provide position feedback."""
        return self.actual_pose


@dataclass(frozen=True, slots=True)
class TrackingOutput:
    pose: HeadPose
    normalized_error_x: float
    normalized_error_y: float
    target_visible: bool
