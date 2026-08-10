from __future__ import annotations

import time

import numpy as np

from vale.scene.expressions import DisabledFacialExpressionProvider
from vale.scene.models import BoundingBox, CameraPose, ObjectDetection
from vale.scene.pipeline import ScenePipelineConfig, SceneUnderstandingPipeline
from vale.scene.providers import ApproximateRelativeDepthProvider
from vale.scene.scheduler import InferenceScheduler, LocalModelManager, ModelSpec
from vale.scene.worker import SceneUnderstandingWorker


class FakeDetector:
    name = "fake"
    available = True

    def __init__(self) -> None:
        self.closed = False

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[ObjectDetection, ...]:
        del frame
        return (
            ObjectDetection(timestamp, "laptop", 0.9, BoundingBox(0.4, 0.4, 0.3, 0.25), self.name),
        )

    def close(self) -> None:
        self.closed = True


def test_pipeline_builds_workspace_and_privacy_clears_everything() -> None:
    detector = FakeDetector()
    pipeline = SceneUnderstandingPipeline(
        detector, ApproximateRelativeDepthProvider(), ScenePipelineConfig(object_hz=100.0)
    )
    frame = np.zeros((40, 40, 3), dtype=np.uint8)
    pipeline.update(frame, 1.0)
    active = pipeline.update(frame, 1.02)
    assert active.objects[0].object_id == "laptop-001"
    assert any(zone.zone_id == "workspace-inferred" and zone.inferred for zone in active.zones)
    private = pipeline.update(frame, 1.03, privacy=True)
    assert private.privacy_active and not private.objects and not private.graph.nodes
    fresh = pipeline.update(frame, 2.0)
    assert fresh.objects[0].object_id == "laptop-001"


def test_scheduler_rate_limits_and_event_override() -> None:
    scheduler = InferenceScheduler()
    assert scheduler.due("objects", 1.0, 5.0)
    assert not scheduler.due("objects", 1.1, 5.0)
    assert scheduler.due("objects", 1.1, 5.0, event=True)


def test_model_manager_enforces_vram_budget_and_unloads_events() -> None:
    manager = LocalModelManager(vram_budget_mb=1000, ram_budget_mb=2000)
    unloaded: list[str] = []
    manager.register(
        ModelSpec("small", 400, 300, 1), lambda: True, lambda: unloaded.append("small")
    )
    manager.register(
        ModelSpec("heavy", 900, 500, 2, event_driven=True),
        lambda: True,
        lambda: unloaded.append("heavy"),
    )
    assert manager.load("small").loaded
    assert not manager.load("heavy").loaded
    manager.unload("small")
    assert manager.load("heavy").loaded
    manager.unload_event_models()
    assert unloaded == ["small", "heavy"]


def test_scene_worker_keeps_inference_off_gui_and_privacy_clears_snapshot() -> None:
    pipeline = SceneUnderstandingPipeline(
        FakeDetector(), ApproximateRelativeDepthProvider(), ScenePipelineConfig(object_hz=100.0)
    )
    worker = SceneUnderstandingWorker(pipeline, DisabledFacialExpressionProvider())
    worker.start()
    worker.submit(np.zeros((40, 40, 3), dtype=np.uint8), 1.0, None, CameraPose())
    deadline = time.monotonic() + 1.0
    while not worker.snapshot().objects and time.monotonic() < deadline:
        time.sleep(0.01)
    assert worker.snapshot().objects
    worker.set_enabled(False)
    assert worker.snapshot().privacy_active and not worker.snapshot().objects
    worker.close()
