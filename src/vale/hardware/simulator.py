from __future__ import annotations

from vale.common.config import MotionConfig
from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionCommand,
    MotionState,
)


class SimulatorActuator:
    def __init__(self, config: MotionConfig) -> None:
        self._config = config
        self._connected = False
        self._estop_latched = False
        self._motion_enabled = False
        self._estimated_pose = HeadPose(config.pan.neutral_deg, config.tilt.neutral_deg)
        self.last_command: MotionCommand | None = None

    def connect(self) -> None:
        self._connected = True
        self._motion_enabled = True

    def set_pose(self, command: MotionCommand, dt_seconds: float) -> MotionState:
        if not self._connected:
            raise RuntimeError("Simulator actuator is not connected")
        if command.emergency_stop:
            self.stop()
        if self._estop_latched or not self._motion_enabled:
            return self._state(self._estimated_pose, False)
        self.last_command = command
        moving = command.pose != self._estimated_pose
        self._estimated_pose = command.pose
        return self._state(command.pose, moving)

    def _state(self, desired: HeadPose, moving: bool) -> MotionState:
        return MotionState(
            desired,
            self._estimated_pose,
            HeadVelocity(),
            HeadAcceleration(),
            moving,
        )

    def stop(self) -> None:
        self._estop_latched = True
        self._motion_enabled = False

    def reset_estop(self) -> None:
        self._estop_latched = False
        self._motion_enabled = False

    def enable_motion(self) -> None:
        if self._estop_latched:
            raise RuntimeError("E_STOP_LATCHED")
        if not self._connected:
            raise RuntimeError("Simulator actuator is not connected")
        self._motion_enabled = True

    def disable_motion(self) -> None:
        self._motion_enabled = False

    def resume(self) -> None:
        """Deprecated compatibility alias; reset never enables motion implicitly."""
        self.reset_estop()

    def poll(self, timestamp: float) -> None:
        del timestamp

    def health(self) -> dict[str, object]:
        return {
            "connected": self._connected,
            "mode": "simulation",
            "motion_enabled": self._motion_enabled,
            "estop_latched": self._estop_latched,
            "feedback": "estimated",
        }

    def close(self) -> None:
        self.stop()
        self._connected = False
