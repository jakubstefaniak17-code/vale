from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FaceObservation:
    center_x_normalized: float
    center_y_normalized: float
    confidence: float = 1.0


@dataclass(frozen=True, slots=True)
class HeadPose:
    pan_deg: float
    tilt_deg: float


@dataclass(frozen=True, slots=True)
class TrackingOutput:
    pose: HeadPose
    normalized_error_x: float
    normalized_error_y: float
    target_visible: bool
