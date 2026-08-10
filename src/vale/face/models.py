from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class FacePriority(IntEnum):
    IDLE = 10
    NONVERBAL_REACTION = 20
    SPEAKING = 30
    THINKING = 40
    LISTENING = 50
    ERROR = 90
    PRIVACY = 100


@dataclass(frozen=True, slots=True)
class FaceIntent:
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    eye_openness: float = 1.0
    eye_squint: float = 0.0
    left_brow: float = 0.0
    right_brow: float = 0.0
    strength: float = 0.0
    priority: FacePriority = FacePriority.IDLE
    source: str = "idle"
    expires_at: float = float("inf")

    @classmethod
    def privacy(cls) -> FaceIntent:
        return cls(
            eye_openness=0.18,
            eye_squint=0.0,
            priority=FacePriority.PRIVACY,
            source="privacy",
        )

    def normalized(self) -> FaceIntent:
        def clamp(value: float, minimum: float, maximum: float) -> float:
            return max(minimum, min(maximum, value))

        return FaceIntent(
            clamp(self.gaze_x, -1.0, 1.0),
            clamp(self.gaze_y, -1.0, 1.0),
            clamp(self.eye_openness, 0.05, 1.25),
            clamp(self.eye_squint, 0.0, 1.0),
            clamp(self.left_brow, -1.0, 1.0),
            clamp(self.right_brow, -1.0, 1.0),
            clamp(self.strength, 0.0, 1.0),
            self.priority,
            self.source,
            self.expires_at,
        )
