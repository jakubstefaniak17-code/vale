from __future__ import annotations

from collections import deque

from vale.perception.models import ActivityState, GestureType, HumanObservation, HumanState
from vale.understanding.models import (
    ActionType,
    Evidence,
    EvidenceSource,
    KnowledgeLevel,
    RecognizedAction,
    SemanticEventType,
    SemanticHumanEvent,
)


class SemanticEventEngine:
    """Turns state transitions into bounded, deduplicated semantic events."""

    def __init__(self, cooldown_seconds: float = 1.0, lost_seconds: float = 0.85) -> None:
        self.cooldown_seconds = max(0.1, cooldown_seconds)
        self.lost_seconds = max(0.2, lost_seconds)
        self._present = False
        self._ever_seen = False
        self._last_seen_at: float | None = None
        self._last_person_id = "person-unknown"
        self._last_action = ActionType.UNKNOWN
        self._last_activity = ActivityState.UNKNOWN
        self._last_emitted: dict[SemanticEventType, float] = {}
        self._recent: deque[SemanticHumanEvent] = deque(maxlen=64)

    @property
    def recent(self) -> tuple[SemanticHumanEvent, ...]:
        return tuple(self._recent)

    def update(
        self,
        observation: HumanObservation | None,
        fast_state: HumanState,
        action: RecognizedAction,
        now: float,
    ) -> tuple[SemanticHumanEvent, ...]:
        pending: list[SemanticHumanEvent] = []
        if observation is None:
            if (
                self._present
                and self._last_seen_at is not None
                and now - self._last_seen_at >= self.lost_seconds
            ):
                event = self._event(
                    SemanticEventType.PERSON_LEFT,
                    now,
                    0.9,
                    EvidenceSource.DERIVED,
                    ("person absent beyond timeout",),
                )
                if event is not None:
                    pending.append(event)
                self._present = False
                self._last_action = ActionType.UNKNOWN
                self._last_activity = ActivityState.UNKNOWN
            return tuple(pending)

        self._last_seen_at = now
        self._last_person_id = observation.person_id
        if not self._present:
            event_type = (
                SemanticEventType.USER_RETURNED
                if self._ever_seen
                else SemanticEventType.PERSON_ENTERED
            )
            event = self._event(
                event_type,
                now,
                observation.confidence,
                EvidenceSource.GEOMETRY,
                ("body became visible",),
                force=True,
            )
            if event is not None:
                pending.append(event)
            self._present = True
            self._ever_seen = True

        transitions = self._transitions(fast_state, action)
        for event_type, confidence, source, facts in transitions:
            event = self._event(event_type, now, confidence, source, facts)
            if event is not None:
                pending.append(event)
        self._last_action = action.type
        self._last_activity = fast_state.activity
        return tuple(pending)

    def clear(self) -> None:
        self._present = False
        self._last_seen_at = None
        self._last_action = ActionType.UNKNOWN
        self._last_activity = ActivityState.UNKNOWN
        self._last_emitted.clear()
        self._recent.clear()

    def _transitions(
        self, state: HumanState, action: RecognizedAction
    ) -> tuple[tuple[SemanticEventType, float, EvidenceSource, tuple[str, ...]], ...]:
        results: list[tuple[SemanticEventType, float, EvidenceSource, tuple[str, ...]]] = []
        action_map = {
            ActionType.STANDING_UP: SemanticEventType.USER_STOOD_UP,
            ActionType.SITTING_DOWN: SemanticEventType.USER_SAT_DOWN,
            ActionType.REACHING: SemanticEventType.USER_REACHED,
            ActionType.WAVING: SemanticEventType.USER_WAVED,
            ActionType.POINTING: SemanticEventType.USER_POINTED,
            ActionType.STRETCHING: SemanticEventType.USER_STRETCHED,
            ActionType.HAND_TO_MOUTH: SemanticEventType.POSSIBLE_DRINKING,
            ActionType.USING_PHONE_MOTION: SemanticEventType.POSSIBLE_PHONE_USE,
            ActionType.WORKING_AT_DESK_MOTION: SemanticEventType.DESK_ACTIVITY,
        }
        mapped = action_map.get(action.type)
        if mapped is not None and action.type is not self._last_action:
            results.append(
                (
                    mapped,
                    action.confidence,
                    EvidenceSource.TEMPORAL_MODEL,
                    tuple(item.description for item in action.evidence),
                )
            )
        if (
            state.activity is ActivityState.WALKING
            and self._last_activity is not ActivityState.WALKING
        ):
            results.append(
                (
                    SemanticEventType.USER_STARTED_WALKING,
                    state.confidence,
                    EvidenceSource.GEOMETRY,
                    ("locomotion entered walking",),
                )
            )
        if (
            self._last_activity is ActivityState.WALKING
            and state.activity is not ActivityState.WALKING
        ):
            results.append(
                (
                    SemanticEventType.USER_STOPPED_WALKING,
                    state.confidence,
                    EvidenceSource.GEOMETRY,
                    ("locomotion left walking",),
                )
            )
        if (
            state.activity is ActivityState.APPROACHING
            and self._last_activity is not ActivityState.APPROACHING
        ):
            results.append(
                (
                    SemanticEventType.USER_APPROACHED_VALE,
                    state.confidence,
                    EvidenceSource.GEOMETRY,
                    ("apparent body scale increased",),
                )
            )
        if (
            state.activity is ActivityState.MOVING_AWAY
            and self._last_activity is not ActivityState.MOVING_AWAY
        ):
            results.append(
                (
                    SemanticEventType.USER_MOVED_AWAY,
                    state.confidence,
                    EvidenceSource.GEOMETRY,
                    ("apparent body scale decreased",),
                )
            )
        if (
            state.gesture in {GestureType.WAVE_LEFT, GestureType.WAVE_RIGHT}
            and action.type is not ActionType.WAVING
        ):
            results.append(
                (
                    SemanticEventType.USER_WAVED,
                    state.confidence,
                    EvidenceSource.GEOMETRY,
                    ("fast gesture interpreter detected wave",),
                )
            )
        if action.type is ActionType.UNKNOWN and state.motion_salience >= 0.82:
            results.append(
                (
                    SemanticEventType.UNKNOWN_MEANINGFUL_ACTION,
                    max(0.5, state.motion_salience),
                    EvidenceSource.DERIVED,
                    ("high-salience motion remained unknown",),
                )
            )
        return tuple(results)

    def _event(
        self,
        event_type: SemanticEventType,
        now: float,
        confidence: float,
        source: EvidenceSource,
        facts: tuple[str, ...],
        *,
        force: bool = False,
    ) -> SemanticHumanEvent | None:
        if confidence < 0.45:
            return None
        previous = self._last_emitted.get(event_type)
        if not force and previous is not None and now - previous < self.cooldown_seconds:
            return None
        evidence = tuple(
            Evidence(fact, source, confidence, KnowledgeLevel.OBSERVATION) for fact in facts
        )
        event = SemanticHumanEvent(
            now, self._last_person_id, event_type, min(1.0, confidence), evidence, source
        )
        self._last_emitted[event_type] = now
        self._recent.append(event)
        return event
