from __future__ import annotations

import contextlib
import json
import logging
import time
from collections.abc import Callable
from threading import RLock
from typing import Any

from vale.common.config import SerialConfig
from vale.hardware.base import HeadController
from vale.motion.models import HeadPose


class SerialHeadController(HeadController):
    def __init__(
        self,
        config: SerialConfig,
        serial_factory: Callable[..., Any] | None = None,
    ) -> None:
        self._config = config
        self._serial: Any | None = None
        self._last_sent_at = 0.0
        self._lock = RLock()
        self._logger = logging.getLogger(__name__)
        self._serial_factory = serial_factory
        self._sequence = 0
        self._status: dict[str, Any] = {}

    def connect(self) -> None:
        self.disconnect_transport()
        factory = self._serial_factory
        if factory is None:
            try:
                import serial
            except ModuleNotFoundError as exc:
                raise RuntimeError(
                    "Hardware mode requires pyserial. Install project dependencies first."
                ) from exc
            factory = serial.Serial

        self._serial = factory(
            port=self._config.port,
            baudrate=self._config.baudrate,
            timeout=self._config.timeout_seconds,
            write_timeout=self._config.timeout_seconds,
        )
        time.sleep(min(1.5, self._config.connect_timeout_seconds))
        self._serial.reset_input_buffer()
        reply = self._exchange({"cmd": "hello", "protocol": self._config.protocol_version})
        protocol = int(reply.get("protocol", 0))
        if protocol != self._config.protocol_version:
            self._serial.close()
            self._serial = None
            raise RuntimeError(
                f"ESP32 firmware protocol {protocol} is incompatible; "
                f"expected {self._config.protocol_version}"
            )
        self._status = reply
        self._logger.info("Connected to ESP32 on %s", self._config.port)

    def disconnect_transport(self) -> None:
        """Close the transport without sending another command after a link failure."""
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                self._serial.close()
            self._serial = None

    def _exchange(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self._serial is None or not self._serial.is_open:
            raise RuntimeError("Serial controller is not connected")
        self._serial.write((json.dumps(payload) + "\n").encode("utf-8"))
        raw = self._serial.readline()
        if not raw:
            raise RuntimeError("ESP32 did not acknowledge the command")
        try:
            decoded = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise RuntimeError("ESP32 returned an invalid response") from exc
        if not isinstance(decoded, dict):
            raise RuntimeError("ESP32 returned a non-object response")
        reply: dict[str, Any] = decoded
        if not reply.get("ok", False):
            raise RuntimeError(f"ESP32 rejected command: {reply.get('error', 'unknown')}")
        self._status = reply
        return reply

    def _next_sequence(self) -> int:
        self._sequence += 1
        return self._sequence

    def send_pose(self, pose: HeadPose) -> None:
        with self._lock:
            if self._serial is None or not self._serial.is_open:
                raise RuntimeError("Serial controller is not connected")
            now = time.monotonic()
            minimum_interval = 1.0 / self._config.command_rate_hz
            if now - self._last_sent_at < minimum_interval:
                return
            payload = {
                "cmd": "pose",
                "seq": self._next_sequence(),
                "pan": round(pose.pan_deg, 2),
                "tilt": round(pose.tilt_deg, 2),
            }
            self._exchange(payload)
            self._last_sent_at = now

    def emergency_stop(self) -> None:
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                self._exchange({"cmd": "estop", "seq": self._next_sequence()})

    def reset_estop(self) -> dict[str, Any]:
        with self._lock:
            return self._exchange({"cmd": "reset_estop", "seq": self._next_sequence()})

    def enable_motion(self) -> dict[str, Any]:
        with self._lock:
            return self._exchange({"cmd": "enable", "seq": self._next_sequence()})

    def disable_motion(self) -> dict[str, Any]:
        with self._lock:
            return self._exchange({"cmd": "disable", "seq": self._next_sequence()})

    def heartbeat(self) -> dict[str, Any]:
        with self._lock:
            return self._exchange({"cmd": "heartbeat", "seq": self._next_sequence()})

    def status(self) -> dict[str, Any]:
        with self._lock:
            return self._exchange({"cmd": "status", "seq": self._next_sequence()})

    def close(self) -> None:
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                with contextlib.suppress(RuntimeError):
                    self.emergency_stop()
                self._serial.close()
            self._serial = None
