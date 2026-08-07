from __future__ import annotations

from vale.attention.controller import AttentionController
from vale.motion.models import FaceObservation, TrackingMode


def test_vale_attention_waits_for_stability_and_ignores_small_offset() -> None:
    controller = AttentionController(stability_delay_s=0.2, head_threshold=0.2)
    observation = FaceObservation(0.12, 0.0)
    assert not controller.update(observation, 0.0, TrackingMode.VALE).should_move_head
    decision = controller.update(observation, 0.3, TrackingMode.VALE)
    assert decision.state == "LOCKED"
    assert not decision.should_move_head


def test_raw_tracking_reacts_without_stability_delay() -> None:
    controller = AttentionController(stability_delay_s=1.0)
    decision = controller.update(FaceObservation(0.5, 0.0), 0.0, TrackingMode.RAW)
    assert decision.should_move_head


def test_attention_holds_brief_target_loss() -> None:
    controller = AttentionController(lost_timeout_s=0.8)
    controller.update(FaceObservation(0.4, 0.0), 0.0, TrackingMode.VALE)
    assert controller.update(None, 0.4, TrackingMode.VALE).state == "HOLD"
    assert controller.update(None, 1.0, TrackingMode.VALE).state == "LOST"
