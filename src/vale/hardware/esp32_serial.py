from __future__ import annotations

from vale.common.config import MotionConfig, SerialConfig
from vale.hardware.serial_servo import SerialHeadController
from vale.motion.models import (
    HeadAcceleration,
    HeadVelocity,
    MotionCommand,
    MotionState,
)


class SerialESP32Actuator:
    """Hardware adapter using the same command contract as the simulator.

    Physical feedback is not available in V0, so actual pose mirrors the last safe
    command. Closed-loop feedback is deliberately deferred until hardware exists.
    """

    def __init__(self, serial: SerialConfig, motion: MotionConfig) -> None:
        self._controller = SerialHeadController(serial)
        self._motion = motion
        self._connected = False

    def connect(self) -> None:
        self._controller.connect()
        self._connected = True

    def set_pose(self, command: MotionCommand, dt_seconds: float) -> MotionState:
        del dt_seconds
        if command.emergency_stop:
            self.stop()
        else:
            self._controller.send_pose(command.pose)
        return MotionState(
            command.pose,
            command.pose,
            HeadVelocity(),
            HeadAcceleration(),
            False,
        )

    def stop(self) -> None:
        self._controller.emergency_stop()

    def health(self) -> dict[str, object]:
        return {"connected": self._connected, "mode": "esp32-serial"}

    def close(self) -> None:
        self._controller.close()
        self._connected = False
