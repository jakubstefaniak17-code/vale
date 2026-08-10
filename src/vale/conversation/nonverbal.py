from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from vale.conversation.models import GazeIntent, SemanticReaction
from vale.face.models import FaceIntent, FacePriority


class ConversationPhase(StrEnum):
    PRE_RESPONSE = "PRE_RESPONSE"
    SPEAKING = "SPEAKING"
    POST_RESPONSE = "POST_RESPONSE"


class HeadGestureIntent(StrEnum):
    NONE = "NONE"
    NOD_MICRO = "NOD_MICRO"
    NOD_SMALL = "NOD_SMALL"
    NOD_MEDIUM = "NOD_MEDIUM"
    SHAKE_MICRO = "SHAKE_MICRO"
    SHAKE_SMALL = "SHAKE_SMALL"
    THINK_UP = "THINK_UP"
    THINK_DOWN = "THINK_DOWN"
    THINK_SIDE_GLANCE = "THINK_SIDE_GLANCE"
    THINK_LEFT = "THINK_LEFT"
    THINK_RIGHT = "THINK_RIGHT"
    CURIOUS_FORWARD = "CURIOUS_FORWARD"
    ACKNOWLEDGE = "ACKNOWLEDGE"
    REFOCUS = "REFOCUS"
    SURPRISE_RECOIL = "SURPRISE_RECOIL"
    LISTENING_MICRO_NOD = "LISTENING_MICRO_NOD"


@dataclass(frozen=True, slots=True)
class NonverbalPlan:
    semantic_intent: SemanticReaction
    face_intent: FaceIntent
    head_gesture: HeadGestureIntent
    phase: ConversationPhase
    reason: str
    budget_remaining: float
    selected_behavior: tuple[str, ...]
    head_delay_seconds: float = 0.25

    @classmethod
    def no_reaction(cls, now: float, reason: str, budget: float) -> NonverbalPlan:
        return cls(
            SemanticReaction.NO_REACTION,
            FaceIntent(expires_at=now + 0.4),
            HeadGestureIntent.NONE,
            ConversationPhase.PRE_RESPONSE,
            reason,
            budget,
            (),
        )


class NonverbalBehaviorPlanner:
    """Semantic-to-behavior policy with budget, cooldown and habituation."""

    def __init__(
        self,
        maximum_budget: float = 4.0,
        recovery_per_second: float = 0.2,
        cooldown_seconds: float = 1.2,
    ) -> None:
        self.maximum_budget = maximum_budget
        self.recovery_per_second = recovery_per_second
        self.cooldown_seconds = cooldown_seconds
        self._budget = maximum_budget
        self._last_update: float | None = None
        self._last_reaction: dict[SemanticReaction, float] = {}
        self._counts: dict[SemanticReaction, int] = {}
        self._selection_index = 0

    @property
    def budget_remaining(self) -> float:
        return self._budget

    def clear(self) -> None:
        self._budget = self.maximum_budget
        self._last_update = None
        self._last_reaction.clear()
        self._counts.clear()
        self._selection_index = 0

    def plan(
        self,
        reaction: SemanticReaction,
        strength: float,
        gaze: GazeIntent,
        now: float,
        phase: ConversationPhase = ConversationPhase.PRE_RESPONSE,
        force: bool = False,
        user_engaged: bool = True,
        robot_state: str = "IDLE",
        motion_enabled: bool = True,
    ) -> NonverbalPlan:
        self._recover(now)
        strength = max(0.0, min(1.0, strength))
        if robot_state.upper() in {"PRIVACY", "ERROR", "E_STOP", "EMERGENCY"}:
            return NonverbalPlan.no_reaction(now, "robot state blocks reaction", self._budget)
        if not user_engaged:
            strength *= 0.75
        if reaction in {SemanticReaction.NEUTRAL, SemanticReaction.NO_REACTION} or strength < 0.12:
            return NonverbalPlan.no_reaction(now, "semantic no-reaction", self._budget)
        previous = self._last_reaction.get(reaction, float("-inf"))
        if not force and now - previous < self.cooldown_seconds:
            return NonverbalPlan.no_reaction(now, "reaction cooldown", self._budget)
        repeated = self._counts.get(reaction, 0)
        cost = 0.45 + strength * 0.55 + min(0.6, repeated * 0.12)
        if not force and self._budget < cost:
            return NonverbalPlan.no_reaction(now, "reaction budget", self._budget)
        self._selection_index += 1
        if not force and self._selection_index % 5 == 0:
            return NonverbalPlan.no_reaction(now, "natural variation", self._budget)
        self._budget = max(0.0, self._budget - cost)
        self._last_reaction[reaction] = now
        self._counts[reaction] = repeated + 1
        face, head, selected = self._behavior(reaction, strength, gaze, now)
        if not motion_enabled:
            head = HeadGestureIntent.NONE
            selected = tuple(item for item in selected if item != "head_gesture")
        return NonverbalPlan(
            reaction,
            face,
            head,
            phase,
            "semantic reaction accepted",
            self._budget,
            selected,
        )

    def _recover(self, now: float) -> None:
        if self._last_update is not None:
            self._budget = min(
                self.maximum_budget,
                self._budget + max(0.0, now - self._last_update) * self.recovery_per_second,
            )
        self._last_update = now

    @staticmethod
    def _behavior(
        reaction: SemanticReaction,
        strength: float,
        gaze: GazeIntent,
        now: float,
    ) -> tuple[FaceIntent, HeadGestureIntent, tuple[str, ...]]:
        gaze_xy = {
            GazeIntent.KEEP_CURRENT: (0.0, 0.0),
            GazeIntent.LOOK_UP: (0.0, -0.45),
            GazeIntent.LOOK_DOWN: (0.0, 0.35),
            GazeIntent.LOOK_LEFT: (-0.35, 0.0),
            GazeIntent.LOOK_RIGHT: (0.35, 0.0),
            GazeIntent.NEUTRAL: (0.0, 0.0),
            GazeIntent.USER_FACE: (0.0, 0.0),
            GazeIntent.POINTED_OBJECT: (0.0, 0.0),
            GazeIntent.HELD_OBJECT: (0.0, 0.0),
            GazeIntent.GLANCE_OBJECT: (0.0, 0.0),
            GazeIntent.LOOK_AWAY: (0.28, -0.08),
            GazeIntent.OBJECT: (0.0, 0.0),
        }[gaze]
        values: dict[SemanticReaction, tuple[float, float, float, HeadGestureIntent]] = {
            SemanticReaction.ACKNOWLEDGE: (0.12, 0.12, 0.0, HeadGestureIntent.NOD_MICRO),
            SemanticReaction.AGREE: (0.18, 0.18, 0.0, HeadGestureIntent.NOD_SMALL),
            SemanticReaction.DISAGREE: (-0.08, -0.08, 0.16, HeadGestureIntent.SHAKE_SMALL),
            SemanticReaction.THINK: (0.22, -0.04, 0.18, HeadGestureIntent.THINK_RIGHT),
            SemanticReaction.SKEPTICAL: (0.42, -0.18, 0.34, HeadGestureIntent.NONE),
            SemanticReaction.CURIOUS: (0.24, 0.14, 0.08, HeadGestureIntent.CURIOUS_FORWARD),
            SemanticReaction.AMUSED: (0.12, 0.12, 0.22, HeadGestureIntent.NONE),
            SemanticReaction.SURPRISED: (0.48, 0.48, 0.0, HeadGestureIntent.SURPRISE_RECOIL),
            SemanticReaction.UNCERTAIN: (0.20, -0.04, 0.22, HeadGestureIntent.NONE),
            SemanticReaction.LISTEN: (0.06, 0.06, 0.0, HeadGestureIntent.LISTENING_MICRO_NOD),
            SemanticReaction.REFLECT: (0.16, -0.02, 0.12, HeadGestureIntent.THINK_SIDE_GLANCE),
            SemanticReaction.REFOCUS: (0.08, 0.08, 0.0, HeadGestureIntent.REFOCUS),
            SemanticReaction.NEUTRAL: (0.0, 0.0, 0.0, HeadGestureIntent.NONE),
            SemanticReaction.NO_REACTION: (0.0, 0.0, 0.0, HeadGestureIntent.NONE),
        }
        left, right, squint, head = values[reaction]
        if reaction is SemanticReaction.THINK and gaze is GazeIntent.USER_FACE:
            gaze_xy = (0.28, -0.28)
        if reaction is SemanticReaction.SKEPTICAL and gaze is GazeIntent.USER_FACE:
            gaze_xy = (0.18, 0.02)
        openness = 1.16 if reaction is SemanticReaction.SURPRISED else 1.0
        face = FaceIntent(
            gaze_x=gaze_xy[0],
            gaze_y=gaze_xy[1],
            eye_openness=openness,
            eye_squint=squint * strength,
            left_brow=left * strength,
            right_brow=right * strength,
            strength=strength,
            priority=FacePriority.NONVERBAL_REACTION,
            source="conversation-reaction",
            expires_at=now + (1.0 if reaction is SemanticReaction.SURPRISED else 1.8),
        )
        selected = tuple(
            name
            for name, active in (
                ("brow_asymmetry", abs(left - right) > 0.1),
                ("brows", abs(left) + abs(right) > 0.05),
                ("eye_squint", squint > 0.05),
                ("semantic_gaze", gaze_xy != (0.0, 0.0)),
                ("head_gesture", head is not HeadGestureIntent.NONE),
            )
            if active
        )
        return face, head, selected


NonverbalSemanticIntent = SemanticReaction
