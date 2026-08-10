from __future__ import annotations

from dataclasses import dataclass

from vale.conversation.nonverbal import HeadGestureIntent
from vale.motion.models import HeadPose


@dataclass(frozen=True, slots=True)
class GestureKeyframe:
    duration_seconds: float
    pan_offset_deg: float
    tilt_offset_deg: float


@dataclass(frozen=True, slots=True)
class GestureSpec:
    maximum_amplitude_deg: float
    maximum_frequency_hz: float
    cooldown_seconds: float
    interruptible: bool
    priority: int
    minimum_reaction_strength: float
    allowed_robot_states: tuple[str, ...] = ("IDLE", "LISTENING", "THINKING", "SPEAKING")


_GESTURES: dict[HeadGestureIntent, tuple[GestureKeyframe, ...]] = {
    HeadGestureIntent.NONE: (),
    HeadGestureIntent.NOD_MICRO: (
        GestureKeyframe(0.12, 0.0, 1.2),
        GestureKeyframe(0.14, 0.0, -0.5),
        GestureKeyframe(0.12, 0.0, 0.0),
    ),
    HeadGestureIntent.NOD_SMALL: (
        GestureKeyframe(0.16, 0.0, 2.4),
        GestureKeyframe(0.18, 0.0, -1.2),
        GestureKeyframe(0.16, 0.0, 0.0),
    ),
    HeadGestureIntent.NOD_MEDIUM: (
        GestureKeyframe(0.18, 0.0, 3.2),
        GestureKeyframe(0.20, 0.0, -1.6),
        GestureKeyframe(0.18, 0.0, 0.0),
    ),
    HeadGestureIntent.SHAKE_MICRO: (
        GestureKeyframe(0.12, -1.0, 0.0),
        GestureKeyframe(0.14, 1.0, 0.0),
        GestureKeyframe(0.12, 0.0, 0.0),
    ),
    HeadGestureIntent.SHAKE_SMALL: (
        GestureKeyframe(0.15, -2.2, 0.0),
        GestureKeyframe(0.18, 2.2, 0.0),
        GestureKeyframe(0.16, 0.0, 0.0),
    ),
    HeadGestureIntent.THINK_LEFT: (
        GestureKeyframe(0.35, -1.5, -0.8),
        GestureKeyframe(0.30, -0.8, -0.4),
        GestureKeyframe(0.20, 0.0, 0.0),
    ),
    HeadGestureIntent.THINK_RIGHT: (
        GestureKeyframe(0.35, 1.5, -0.8),
        GestureKeyframe(0.30, 0.8, -0.4),
        GestureKeyframe(0.20, 0.0, 0.0),
    ),
    HeadGestureIntent.THINK_UP: (
        GestureKeyframe(0.30, 0.7, -1.2),
        GestureKeyframe(0.28, 0.3, -0.6),
        GestureKeyframe(0.18, 0.0, 0.0),
    ),
    HeadGestureIntent.THINK_DOWN: (
        GestureKeyframe(0.30, -0.7, 1.0),
        GestureKeyframe(0.28, -0.3, 0.5),
        GestureKeyframe(0.18, 0.0, 0.0),
    ),
    HeadGestureIntent.THINK_SIDE_GLANCE: (
        GestureKeyframe(0.30, 1.2, -0.4),
        GestureKeyframe(0.28, 0.5, -0.2),
        GestureKeyframe(0.18, 0.0, 0.0),
    ),
    HeadGestureIntent.CURIOUS_FORWARD: (
        GestureKeyframe(0.25, 0.0, -1.5),
        GestureKeyframe(0.30, 0.0, -0.8),
        GestureKeyframe(0.18, 0.0, 0.0),
    ),
    HeadGestureIntent.ACKNOWLEDGE: (
        GestureKeyframe(0.13, 0.0, 1.4),
        GestureKeyframe(0.15, 0.0, 0.0),
    ),
    HeadGestureIntent.REFOCUS: (
        GestureKeyframe(0.20, 0.0, 0.8),
        GestureKeyframe(0.20, 0.0, 0.0),
    ),
    HeadGestureIntent.SURPRISE_RECOIL: (
        GestureKeyframe(0.16, 0.0, 1.8),
        GestureKeyframe(0.30, 0.0, 0.0),
    ),
    HeadGestureIntent.LISTENING_MICRO_NOD: (
        GestureKeyframe(0.12, 0.0, 0.9),
        GestureKeyframe(0.13, 0.0, 0.0),
    ),
}

_GESTURE_SPECS: dict[HeadGestureIntent, GestureSpec] = {
    intent: GestureSpec(
        maximum_amplitude_deg=max(
            (max(abs(frame.pan_offset_deg), abs(frame.tilt_offset_deg)) for frame in frames),
            default=0.0,
        ),
        maximum_frequency_hz=1.0,
        cooldown_seconds=1.2,
        interruptible=True,
        priority=20 if intent is not HeadGestureIntent.NONE else 0,
        minimum_reaction_strength=0.12,
    )
    for intent, frames in _GESTURES.items()
}


def gesture_spec(intent: HeadGestureIntent) -> GestureSpec:
    return _GESTURE_SPECS[intent]


class HeadGestureController:
    """Produces only desired poses; MotionPlanner remains the sole MotionCommand source."""

    def __init__(self) -> None:
        self.intent = HeadGestureIntent.NONE
        self._base = HeadPose(90.0, 90.0)
        self._started_at: float | None = None
        self._cancelled = False

    @property
    def active(self) -> bool:
        return self._started_at is not None and not self._cancelled

    def start(self, intent: HeadGestureIntent, base: HeadPose, timestamp: float) -> bool:
        if intent is HeadGestureIntent.NONE:
            return False
        self.intent = intent
        self._base = base
        self._started_at = timestamp
        self._cancelled = False
        return True

    def cancel(self) -> None:
        self._cancelled = True
        self._started_at = None
        self.intent = HeadGestureIntent.NONE

    def pose(
        self,
        timestamp: float,
        attention_interrupt: bool = False,
        estop: bool = False,
    ) -> HeadPose | None:
        if attention_interrupt or estop:
            self.cancel()
            return None
        if self._started_at is None or self._cancelled:
            return None
        elapsed = timestamp - self._started_at
        for keyframe in _GESTURES[self.intent]:
            if elapsed <= keyframe.duration_seconds:
                return HeadPose(
                    self._base.pan_deg + keyframe.pan_offset_deg,
                    self._base.tilt_deg + keyframe.tilt_offset_deg,
                )
            elapsed -= keyframe.duration_seconds
        self.cancel()
        return self._base
