from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass

from vale.understanding.models import (
    ActionType,
    BehaviorIntent,
    HumanUnderstandingState,
    SemanticEventType,
    SemanticHumanEvent,
)


@dataclass(frozen=True, slots=True)
class BehaviorDecision:
    intent: BehaviorIntent
    confidence: float
    reason: str
    suppressed: bool = False


class BehaviorEngine:
    """Selective non-verbal policy; produces intents, never motion commands."""

    def __init__(self, reaction_cooldown_seconds: float = 1.5, history_size: int = 64) -> None:
        self.reaction_cooldown_seconds = reaction_cooldown_seconds
        self._last_reaction_at: dict[BehaviorIntent, float] = {}
        self._event_counts: Counter[SemanticEventType] = Counter()
        self.history: deque[tuple[float, BehaviorDecision]] = deque(maxlen=history_size)
        self.total_decisions = 0
        self.suppressed_decisions = 0

    def decide(
        self,
        state: HumanUnderstandingState,
        events: tuple[SemanticHumanEvent, ...],
        now: float,
        emergency: bool = False,
    ) -> BehaviorDecision:
        self.total_decisions += 1
        if emergency:
            return self._record(
                now,
                BehaviorDecision(BehaviorIntent.IGNORE, 1.0, "emergency stop dominates behavior"),
            )
        intent, confidence, reason, event_type = self._candidate(state, events)
        if intent is BehaviorIntent.IGNORE:
            return self._record(now, BehaviorDecision(intent, confidence, reason))
        last = self._last_reaction_at.get(intent)
        repeated = 0 if event_type is None else self._event_counts[event_type]
        socially_persistent = event_type is SemanticEventType.USER_WAVED
        habituation = 1.0 if socially_persistent else max(0.15, 1.0 / (1.0 + repeated * 0.45))
        cooled = last is None or now - last >= self.reaction_cooldown_seconds
        if not cooled or confidence * habituation < 0.35:
            self.suppressed_decisions += 1
            if event_type is not None:
                self._event_counts[event_type] += 1
            return self._record(
                now,
                BehaviorDecision(
                    BehaviorIntent.IGNORE,
                    confidence * habituation,
                    "reaction suppressed by cooldown/habituation",
                    True,
                ),
            )
        if event_type is not None:
            self._event_counts[event_type] += 1
        self._last_reaction_at[intent] = now
        return self._record(now, BehaviorDecision(intent, confidence * habituation, reason))

    def clear(self) -> None:
        self._last_reaction_at.clear()
        self._event_counts.clear()
        self.history.clear()
        self.total_decisions = 0
        self.suppressed_decisions = 0

    @staticmethod
    def _candidate(
        state: HumanUnderstandingState, events: tuple[SemanticHumanEvent, ...]
    ) -> tuple[BehaviorIntent, float, str, SemanticEventType | None]:
        types = {event.type for event in events}
        if SemanticEventType.USER_WAVED in types:
            return BehaviorIntent.ACKNOWLEDGE_WAVE, 1.0, "social wave", SemanticEventType.USER_WAVED
        if SemanticEventType.USER_RETURNED in types:
            return (
                BehaviorIntent.REACQUIRE_PERSON,
                0.9,
                "person returned",
                SemanticEventType.USER_RETURNED,
            )
        if SemanticEventType.PERSON_LEFT in types:
            return (
                BehaviorIntent.WATCH_LEAVING_PERSON,
                0.75,
                "person left",
                SemanticEventType.PERSON_LEFT,
            )
        if SemanticEventType.USER_POINTED in types:
            return (
                BehaviorIntent.LOOK_AT_GESTURE,
                0.85,
                "pointing gesture",
                SemanticEventType.USER_POINTED,
            )
        if types & {SemanticEventType.USER_STOOD_UP, SemanticEventType.USER_STARTED_WALKING}:
            event_type = (
                SemanticEventType.USER_STOOD_UP
                if SemanticEventType.USER_STOOD_UP in types
                else SemanticEventType.USER_STARTED_WALKING
            )
            return BehaviorIntent.FOLLOW_PERSON, 0.8, "meaningful body transition", event_type
        if SemanticEventType.USER_REACHED in types:
            return (
                BehaviorIntent.GLANCE_AT_HAND,
                0.62,
                "reaching motion",
                SemanticEventType.USER_REACHED,
            )
        if state.primary_action.type in {
            ActionType.TYPING_MOTION,
            ActionType.WORKING_AT_DESK_MOTION,
            ActionType.IDLE,
        } or (state.novelty < 0.35 and state.social_salience < 0.35):
            return BehaviorIntent.IGNORE, 0.9, "ordinary low-salience activity", None
        if state.primary_action.type is ActionType.UNKNOWN and state.novelty >= 0.75:
            return BehaviorIntent.CURIOUS_LOOK, state.novelty, "novel unknown action", None
        return BehaviorIntent.MAINTAIN_GAZE, 0.55, "person remains relevant", None

    def _record(self, now: float, decision: BehaviorDecision) -> BehaviorDecision:
        self.history.append((now, decision))
        return decision
