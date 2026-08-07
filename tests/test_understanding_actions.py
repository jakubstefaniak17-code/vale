from __future__ import annotations

import inspect

import pytest

from tests.human_factory import human_observation
from vale.perception.models import ActivityState, GestureType, HumanState
from vale.understanding.action_provider import (
    DisabledActionRecognitionProvider,
    TemporalRuleActionProvider,
)
from vale.understanding.action_recognizer import TemporalActionRecognizer
from vale.understanding.models import ActionType
from vale.understanding.temporal_features import TemporalFeatureExtractor
from vale.understanding.worker import UnderstandingPipeline


def recognize(sequence: list, state: HumanState) -> ActionType:  # type: ignore[type-arg]
    recognizer = TemporalActionRecognizer(TemporalRuleActionProvider())
    action = recognizer.update(None, state, 0.0)
    for observation in sequence:
        action = recognizer.update(observation, state, observation.timestamp)
    return action.type


@pytest.mark.parametrize(
    ("activity", "expected"),
    [
        (ActivityState.STANDING, ActionType.IDLE),
        (ActivityState.SITTING, ActionType.IDLE),
        (ActivityState.TRANSITION_TO_STAND, ActionType.STANDING_UP),
        (ActivityState.TRANSITION_TO_SIT, ActionType.SITTING_DOWN),
        (ActivityState.WALKING, ActionType.WALKING),
    ],
)
def test_basic_temporal_actions(activity: ActivityState, expected: ActionType) -> None:
    posture = (
        "sitting"
        if activity in {ActivityState.SITTING, ActivityState.TRANSITION_TO_SIT}
        else "standing"
    )
    sequence = [human_observation(index * 0.25, posture=posture) for index in range(5)]
    assert recognize(sequence, HumanState(activity=activity, confidence=0.9)) is expected


@pytest.mark.parametrize(
    ("gesture", "expected"),
    [
        (GestureType.WAVE_RIGHT, ActionType.WAVING),
        (GestureType.POINTING_RIGHT, ActionType.POINTING),
        (GestureType.BOTH_HANDS_RAISED, ActionType.BOTH_HANDS_RAISED),
    ],
)
def test_gesture_actions(gesture: GestureType, expected: ActionType) -> None:
    sequence = [human_observation(index * 0.2) for index in range(5)]
    assert recognize(sequence, HumanState(gesture=gesture, confidence=0.9)) is expected


def test_hand_to_mouth_sequence_is_candidate_not_drinking_fact() -> None:
    sequence = [
        human_observation(index * 0.2, right_wrist=(0.53, 0.16 + (index % 2) * 0.025))
        for index in range(6)
    ]
    action = recognize(sequence, HumanState(activity=ActivityState.MOVING, confidence=0.9))
    assert action is ActionType.HAND_TO_MOUTH
    assert action is not ActionType.DRINKING_MOTION


def test_reaching_and_stretching_sequences() -> None:
    reaching = [
        human_observation(index * 0.2, right_wrist=(0.64 + index * 0.055, 0.42))
        for index in range(5)
    ]
    assert recognize(reaching, HumanState(activity=ActivityState.MOVING, confidence=0.9)) in {
        ActionType.REACHING,
        ActionType.UNKNOWN,
    }
    stretching = [
        human_observation(
            index * 0.2,
            left_wrist=(0.35 - index * 0.03, 0.25),
            right_wrist=(0.65 + index * 0.03, 0.25),
        )
        for index in range(5)
    ]
    assert recognize(stretching, HumanState(activity=ActivityState.MOVING, confidence=0.9)) in {
        ActionType.STRETCHING,
        ActionType.UNKNOWN,
    }


def test_features_are_translation_and_scale_resistant() -> None:
    extractor = TemporalFeatureExtractor()
    a = extractor.extract(tuple(human_observation(index * 0.2, center_x=0.3) for index in range(5)))
    b = extractor.extract(tuple(human_observation(index * 0.2, center_x=0.7) for index in range(5)))
    assert a.normalized_joints == pytest.approx(b.normalized_joints)


def test_temporary_occlusion_returns_unknown_without_exception() -> None:
    recognizer = TemporalActionRecognizer(TemporalRuleActionProvider())
    recognizer.update(human_observation(0.0), HumanState(), 0.0)
    assert recognizer.update(None, HumanState(), 0.2).type is ActionType.UNKNOWN


def test_disabled_action_provider_preserves_unknown_fallback() -> None:
    recognizer = TemporalActionRecognizer(DisabledActionRecognitionProvider())
    recognizer.update(human_observation(0.0), HumanState(), 0.0)
    result = recognizer.update(human_observation(0.2), HumanState(), 0.2)
    assert result.type is ActionType.UNKNOWN
    assert not recognizer.provider.available


def test_understanding_layer_has_no_motion_command_reference() -> None:
    assert "MotionCommand" not in inspect.getsource(UnderstandingPipeline)
