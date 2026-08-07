from __future__ import annotations

import time

import numpy as np

from vale.understanding.fusion import SemanticFusion
from vale.understanding.models import ActionType, RecognizedAction, SemanticInference
from vale.understanding.personal_actions import PersonalActionDataset, PersonalActionExample
from vale.understanding.semantic_vision import (
    LocalCallableSemanticVisionProvider,
    SemanticVisionWorker,
    TemporaryFrameBuffer,
    validate_semantic_response,
)
from vale.understanding.temporal_features import TemporalFeatures


def test_structured_semantic_response_validation() -> None:
    valid = validate_semantic_response(
        {
            "action": "drinking",
            "object": "cup",
            "confidence": 0.83,
            "evidence": ["cup near mouth"],
            "uncertainty": "medium",
        }
    )
    assert valid is not None and valid.action == "DRINKING"
    assert validate_semantic_response({"action": "essay"}) is None
    assert validate_semantic_response({"action": "x", "confidence": 2.0, "evidence": []}) is None


def test_fusion_reinforces_agreement_and_preserves_conflict() -> None:
    fusion = SemanticFusion()
    agreeing = fusion.fuse(
        RecognizedAction(ActionType.DRINKING_MOTION, 0.8), SemanticInference("DRINKING", 0.9)
    )
    assert agreeing.action == "DRINKING" and agreeing.confidence > 0.9
    conflict = fusion.fuse(
        RecognizedAction(ActionType.EATING_MOTION, 0.8), SemanticInference("PHONE_USE", 0.9)
    )
    assert conflict.action == "UNKNOWN"
    assert set(conflict.candidates) == {"PHONE_USE", "EATING"}


def test_semantic_worker_exception_is_contained_and_privacy_clears_buffer() -> None:
    def broken(_request):  # type: ignore[no-untyped-def]
        raise RuntimeError("VLM failed")

    worker = SemanticVisionWorker(LocalCallableSemanticVisionProvider(broken), 1.0)
    worker.start()
    worker.set_enabled(True)
    worker.add_frame(np.zeros((20, 20, 3), dtype=np.uint8))
    assert worker.trigger("test", 1.0)
    time.sleep(0.05)
    assert worker.last_error is not None
    worker.set_enabled(False)
    assert len(worker.buffer) == 0
    assert worker.result().action == "UNKNOWN"
    worker.close()


def test_temporary_frame_buffer_is_bounded() -> None:
    buffer = TemporaryFrameBuffer(maximum_frames=2)
    for value in range(4):
        buffer.append(np.full((2, 2), value, dtype=np.uint8))
    assert len(buffer) == 2
    buffer.clear()
    assert len(buffer) == 0


def test_personal_dataset_requires_explicit_opt_in(tmp_path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "personal.jsonl"
    features = TemporalFeatures(
        0.0,
        0.0,
        0,
        0.0,
        (),
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        0.0,
        180.0,
        180.0,
        180.0,
        180.0,
        1.0,
        1.0,
        1.0,
        1.0,
        1.0,
        0.0,
        0.0,
        0,
        0,
    )
    example = PersonalActionExample("custom", 0.0, 1.0, (features,))
    assert not PersonalActionDataset(path).append(example)
    assert not path.exists()
    assert PersonalActionDataset(path, enabled=True).append(example)
    assert path.exists()
