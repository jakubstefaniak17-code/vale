from __future__ import annotations

import json
import logging
import time
from threading import RLock
from typing import Any

from vale.common.config import SerialConfig
from vale.hardware.base import HeadController
from vale.motion.models import HeadPose


class SerialHeadController(HeadController):
    def __init__(self, config: SerialConfig) -> None:
        self._config = config
        self._serial: Any | None = None
        self._last_sent_at = 0.0
        self._lock = RLock()
        self._logger = logging.getLogger(__name__)

    def connect(self) -> None:
        try:
            import serial
        except ModuleNotFoundError as exc:
            raise RuntimeError(
                "Hardware mode requires pyserial. Install project dependencies first."
            ) from exc

        self._serial = serial.Serial(
            port=self._config.port,
            baudrate=self._config.baudrate,
            timeout=self._config.timeout_seconds,
            write_timeout=self._config.timeout_seconds,
        )
        time.sleep(1.5)
        self._serial.reset_input_buffer()
        self._logger.info("Connected to ESP32 on %s", self._config.port)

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
                "pan": round(pose.pan_deg, 2),
                "tilt": round(pose.tilt_deg, 2),
            }
            self._serial.write((json.dumps(payload) + "\n").encode("utf-8"))
            self._last_sent_at = now

    def emergency_stop(self) -> None:
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                self._serial.write(b'{"cmd":"stop"}\n')

    def close(self) -> None:
        with self._lock:
            if self._serial is not None and self._serial.is_open:
                self.emergency_stop()
                self._serial.close()
