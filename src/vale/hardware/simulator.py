from __future__ import annotations

from vale.common.config import MotionConfig
from vale.motion.models import MotionCommand, MotionState
from vale.motion.planner import MotionPlanner


class SimulatorActuator:
    def __init__(self, config: MotionConfig) -> None:
        self.planner = MotionPlanner(config)
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def set_pose(self, command: MotionCommand, dt_seconds: float) -> MotionState:
        if not self._connected:
            raise RuntimeError("Simulator actuator is not connected")
        if command.emergency_stop:
            self.planner.emergency_stop()
        return self.planner.update(command.pose, dt_seconds)

    def stop(self) -> None:
        self.planner.emergency_stop()

    def resume(self) -> None:
        self.planner.reset_stop()

    def health(self) -> dict[str, object]:
        return {"connected": self._connected, "mode": "simulation"}

    def close(self) -> None:
        self.stop()
        self._connected = False
