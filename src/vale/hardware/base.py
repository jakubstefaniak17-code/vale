from __future__ import annotations

from abc import ABC, abstractmethod

from vale.motion.models import HeadPose


class HeadController(ABC):
    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def send_pose(self, pose: HeadPose) -> None: ...

    @abstractmethod
    def emergency_stop(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...
