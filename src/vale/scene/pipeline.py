from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from vale.perception.models import HumanObservation
from vale.scene.expressions import ExpressionSmoother
from vale.scene.graph import SceneGraphBuilder, default_zones
from vale.scene.memory import SceneMemoryStore
from vale.scene.models import (
    CameraPose,
    ExpressionObservation,
    RelationType,
    SceneObject,
    SceneRelation,
    SceneSnapshot,
    SceneZone,
    TrackState,
)
from vale.scene.providers import DepthProvider, ObjectDetectorProvider
from vale.scene.reasoning import (
    HumanObjectInteractionEngine,
    PointingResolver,
    SceneChangeDetector,
)
from vale.scene.scheduler import InferenceScheduler
from vale.scene.tracking import ObjectTracker


@dataclass(frozen=True, slots=True)
class ScenePipelineConfig:
    object_hz: float = 5.0
    change_confirmation_frames: int = 2
    interaction_confirmation_frames: int = 2


class SceneUnderstandingPipeline:
    def __init__(
        self,
        detector: ObjectDetectorProvider,
        depth: DepthProvider,
        config: ScenePipelineConfig | None = None,
        memory: SceneMemoryStore | None = None,
    ) -> None:
        config = ScenePipelineConfig() if config is None else config
        self.detector = detector
        self.depth = depth
        self.config = config
        self.memory = memory
        self.scheduler = InferenceScheduler()
        self.tracker = ObjectTracker()
        self.graph = SceneGraphBuilder()
        self.interactions = HumanObjectInteractionEngine(config.interaction_confirmation_frames)
        self.pointing = PointingResolver()
        self.changes = SceneChangeDetector(config.change_confirmation_frames)
        self.expressions = ExpressionSmoother()
        self._objects: tuple[SceneObject, ...] = ()
        self._last_snapshot = SceneSnapshot()

    def close(self) -> None:
        self.detector.close()
        self.depth.close()
        if self.memory is not None:
            self.memory.close()

    def clear(self) -> None:
        self.tracker.clear()
        self.interactions.clear()
        self.changes.clear()
        self.expressions.clear()
        self.scheduler.clear()
        self._objects = ()
        self._last_snapshot = SceneSnapshot()

    def update(
        self,
        frame: np.ndarray | None,
        timestamp: float,
        human: HumanObservation | None = None,
        camera: CameraPose | None = None,
        expression: ExpressionObservation | None = None,
        privacy: bool = False,
        persist: bool = True,
    ) -> SceneSnapshot:
        if privacy:
            self.clear()
            return SceneSnapshot(timestamp=timestamp, privacy_active=True)
        camera = CameraPose() if camera is None else camera
        error: str | None = None
        if frame is not None and self.scheduler.due("objects", timestamp, self.config.object_hz):
            try:
                detected = self.detector.detect(frame, timestamp)
                detected = self.depth.classify(frame, detected)
                self._objects = self.tracker.update(detected, timestamp, camera)
            except (OSError, RuntimeError, ValueError) as caught:
                error = str(caught)
        elif self._objects:
            self._objects = self.tracker.update((), timestamp, camera)
        hand_depths = ()
        if human is not None and hasattr(self.depth, "relative_at_points"):
            points = tuple(
                (point.x, point.y)
                for side in ("left_wrist", "right_wrist")
                if (point := human.point(side)) is not None
            )
            hand_depths = self.depth.relative_at_points(points)
        interactions = self.interactions.update(human, self._objects, timestamp, hand_depths)
        rays = self.pointing.resolve(human, self._objects, timestamp)
        extra_edges = list(self.interactions.relations(interactions, timestamp))
        for ray in rays:
            if ray.target_object_id is not None:
                extra_edges.append(
                    SceneRelation(
                        ray.target_object_id,
                        ray.person_id,
                        RelationType.POINTED_AT_BY,
                        ray.confidence,
                        timestamp,
                        ("wrist/index ray intersects object",),
                    )
                )
        zones = self._zones(self._objects)
        person_ids = () if human is None else (human.person_id,)
        graph = self.graph.build(self._objects, timestamp, person_ids, zones, tuple(extra_edges))
        expression_events = () if expression is None else self.expressions.update(expression)
        changes = self.changes.update(self._objects, timestamp)
        snapshot = SceneSnapshot(
            timestamp,
            self._objects,
            zones,
            graph,
            interactions,
            rays,
            expression_events,
            changes,
            self.detector.name,
            self.detector.available,
            not camera.calibrated,
            False,
            error,
        )
        if self.memory is not None and persist:
            self.memory.record(snapshot)
        self._last_snapshot = snapshot
        return snapshot

    @staticmethod
    def _zones(objects: tuple[SceneObject, ...]) -> tuple[SceneZone, ...]:
        zones = list(default_zones())
        labels = {item.label for item in objects if item.state is not TrackState.LOST}
        if {"laptop", "keyboard", "mouse", "monitor", "tv"}.intersection(labels):
            from vale.scene.models import BoundingBox

            zones.append(
                SceneZone(
                    "workspace-inferred",
                    "probable workspace",
                    BoundingBox(0.15, 0.25, 0.7, 0.7),
                    0.55,
                    True,
                    ("desk-device object cluster", "semantic zone is an inference"),
                )
            )
        return tuple(zones)
