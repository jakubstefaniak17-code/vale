from __future__ import annotations

from vale.common.config import MotionConfig
from vale.motion.models import FaceObservation, HeadPose, TrackingMode
from vale.motion.planner import clamp


class HeadTrackingController:
    """Maps normalized image observations to desired pan/tilt pose."""

    def __init__(self, config: MotionConfig) -> None:
        self.config = config
        self.desired_pose = HeadPose(config.pan.neutral_deg, config.tilt.neutral_deg)
        self._filtered_x = 0.0
        self._filtered_y = 0.0

    def update(
        self,
        observation: FaceObservation | None,
        should_move_head: bool,
        mode: TrackingMode,
    ) -> tuple[HeadPose, float, float]:
        if observation is None:
            return self.desired_pose, 0.0, 0.0
        alpha = 1.0 if mode is TrackingMode.RAW else self.config.smoothing_alpha
        self._filtered_x += alpha * (observation.center_x_normalized - self._filtered_x)
        self._filtered_y += alpha * (observation.center_y_normalized - self._filtered_y)
        error_x = self._filtered_x
        error_y = self._filtered_y
        if not should_move_head:
            return self.desired_pose, error_x, error_y

        dz_x = 0.0 if mode is TrackingMode.RAW else self.config.dead_zone_x
        dz_y = 0.0 if mode is TrackingMode.RAW else self.config.dead_zone_y
        move_x = self._outside_deadzone(error_x, dz_x)
        move_y = self._outside_deadzone(error_y, dz_y)
        pan_direction = -1.0 if self.config.pan.invert else 1.0
        tilt_direction = -1.0 if self.config.tilt.invert else 1.0
        self.desired_pose = HeadPose(
            clamp(
                self.desired_pose.pan_deg
                + pan_direction * move_x * self.config.pan.proportional_gain,
                self.config.pan.minimum_deg,
                self.config.pan.maximum_deg,
            ),
            clamp(
                self.desired_pose.tilt_deg
                + tilt_direction * move_y * self.config.tilt.proportional_gain,
                self.config.tilt.minimum_deg,
                self.config.tilt.maximum_deg,
            ),
        )
        return self.desired_pose, error_x, error_y

    def neutral(self) -> HeadPose:
        self.desired_pose = HeadPose(
            self.config.pan.neutral_deg,
            self.config.tilt.neutral_deg,
        )
        return self.desired_pose

    @staticmethod
    def _outside_deadzone(value: float, threshold: float) -> float:
        if abs(value) <= threshold:
            return 0.0
        return (1.0 if value > 0 else -1.0) * (abs(value) - threshold)
