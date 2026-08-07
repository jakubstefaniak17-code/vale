from __future__ import annotations

import pytest

from tests.human_factory import human_observation, pointing_hand
from vale.perception.activity import ActivityInterpreter
from vale.perception.history import HumanMotionHistory
from vale.perception.models import ActivityState, GestureType, HumanEventType


def interpreter() -> ActivityInterpreter:
    return ActivityInterpreter(HumanMotionHistory(2.5))


def feed(
    engine: ActivityInterpreter,
    observations: list,
) -> tuple[ActivityState, list[HumanEventType]]:
    events: list[HumanEventType] = []
    state = engine.state
    for observation in observations:
        state = engine.update(observation, observation.timestamp)
        events.extend(event.type for event in engine.events.drain())
    return state.activity, events


def test_stationary_standing() -> None:
    engine = interpreter()
    activity, events = feed(
        engine,
        [human_observation(0.0), human_observation(0.35), human_observation(0.7)],
    )
    assert activity is ActivityState.STANDING
    assert HumanEventType.PERSON_ENTERED in events


def test_standing_to_sitting_and_back() -> None:
    engine = interpreter()
    sequence = [
        human_observation(0.0),
        human_observation(0.35),
        human_observation(0.7, posture="sitting"),
        human_observation(1.05, posture="sitting"),
        human_observation(1.4),
        human_observation(1.75),
    ]
    activity, events = feed(engine, sequence)
    assert activity is ActivityState.STANDING
    assert HumanEventType.SIT_DOWN_STARTED in events
    assert HumanEventType.SAT_DOWN in events
    assert HumanEventType.STAND_UP_STARTED in events
    assert HumanEventType.STOOD_UP in events


@pytest.mark.parametrize("direction", [-1.0, 1.0])
def test_walking_both_directions(direction: float) -> None:
    engine = interpreter()
    sequence = [
        human_observation(
            index * 0.2,
            center_x=0.5 + direction * index * 0.025,
            walking_phase=0.045 if index % 2 else -0.045,
        )
        for index in range(7)
    ]
    activity, events = feed(engine, sequence)
    assert activity is ActivityState.WALKING
    assert HumanEventType.STARTED_WALKING in events


def test_stopped_walking_event_after_stationary_period() -> None:
    engine = interpreter()
    moving = [
        human_observation(
            index * 0.2,
            center_x=0.30 + index * 0.025,
            walking_phase=0.045 if index % 2 else -0.045,
        )
        for index in range(7)
    ]
    feed(engine, moving)
    engine.events.drain()
    for index in range(1, 16):
        engine.update(human_observation(1.2 + index * 0.2, center_x=0.45), 1.2 + index * 0.2)
    assert HumanEventType.STOPPED_WALKING in {
        event.type for event in engine.events.drain()
    }


@pytest.mark.parametrize(
    ("scales", "expected", "event"),
    [
        ([0.45, 0.50, 0.56, 0.62], ActivityState.APPROACHING, HumanEventType.APPROACHING),
        ([0.70, 0.64, 0.58, 0.52], ActivityState.MOVING_AWAY, HumanEventType.MOVING_AWAY),
    ],
)
def test_relative_approach_and_retreat(scales, expected, event) -> None:  # type: ignore[no-untyped-def]
    engine = interpreter()
    sequence = [human_observation(index * 0.25, scale=scale) for index, scale in enumerate(scales)]
    activity, events = feed(engine, sequence)
    assert activity is expected
    assert event in events


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ((0.34, 0.12), None, GestureType.LEFT_HAND_RAISED),
        (None, (0.66, 0.12), GestureType.RIGHT_HAND_RAISED),
        ((0.34, 0.12), (0.66, 0.12), GestureType.BOTH_HANDS_RAISED),
    ],
)
def test_hand_raised(left, right, expected) -> None:  # type: ignore[no-untyped-def]
    engine = interpreter()
    state = engine.update(human_observation(0.0, left_wrist=left, right_wrist=right), 0.0)
    assert state.gesture is expected


@pytest.mark.parametrize(
    ("side", "expected"),
    [("left", GestureType.WAVE_LEFT), ("right", GestureType.WAVE_RIGHT)],
)
def test_temporal_wave(side: str, expected: GestureType) -> None:
    engine = interpreter()
    state = engine.state
    for index, x in enumerate((0.30, 0.42, 0.31, 0.43, 0.30, 0.42)):
        kwargs = {f"{side}_wrist": (x, 0.12)}
        state = engine.update(human_observation(index * 0.2, **kwargs), index * 0.2)
    assert state.gesture is expected


@pytest.mark.parametrize(
    ("direction", "expected"),
    [
        ("left", GestureType.POINTING_LEFT),
        ("right", GestureType.POINTING_RIGHT),
        ("forward", GestureType.POINTING_FORWARD),
    ],
)
def test_pointing_with_hand_landmarks(direction: str, expected: GestureType) -> None:
    engine = interpreter()
    state = engine.update(
        human_observation(0.0, right_hand=pointing_hand(direction)),
        0.0,
    )
    assert state.gesture is expected


def test_temporary_landmark_loss_does_not_emit_left() -> None:
    engine = interpreter()
    engine.update(human_observation(0.0), 0.0)
    engine.events.drain()
    engine.update(None, 0.3)
    assert HumanEventType.PERSON_LEFT not in {event.type for event in engine.events.drain()}
    engine.update(human_observation(0.5), 0.5)
    assert engine.state.confidence > 0.0


def test_body_lost_completely_emits_once() -> None:
    engine = interpreter()
    engine.update(human_observation(0.0), 0.0)
    engine.events.drain()
    engine.update(None, 1.0)
    first = engine.events.drain()
    engine.update(None, 2.0)
    second = engine.events.drain()
    assert [event.type for event in first] == [HumanEventType.PERSON_LEFT]
    assert not second


def test_noisy_pose_does_not_repeat_transitions() -> None:
    engine = interpreter()
    engine.update(human_observation(0.0), 0.0)
    engine.update(human_observation(0.4), 0.4)
    engine.events.drain()
    for index in range(1, 9):
        posture = "sitting" if index % 2 else "standing"
        engine.update(human_observation(0.4 + index * 0.08, posture=posture), 0.4 + index * 0.08)
    event_types = [event.type for event in engine.events.drain()]
    assert HumanEventType.SAT_DOWN not in event_types
    assert HumanEventType.STOOD_UP not in event_types


def test_sudden_large_motion_event() -> None:
    engine = interpreter()
    engine.update(human_observation(0.0, center_x=0.2), 0.0)
    engine.events.drain()
    state = engine.update(human_observation(0.1, center_x=0.8), 0.1)
    assert state.motion_salience == 1.0
    assert HumanEventType.SUDDEN_MOVEMENT in {event.type for event in engine.events.drain()}
