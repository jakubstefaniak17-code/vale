from __future__ import annotations

import sqlite3

from vale.scene.expressions import ExpressionSmoother, cues_from_blendshapes
from vale.scene.memory import LocalSemanticMemory, SceneMemoryStore
from vale.scene.models import ExpressionCue, ExpressionObservation, SceneSnapshot


def observation(timestamp: float, cue: ExpressionCue, score: float = 0.9) -> ExpressionObservation:
    return ExpressionObservation(timestamp, "face-1", {cue: score}, confidence=0.9, quality=0.9)


def test_blendshapes_map_to_observable_cues_not_emotions() -> None:
    cues = cues_from_blendshapes({"mouthSmileLeft": 0.9, "mouthSmileRight": 0.8})
    assert cues[ExpressionCue.SMILE] > 0.8
    assert all("HAPPY" not in cue.value and "SAD" not in cue.value for cue in cues)


def test_expression_is_temporally_smoothed() -> None:
    smoother = ExpressionSmoother(window_seconds=0.5)
    assert smoother.update(observation(1.0, ExpressionCue.SMILE)) == ()
    assert smoother.update(observation(1.2, ExpressionCue.SMILE)) == ()
    event = smoother.update(observation(1.35, ExpressionCue.SMILE))[0]
    assert event.cue is ExpressionCue.SMILE
    assert event.duration_seconds >= 0.3


def test_sqlite_schema_has_all_tables_and_no_image_storage(tmp_path: object) -> None:
    from pathlib import Path

    path = Path(str(tmp_path)) / "scene.sqlite"
    store = SceneMemoryStore(path)
    store.record(SceneSnapshot(timestamp=1.0))
    tables = set(store.tables())
    assert {
        "scene_objects",
        "scene_observations",
        "scene_tracks",
        "scene_zones",
        "scene_relations",
        "scene_interactions",
        "scene_changes",
        "scene_episodes",
        "scene_routines",
        "expression_events",
    } == tables
    store.close()
    connection = sqlite3.connect(path)
    for table in tables:
        columns = {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}
        assert not {"image", "frame", "pixels", "blob"}.intersection(columns)
    connection.close()


def test_dependency_free_semantic_memory_fallback() -> None:
    memory = LocalSemanticMemory()
    memory.add("cup is on the desk")
    memory.add("person entered the room")
    result = memory.search("where is the cup", limit=1)
    assert result[0][0] == "cup is on the desk"
    assert result[0][1] > 0.0
