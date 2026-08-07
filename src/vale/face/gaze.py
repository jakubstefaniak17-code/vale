from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GazeState:
    x: float
    y: float


class EyeHeadCoordinator:
    """Fast eye response that recenters as the head catches up."""

    def __init__(self, enabled: bool = True, eye_gain: float = 1.35) -> None:
        self.enabled = enabled
        self.eye_gain = eye_gain
        self._x = 0.0
        self._y = 0.0

    def update(self, error_x: float, error_y: float, head_moving: bool) -> GazeState:
        if not self.enabled:
            target_x = target_y = 0.0
        else:
            compensation = 0.45 if head_moving else 1.0
            target_x = max(-1.0, min(1.0, error_x * self.eye_gain * compensation))
            target_y = max(-1.0, min(1.0, error_y * self.eye_gain * compensation))
        self._x += 0.42 * (target_x - self._x)
        self._y += 0.42 * (target_y - self._y)
        return GazeState(self._x, self._y)
