from __future__ import annotations

import logging

from vale.hardware.base import HeadController
from vale.motion.models import HeadPose


class SimulatedHeadController(HeadController):
    def __init__(self) -> None:
        self._logger = logging.getLogger(__name__)
        self._connected = False
        self.last_pose: HeadPose | None = None

    def connect(self) -> None:
        self._connected = True
        self._logger.info("Simulated head controller connected")

    def send_pose(self, pose: HeadPose) -> None:
        if not self._connected:
            raise RuntimeError("Simulated controller is not connected")
        self.last_pose = pose
        self._logger.debug("SIM POSE pan=%.2f tilt=%.2f", pose.pan_deg, pose.tilt_deg)

    def emergency_stop(self) -> None:
        self._logger.warning("SIM emergency stop")

    def close(self) -> None:
        self._connected = False
