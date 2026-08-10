from __future__ import annotations

import math
from collections import defaultdict, deque
from dataclasses import dataclass
from enum import StrEnum


class UnifiedAttentionTargetType(StrEnum):
    USER_FACE = "USER_FACE"
    USER_BODY = "USER_BODY"
    USER_HANDS = "USER_HANDS"
    USER_HAND_LEFT = "USER_HAND_LEFT"
    USER_HAND_RIGHT = "USER_HAND_RIGHT"
    POINTED_OBJECT = "POINTED_OBJECT"
    HELD_OBJECT = "HELD_OBJECT"
    NEW_OBJECT = "NEW_OBJECT"
    SCENE_REGION = "SCENE_REGION"
    NEUTRAL = "NEUTRAL"
    LOOK_AWAY = "LOOK_AWAY"


@dataclass(frozen=True, slots=True)
class UnifiedAttentionTarget:
    type: UnifiedAttentionTargetType
    target_id: str | None
    normalized_x: float
    normalized_y: float
    confidence: float
    expires_at: float
    reason: str


class AttentionManager:
    """The only owner of social attention selection; motion remains downstream."""

    def __init__(self, minimum_hold_seconds: float = 0.35, switch_margin: float = 0.12) -> None:
        self._target: UnifiedAttentionTarget | None = None
        self.minimum_hold_seconds = minimum_hold_seconds
        self.switch_margin = switch_margin
        self._selected_at = float("-inf")

    @property
    def target(self) -> UnifiedAttentionTarget | None:
        return self._target

    def select(
        self, candidates: tuple[UnifiedAttentionTarget, ...], now: float
    ) -> UnifiedAttentionTarget:
        valid = [item for item in candidates if item.expires_at >= now]
        if not valid:
            self._target = UnifiedAttentionTarget(
                UnifiedAttentionTargetType.NEUTRAL,
                None,
                0.0,
                0.0,
                1.0,
                now + 1.0,
                "no relevant social target",
            )
            return self._target
        priority = self.priorities()
        winner = max(valid, key=lambda item: (priority[item.type], item.confidence))
        current = self._target
        if current is not None and current.expires_at >= now:
            held_for = now - self._selected_at
            current_priority = priority[current.type]
            winner_priority = priority[winner.type]
            should_hold = (
                held_for < self.minimum_hold_seconds and winner_priority <= current_priority
            )
            weak_switch = (
                winner_priority == current_priority
                and winner.confidence < current.confidence + self.switch_margin
            )
            if should_hold or weak_switch:
                return current
        self._target = winner
        self._selected_at = now
        return self._target

    @staticmethod
    def priorities() -> dict[UnifiedAttentionTargetType, int]:
        return {
            UnifiedAttentionTargetType.LOOK_AWAY: 110,
            UnifiedAttentionTargetType.POINTED_OBJECT: 100,
            UnifiedAttentionTargetType.USER_HANDS: 95,
            UnifiedAttentionTargetType.USER_HAND_LEFT: 95,
            UnifiedAttentionTargetType.USER_HAND_RIGHT: 95,
            UnifiedAttentionTargetType.HELD_OBJECT: 94,
            UnifiedAttentionTargetType.NEW_OBJECT: 92,
            UnifiedAttentionTargetType.USER_FACE: 90,
            UnifiedAttentionTargetType.USER_BODY: 70,
            UnifiedAttentionTargetType.SCENE_REGION: 60,
            UnifiedAttentionTargetType.NEUTRAL: 10,
        }

    def clear(self) -> None:
        self._target = None
        self._selected_at = float("-inf")


@dataclass(frozen=True, slots=True)
class ComfortState:
    direct_gaze_weight: float
    should_look_away: bool
    should_reengage: bool
    micro_behavior_allowed: bool
    reaction_budget_remaining: float
    reason: str


class InteractionComfortModel:
    """Prevents constant face centering and habituates repeated reactions."""

    def __init__(
        self,
        direct_gaze_seconds: float = 3.5,
        look_away_seconds: float = 0.8,
        reaction_budget: float = 4.0,
        budget_recovery_per_second: float = 0.22,
    ) -> None:
        self.direct_gaze_seconds = direct_gaze_seconds
        self.look_away_seconds = look_away_seconds
        self.maximum_budget = reaction_budget
        self.budget_recovery_per_second = budget_recovery_per_second
        self._gaze_started_at: float | None = None
        self._look_away_started_at: float | None = None
        self._last_update_at: float | None = None
        self._budget = reaction_budget
        self._stimulus_counts: defaultdict[str, int] = defaultdict(int)

    def clear(self) -> None:
        self._gaze_started_at = None
        self._look_away_started_at = None
        self._last_update_at = None
        self._budget = self.maximum_budget
        self._stimulus_counts.clear()

    def update(
        self,
        now: float,
        user_present: bool,
        salient_event: bool = False,
        stimulus: str = "ordinary",
    ) -> ComfortState:
        if self._last_update_at is not None:
            elapsed = max(0.0, now - self._last_update_at)
            self._budget = min(
                self.maximum_budget, self._budget + elapsed * self.budget_recovery_per_second
            )
        self._last_update_at = now
        if not user_present:
            self._gaze_started_at = None
            self._look_away_started_at = None
            return ComfortState(0.0, False, False, False, self._budget, "user absent")
        if self._gaze_started_at is None:
            self._gaze_started_at = now
        if salient_event:
            self._look_away_started_at = None
            self._gaze_started_at = now
        gaze_age = now - self._gaze_started_at
        gaze_weight = max(0.18, math.exp(-gaze_age / max(0.1, self.direct_gaze_seconds)))
        should_look_away = gaze_age >= self.direct_gaze_seconds and not salient_event
        if should_look_away and self._look_away_started_at is None:
            self._look_away_started_at = now
        should_reengage = bool(
            self._look_away_started_at is not None
            and now - self._look_away_started_at >= self.look_away_seconds
        )
        if should_reengage:
            self._look_away_started_at = None
            self._gaze_started_at = now
        count = self._stimulus_counts[stimulus]
        cost = min(1.5, 0.55 + count * 0.18)
        allowed = salient_event and self._budget >= cost
        if allowed:
            self._budget -= cost
            self._stimulus_counts[stimulus] += 1
        return ComfortState(
            gaze_weight,
            should_look_away,
            should_reengage,
            allowed,
            self._budget,
            "re-engage" if should_reengage else "gaze break" if should_look_away else "engaged",
        )


@dataclass(frozen=True, slots=True)
class MicroBehaviorStep:
    name: str
    duration_seconds: float
    amplitude: float


class CancellableMicroBehaviorSequence:
    def __init__(self, steps: tuple[MicroBehaviorStep, ...]) -> None:
        self.steps = steps
        self._started_at: float | None = None
        self._cancelled = False

    def start(self, timestamp: float) -> None:
        self._started_at = timestamp
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def current(self, timestamp: float) -> MicroBehaviorStep | None:
        if self._started_at is None or self._cancelled:
            return None
        elapsed = timestamp - self._started_at
        for step in self.steps:
            if elapsed <= step.duration_seconds:
                return step
            elapsed -= step.duration_seconds
        return None


@dataclass(frozen=True, slots=True)
class NaturalnessSample:
    timestamp: float
    direct_gaze_weight: float
    target_type: UnifiedAttentionTargetType
    reactions_suppressed: int
    queue_length: int
    manual_rating: int | None = None


class NaturalnessTelemetry:
    def __init__(self, maximum_samples: int = 2048) -> None:
        self._samples: deque[NaturalnessSample] = deque(maxlen=maximum_samples)

    def record(self, sample: NaturalnessSample) -> None:
        if sample.manual_rating is not None and not 1 <= sample.manual_rating <= 5:
            raise ValueError("manual naturalness rating must be 1..5")
        self._samples.append(sample)

    def rate_latest(self, rating: int) -> None:
        if not self._samples:
            raise RuntimeError("no naturalness sample to rate")
        previous = self._samples.pop()
        self.record(
            NaturalnessSample(
                previous.timestamp,
                previous.direct_gaze_weight,
                previous.target_type,
                previous.reactions_suppressed,
                previous.queue_length,
                rating,
            )
        )

    def snapshot(self) -> tuple[NaturalnessSample, ...]:
        return tuple(self._samples)
