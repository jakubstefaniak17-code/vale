from __future__ import annotations

from dataclasses import dataclass

from vale.common.config import MotionConfig
from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionState,
)


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


@dataclass(slots=True)
class _Axis:
    position: float
    velocity: float = 0.0
    acceleration: float = 0.0


class MotionPlanner:
    """Produces a safe simulated/physical trajectory from a desired pose."""

    def __init__(self, config: MotionConfig) -> None:
        self.config = config
        self._pan = _Axis(config.pan.neutral_deg)
        self._tilt = _Axis(config.tilt.neutral_deg)
        self._stopped = False

    @property
    def actual_pose(self) -> HeadPose:
        return HeadPose(self._pan.position, self._tilt.position)

    def emergency_stop(self) -> None:
        self._stopped = True
        for axis in (self._pan, self._tilt):
            axis.velocity = 0.0
            axis.acceleration = 0.0

    def reset_stop(self) -> None:
        self._stopped = False

    def update(self, desired: HeadPose, dt_seconds: float, slow: bool = False) -> MotionState:
        dt = clamp(dt_seconds, 0.001, 0.1)
        desired = HeadPose(
            clamp(desired.pan_deg, self.config.pan.minimum_deg, self.config.pan.maximum_deg),
            clamp(desired.tilt_deg, self.config.tilt.minimum_deg, self.config.tilt.maximum_deg),
        )
        if not self._stopped:
            speed = (
                self.config.neutral_return_speed_deg_per_second
                if slow
                else self.config.maximum_speed_deg_per_second
            )
            self._step(
                self._pan,
                desired.pan_deg,
                dt,
                speed,
                self.config.pan.minimum_deg,
                self.config.pan.maximum_deg,
            )
            self._step(
                self._tilt,
                desired.tilt_deg,
                dt,
                speed,
                self.config.tilt.minimum_deg,
                self.config.tilt.maximum_deg,
            )
        return MotionState(
            desired,
            self.actual_pose,
            HeadVelocity(self._pan.velocity, self._tilt.velocity),
            HeadAcceleration(self._pan.acceleration, self._tilt.acceleration),
            abs(self._pan.velocity) > 0.01 or abs(self._tilt.velocity) > 0.01,
        )

    def _step(
        self,
        axis: _Axis,
        target: float,
        dt: float,
        speed_limit: float,
        minimum: float,
        maximum: float,
    ) -> None:
        previous_velocity = axis.velocity
        distance = target - axis.position
        stopping_speed = (
            2.0 * self.config.maximum_acceleration_deg_per_second2 * abs(distance)
        ) ** 0.5
        desired_velocity = clamp(
            (1.0 if distance >= 0 else -1.0) * stopping_speed,
            -speed_limit,
            speed_limit,
        )
        max_delta = self.config.maximum_acceleration_deg_per_second2 * dt
        axis.velocity += clamp(desired_velocity - axis.velocity, -max_delta, max_delta)
        next_position = axis.position + axis.velocity * dt
        crossed_target = distance == 0.0 or distance * (target - next_position) <= 0.0
        close_and_slow = (
            abs(target - next_position) < self.config.minimum_meaningful_movement_deg
            and abs(axis.velocity) <= max_delta
        )
        if crossed_target or close_and_slow:
            next_position = target
        axis.position = clamp(next_position, minimum, maximum)
        axis.acceleration = (axis.velocity - previous_velocity) / dt
