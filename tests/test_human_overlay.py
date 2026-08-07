from __future__ import annotations

import numpy as np

from tests.human_factory import human_observation
from vale.perception.models import ActivityState, GestureType, HumanState
from vale.perception.overlay import OverlaySettings, draw_human_overlay, draw_mini_skeleton


def test_human_overlay_and_mini_skeleton_render() -> None:
    observation = human_observation(0.0, right_wrist=(0.75, 0.12))
    state = HumanState(
        ActivityState.STANDING,
        GestureType.RIGHT_HAND_RAISED,
        0.9,
        0.4,
    )
    panel = draw_human_overlay(
        np.zeros((480, 640, 3), dtype=np.uint8),
        observation,
        state,
        (),
        OverlaySettings(),
        (0.5, -0.5),
    )
    mini = draw_mini_skeleton(observation, state)
    assert panel.any()
    assert mini.shape == (210, 240, 3)
    assert mini.any()
