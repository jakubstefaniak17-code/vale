from __future__ import annotations

from typing import Protocol

from vale.motion.models import MotionCommand, MotionState


class Actuator(Protocol):
    def connect(self) -> None: ...

    def set_pose(self, command: MotionCommand, dt_seconds: float) -> MotionState: ...

    def stop(self) -> None: ...

    def health(self) -> dict[str, object]: ...

    def close(self) -> None: ...
