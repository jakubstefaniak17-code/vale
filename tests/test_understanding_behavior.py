from __future__ import annotations

import pytest

from vale.understanding.behavior import BehaviorEngine
from vale.understanding.models import (
    ActionType,
    BehaviorIntent,
    EvidenceSource,
    HumanUnderstandingState,
    RecognizedAction,
    SemanticEventType,
    SemanticHumanEvent,
)


def event(kind: SemanticEventType) -> tuple[SemanticHumanEvent, ...]:
    return (SemanticHumanEvent(0.0, "person-1", kind, 0.9, (), EvidenceSource.DERIVED),)


@pytest.mark.parametrize(
    ("action", "expected"),
    [
        (ActionType.TYPING_MOTION, BehaviorIntent.IGNORE),
        (ActionType.WORKING_AT_DESK_MOTION, BehaviorIntent.IGNORE),
        (ActionType.IDLE, BehaviorIntent.IGNORE),
    ],
)
def test_ordinary_work_is_ignored(action: ActionType, expected: BehaviorIntent) -> None:
    state = HumanUnderstandingState(primary_action=RecognizedAction(action, 0.8))
    assert BehaviorEngine().decide(state, (), 0.0).intent is expected


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (SemanticEventType.USER_STOOD_UP, BehaviorIntent.FOLLOW_PERSON),
        (SemanticEventType.USER_STARTED_WALKING, BehaviorIntent.FOLLOW_PERSON),
        (SemanticEventType.USER_WAVED, BehaviorIntent.ACKNOWLEDGE_WAVE),
        (SemanticEventType.PERSON_LEFT, BehaviorIntent.WATCH_LEAVING_PERSON),
        (SemanticEventType.USER_RETURNED, BehaviorIntent.REACQUIRE_PERSON),
    ],
)
def test_meaningful_event_behavior(kind: SemanticEventType, expected: BehaviorIntent) -> None:
    assert (
        BehaviorEngine().decide(HumanUnderstandingState(novelty=0.9), event(kind), 0.0).intent
        is expected
    )


def test_repeated_gesture_is_suppressed_by_cooldown() -> None:
    engine = BehaviorEngine(reaction_cooldown_seconds=2.0)
    state = HumanUnderstandingState(novelty=1.0, social_salience=1.0)
    assert (
        engine.decide(state, event(SemanticEventType.USER_WAVED), 0.0).intent
        is BehaviorIntent.ACKNOWLEDGE_WAVE
    )
    second = engine.decide(state, event(SemanticEventType.USER_WAVED), 0.2)
    assert second.intent is BehaviorIntent.IGNORE and second.suppressed


def test_unknown_requires_high_novelty_for_curiosity() -> None:
    engine = BehaviorEngine()
    low = HumanUnderstandingState(
        primary_action=RecognizedAction(ActionType.UNKNOWN), novelty=0.4, social_salience=0.4
    )
    high = HumanUnderstandingState(
        primary_action=RecognizedAction(ActionType.UNKNOWN), novelty=0.9, social_salience=0.5
    )
    assert engine.decide(low, (), 0.0).intent is not BehaviorIntent.CURIOUS_LOOK
    assert engine.decide(high, (), 2.0).intent is BehaviorIntent.CURIOUS_LOOK


def test_emergency_stop_dominates_behavior() -> None:
    decision = BehaviorEngine().decide(
        HumanUnderstandingState(novelty=1.0),
        event(SemanticEventType.USER_WAVED),
        0.0,
        emergency=True,
    )
    assert decision.intent is BehaviorIntent.IGNORE
