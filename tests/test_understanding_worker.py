from __future__ import annotations

import time

import numpy as np

from tests.human_factory import human_observation
from vale.perception.models import ActivityState, HumanState
from vale.understanding.action_provider import TemporalRuleActionProvider
from vale.understanding.models import BehaviorIntent
from vale.understanding.semantic_vision import DisabledSemanticVisionProvider, SemanticVisionWorker
from vale.understanding.worker import HumanUnderstandingWorker, UnderstandingPipeline


def pipeline() -> UnderstandingPipeline:
    return UnderstandingPipeline(
        TemporalRuleActionProvider(),
        SemanticVisionWorker(DisabledSemanticVisionProvider()),
    )


def test_worker_processes_latest_state_and_closes() -> None:
    worker = HumanUnderstandingWorker(pipeline(), inference_hz=30.0)
    worker.start()
    state = HumanState(activity=ActivityState.STANDING, confidence=0.9)
    worker.submit(human_observation(0.0), state, 0.0)
    worker.submit(human_observation(0.2), state, 0.2)
    deadline = time.monotonic() + 1.0
    while worker.snapshot().timestamp < 0.2 and time.monotonic() < deadline:
        time.sleep(0.01)
    snapshot = worker.snapshot()
    assert snapshot.timestamp == 0.2
    assert snapshot.metrics.dropped_updates >= 1
    worker.close()


def test_privacy_stops_inference_and_clears_temporary_state() -> None:
    worker = HumanUnderstandingWorker(pipeline())
    worker.start()
    worker.pipeline.semantic_worker.buffer.append(np.zeros((4, 4, 3), dtype=np.uint8))
    worker.set_enabled(False)
    worker.submit(human_observation(1.0), HumanState(), 1.0)
    time.sleep(0.03)
    assert worker.snapshot().timestamp == 0.0
    assert len(worker.pipeline.semantic_worker.buffer) == 0
    worker.close()


def test_world_model_exception_forces_ignore() -> None:
    cognitive = pipeline()

    def broken(*_args):  # type: ignore[no-untyped-def]
        raise RuntimeError("world model unavailable")

    cognitive.world.update = broken  # type: ignore[method-assign]
    snapshot = cognitive.update(
        human_observation(0.0),
        HumanState(activity=ActivityState.STANDING, confidence=0.9),
        0.0,
    )
    assert snapshot.state.behavior_intent is BehaviorIntent.IGNORE
    cognitive.close()
