from __future__ import annotations

from dataclasses import dataclass

from vale.common.config import AxisConfig, MotionConfig
from vale.motion.models import FaceObservation, HeadPose, TrackingOutput


@dataclass(slots=True)
class _AxisState:
    angle_deg: float
    velocity_deg_per_second: float = 0.0


def _clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def _dead_zone(value: float, threshold: float) -> float:
    if abs(value) <= threshold:
        return 0.0
    sign = 1.0 if value > 0 else -1.0
    return sign * (abs(value) - threshold) / (1.0 - threshold)


class FaceTracker:
    """Converts face position into safe, smooth pan/tilt setpoints.

    Coordinates use -1..1, with zero at frame center. Positive x means the face is
    right of center; positive y means it is below center.
    """

    def __init__(self, config: MotionConfig) -> None:
        self._config = config
        self._pan = _AxisState(config.pan.neutral_deg)
        self._tilt = _AxisState(config.tilt.neutral_deg)
        self._last_target_seen_at: float | None = None
        self._filtered_error_x = 0.0
        self._filtered_error_y = 0.0

    @property
    def pose(self) -> HeadPose:
        return HeadPose(self._pan.angle_deg, self._tilt.angle_deg)

    def update(
        self,
        observation: FaceObservation | None,
        now_seconds: float,
        dt_seconds: float,
    ) -> TrackingOutput:
        dt = _clamp(dt_seconds, 0.001, 0.25)
        target_visible = observation is not None

        if observation is not None:
            self._last_target_seen_at = now_seconds
            raw_x = _clamp(observation.center_x_normalized, -1.0, 1.0)
            raw_y = _clamp(observation.center_y_normalized, -1.0, 1.0)
            alpha = self._config.smoothing_alpha
            self._filtered_error_x += alpha * (raw_x - self._filtered_error_x)
            self._filtered_error_y += alpha * (raw_y - self._filtered_error_y)
            error_x = _dead_zone(self._filtered_error_x, self._config.dead_zone_x)
            error_y = _dead_zone(self._filtered_error_y, self._config.dead_zone_y)
            pan_target = self._target_from_error(self._pan.angle_deg, error_x, self._config.pan)
            tilt_target = self._target_from_error(
                self._tilt.angle_deg, error_y, self._config.tilt
            )
        else:
            error_x = 0.0
            error_y = 0.0
            absence = (
                float("inf")
                if self._last_target_seen_at is None
                else now_seconds - self._last_target_seen_at
            )
            return_threshold = max(
                self._config.lost_target_hold_seconds,
                self._config.neutral_return_delay_seconds,
            )
            if absence < return_threshold:
                pan_target = self._pan.angle_deg
                tilt_target = self._tilt.angle_deg
            else:
                pan_target = self._config.pan.neutral_deg
                tilt_target = self._config.tilt.neutral_deg

        speed_limit = (
            self._config.maximum_speed_deg_per_second
            if target_visible
            else self._config.neutral_return_speed_deg_per_second
        )
        self._step_axis(self._pan, pan_target, self._config.pan, dt, speed_limit)
        self._step_axis(self._tilt, tilt_target, self._config.tilt, dt, speed_limit)
        return TrackingOutput(self.pose, error_x, error_y, target_visible)

    @staticmethod
    def _target_from_error(current: float, error: float, axis: AxisConfig) -> float:
        direction = -1.0 if axis.invert else 1.0
        target = current + direction * error * axis.proportional_gain
        return _clamp(target, axis.minimum_deg, axis.maximum_deg)

    def _step_axis(
        self,
        state: _AxisState,
        target_deg: float,
        axis: AxisConfig,
        dt: float,
        speed_limit: float,
    ) -> None:
        desired_velocity = (target_deg - state.angle_deg) / dt
        desired_velocity = _clamp(desired_velocity, -speed_limit, speed_limit)

        max_velocity_change = self._config.maximum_acceleration_deg_per_second2 * dt
        velocity_delta = _clamp(
            desired_velocity - state.velocity_deg_per_second,
            -max_velocity_change,
            max_velocity_change,
        )
        state.velocity_deg_per_second += velocity_delta

        next_angle = state.angle_deg + state.velocity_deg_per_second * dt
        if (target_deg - state.angle_deg) * (target_deg - next_angle) <= 0:
            next_angle = target_deg
            state.velocity_deg_per_second = 0.0
        state.angle_deg = _clamp(next_angle, axis.minimum_deg, axis.maximum_deg)
