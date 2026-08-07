from __future__ import annotations

import csv
from pathlib import Path

from vale.motion.models import FaceObservation
from vale.perception.activity import ActivityInterpreter
from vale.perception.history import HumanMotionHistory
from vale.perception.models import ActivityState, GestureType, HumanObservation, HumanState
from vale.understanding.action_provider import TemporalRuleActionProvider
from vale.understanding.models import UnderstandingSnapshot
from vale.understanding.semantic_vision import DisabledSemanticVisionProvider, SemanticVisionWorker
from vale.understanding.worker import UnderstandingPipeline


def load_target_replay(path: str | Path) -> list[FaceObservation | None]:
    """Load recorded target geometry for deterministic controller comparisons."""
    observations: list[FaceObservation | None] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("target_x", "") == "" or row.get("target_y", "") == "":
                observations.append(None)
            else:
                observations.append(
                    FaceObservation(
                        float(row["target_x"]),
                        float(row["target_y"]),
                        face_size_normalized=float(row.get("face_size", 0.0)),
                        timestamp=float(row["timestamp"]),
                    )
                )
    return observations


def load_human_geometry_replay(path: str | Path) -> list[HumanObservation | None]:
    """Load derived body geometry without loading or reconstructing image frames."""
    observations: list[HumanObservation | None] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("person_visible", "").lower() not in {"true", "1"}:
                observations.append(None)
                continue
            center_x = float(row.get("body_center_x") or 0.5)
            center_y = float(row.get("body_center_y") or 0.5)
            scale = float(row.get("body_scale") or 0.0)
            observations.append(
                HumanObservation(
                    row.get("person_id") or "replay-person",
                    float(row["timestamp"]),
                    float(row.get("pose_confidence") or 0.0),
                    center_x,
                    center_y,
                    scale * 0.6,
                    scale,
                    scale,
                    {},
                )
            )
    return observations


def interpret_human_replay(
    observations: list[HumanObservation | None],
    history_seconds: float = 2.5,
) -> list[HumanState]:
    history = HumanMotionHistory(history_seconds)
    interpreter = ActivityInterpreter(history)
    states: list[HumanState] = []
    for index, observation in enumerate(observations):
        now = float(index) / 12.0 if observation is None else observation.timestamp
        states.append(interpreter.update(observation, now))
    return states


def replay_understanding(path: str | Path) -> list[UnderstandingSnapshot]:
    """Replay derived geometry and state through V2 without camera frames."""
    observations = load_human_geometry_replay(path)
    with Path(path).open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    pipeline = UnderstandingPipeline(
        TemporalRuleActionProvider(),
        SemanticVisionWorker(DisabledSemanticVisionProvider()),
    )
    snapshots: list[UnderstandingSnapshot] = []
    try:
        for index, (row, observation) in enumerate(zip(rows, observations, strict=True)):
            activity = _enum_or_default(
                ActivityState, row.get("activity_state", ""), ActivityState.UNKNOWN
            )
            gesture = _enum_or_default(GestureType, row.get("gesture", ""), GestureType.NONE)
            state = HumanState(
                activity=activity,
                gesture=gesture,
                confidence=float(row.get("pose_confidence") or 0.0),
                motion_salience=float(row.get("motion_salience") or 0.0),
                body_velocity_x=float(row.get("body_velocity_x") or 0.0),
                body_velocity_y=float(row.get("body_velocity_y") or 0.0),
            )
            now = float(row.get("timestamp") or index / 10.0)
            snapshots.append(pipeline.update(observation, state, now))
    finally:
        pipeline.close()
    return snapshots


def load_scene_metadata_replay(path: str | Path) -> list[dict[str, str | int]]:
    """Load scene counters/events from CSV without reconstructing pixels or identities."""
    snapshots: list[dict[str, str | int]] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            snapshots.append(
                {
                    "object_count": int(row.get("scene_object_count") or 0),
                    "relation_count": int(row.get("scene_relation_count") or 0),
                    "interaction": row.get("scene_interaction") or "",
                    "pointing_target": row.get("pointing_target") or "",
                    "expression_cue": row.get("expression_cue") or "",
                    "change": row.get("scene_change") or "",
                }
            )
    return snapshots


def _enum_or_default(enum_type, value: str, default):  # type: ignore[no-untyped-def]
    try:
        return enum_type(value)
    except ValueError:
        return default
