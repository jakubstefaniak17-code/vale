from __future__ import annotations

import time
from typing import Any

from vale.common.config import MotionConfig, SerialConfig
from vale.hardware.serial_servo import SerialHeadController
from vale.motion.models import (
    HeadAcceleration,
    HeadPose,
    HeadVelocity,
    MotionCommand,
    MotionState,
)


class SerialESP32Actuator:
    """Fail-closed ESP32 actuator for the canonical VALE motion pipeline.

    The actuator receives an already planned MotionCommand. It never performs
    perception, attention selection or motion planning and never claims physical
    position feedback that hobby servos cannot provide.
    """

    def __init__(
        self,
        serial: SerialConfig,
        motion: MotionConfig,
        controller: SerialHeadController | None = None,
        clock: Any = time.monotonic,
    ) -> None:
        self._controller = controller or SerialHeadController(serial)
        self._serial = serial
        self._motion = motion
        self._clock = clock
        self._connected = False
        self._compatible = False
        self._motion_enabled = False
        self._estop_latched = False
        self._last_heartbeat_at = 0.0
        self._last_reconnect_attempt_at = float("-inf")
        self._last_error: str | None = None
        self._firmware = "unknown"
        self._watchdog_ms = 0
        self._estimated_pose = HeadPose(motion.pan.neutral_deg, motion.tilt.neutral_deg)
        self.last_command: MotionCommand | None = None

    def connect(self) -> None:
        self._controller.connect()
        self._connected = True
        self._motion_enabled = False
        self._last_error = None
        self._apply_status(self._controller.disable_motion())
        self._motion_enabled = False
        self._validate_preflight()

    def _apply_status(self, status: dict[str, Any]) -> None:
        self._compatible = int(status.get("protocol", 0)) == self._serial.protocol_version
        self._firmware = str(status.get("firmware", "unknown"))
        self._watchdog_ms = int(status.get("watchdog_ms", 0))
        self._estop_latched = bool(status.get("estop_latched", self._estop_latched))
        self._motion_enabled = bool(status.get("motion_enabled", self._motion_enabled))

    def _validate_preflight(self) -> None:
        if not self._compatible:
            raise RuntimeError("ESP32 FIRMWARE INCOMPATIBLE")
        if self._watchdog_ms <= 0 or self._watchdog_ms > 1000:
            raise RuntimeError("ESP32 WATCHDOG NOT READY")

    def preflight(self) -> dict[str, object]:
        if not self._connected:
            raise RuntimeError("ESP32 NOT CONNECTED")
        self._apply_status(self._controller.status())
        self._validate_preflight()
        return self.health()

    def set_pose(self, command: MotionCommand, dt_seconds: float) -> MotionState:
        del dt_seconds
        if command.emergency_stop:
            self.stop()
            return self._stationary(command.pose)
        if not self._connected:
            return self._stationary(command.pose)
        if self._estop_latched or not self._motion_enabled:
            return self._stationary(command.pose)
        try:
            self._controller.send_pose(command.pose)
        except RuntimeError as exc:
            self._communication_failed(exc)
            return self._stationary(command.pose)
        self.last_command = command
        moving = command.pose != self._estimated_pose
        self._estimated_pose = command.pose
        return MotionState(
            command.pose,
            self._estimated_pose,
            HeadVelocity(),
            HeadAcceleration(),
            moving,
        )

    def _stationary(self, desired: HeadPose) -> MotionState:
        return MotionState(
            desired,
            self._estimated_pose,
            HeadVelocity(),
            HeadAcceleration(),
            False,
        )

    def stop(self) -> None:
        self._estop_latched = True
        self._motion_enabled = False
        if self._connected:
            try:
                self._controller.emergency_stop()
            except RuntimeError as exc:
                self._communication_failed(exc)

    def reset_estop(self) -> None:
        if not self._connected:
            raise RuntimeError("ESP32 NOT CONNECTED")
        self._apply_status(self._controller.reset_estop() or self._controller.status())
        self._estop_latched = False
        self._motion_enabled = False

    def enable_motion(self) -> None:
        if not self._connected:
            raise RuntimeError("ESP32 NOT CONNECTED")
        if self._estop_latched:
            raise RuntimeError("E_STOP_LATCHED")
        self._apply_status(self._controller.enable_motion() or self._controller.status())
        self._motion_enabled = True

    def disable_motion(self) -> None:
        self._motion_enabled = False
        if self._connected:
            try:
                self._apply_status(self._controller.disable_motion() or self._controller.status())
            except RuntimeError as exc:
                self._communication_failed(exc)

    def poll(self, timestamp: float) -> None:
        if not self._connected:
            reconnect_due = (
                timestamp - self._last_reconnect_attempt_at
                >= self._serial.reconnect_interval_seconds
            )
            if reconnect_due:
                self._last_reconnect_attempt_at = timestamp
                try:
                    self.connect()
                except RuntimeError as exc:
                    self._last_error = str(exc)
            return
        if timestamp - self._last_heartbeat_at < self._serial.heartbeat_interval_seconds:
            return
        self._last_heartbeat_at = timestamp
        try:
            self._apply_status(self._controller.heartbeat())
        except RuntimeError as exc:
            self._communication_failed(exc)

    def _communication_failed(self, exc: RuntimeError) -> None:
        self._connected = False
        self._motion_enabled = False
        self._last_error = str(exc)
        self._controller.disconnect_transport()

    def health(self) -> dict[str, object]:
        return {
            "connected": self._connected,
            "compatible": self._compatible,
            "mode": "serial_esp32",
            "port": self._serial.port,
            "firmware": self._firmware,
            "watchdog_ms": self._watchdog_ms,
            "motion_enabled": self._motion_enabled,
            "estop_latched": self._estop_latched,
            "feedback": "estimated",
            "last_error": self._last_error,
        }

    def close(self) -> None:
        self.stop()
        self._controller.close()
        self._connected = False
        self._motion_enabled = False
