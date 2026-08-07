from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence
from pathlib import Path

from vale.scene.models import SceneSnapshot

_SCHEMA = """
CREATE TABLE IF NOT EXISTS scene_objects (
  object_id TEXT PRIMARY KEY, label TEXT NOT NULL, first_seen REAL NOT NULL,
  last_seen REAL NOT NULL, mobility TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_observations (
  id INTEGER PRIMARY KEY, timestamp REAL NOT NULL, object_id TEXT NOT NULL,
  confidence REAL NOT NULL, x REAL NOT NULL, y REAL NOT NULL, width REAL NOT NULL,
  height REAL NOT NULL, relative_depth TEXT NOT NULL, provider TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_tracks (
  id INTEGER PRIMARY KEY, timestamp REAL NOT NULL, object_id TEXT NOT NULL,
  state TEXT NOT NULL, velocity_x REAL NOT NULL, velocity_y REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_zones (
  zone_id TEXT PRIMARY KEY, label TEXT NOT NULL, confidence REAL NOT NULL,
  inferred INTEGER NOT NULL, evidence_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_relations (
  id INTEGER PRIMARY KEY, timestamp REAL NOT NULL, source_id TEXT NOT NULL,
  target_id TEXT NOT NULL, relation TEXT NOT NULL, confidence REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_interactions (
  interaction_id TEXT PRIMARY KEY, person_id TEXT NOT NULL, object_id TEXT NOT NULL,
  kind TEXT NOT NULL, confidence REAL NOT NULL, started_at REAL NOT NULL,
  last_seen_at REAL NOT NULL, evidence_frames INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_changes (
  change_id TEXT PRIMARY KEY, timestamp REAL NOT NULL, kind TEXT NOT NULL,
  object_id TEXT NOT NULL, confidence REAL NOT NULL, description TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_episodes (
  episode_id TEXT PRIMARY KEY, started_at REAL NOT NULL, ended_at REAL,
  summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scene_routines (
  routine_id TEXT PRIMARY KEY, signature TEXT NOT NULL, occurrences INTEGER NOT NULL,
  confidence REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS expression_events (
  id INTEGER PRIMARY KEY, timestamp REAL NOT NULL, face_track_id TEXT NOT NULL,
  cue TEXT NOT NULL, confidence REAL NOT NULL, duration REAL NOT NULL
);
"""


class SceneMemoryStore:
    """Metadata-only SQLite memory. It intentionally has no image column."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path)
        self._connection.executescript(_SCHEMA)

    def close(self) -> None:
        self._connection.close()

    def clear(self) -> None:
        for table in self.tables():
            self._connection.execute(f"DELETE FROM {table}")
        self._connection.commit()

    def tables(self) -> tuple[str, ...]:
        rows = self._connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
        return tuple(str(row[0]) for row in rows)

    def record(self, snapshot: SceneSnapshot) -> None:
        connection = self._connection
        for scene_object in snapshot.objects:
            connection.execute(
                "INSERT INTO scene_objects VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(object_id) DO UPDATE SET last_seen=excluded.last_seen, "
                "mobility=excluded.mobility",
                (
                    scene_object.object_id,
                    scene_object.label,
                    scene_object.first_seen_at,
                    scene_object.last_seen_at,
                    scene_object.mobility.value,
                ),
            )
            connection.execute(
                "INSERT INTO scene_observations(timestamp, object_id, confidence, x, y, width, "
                "height, relative_depth, provider) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    snapshot.timestamp,
                    scene_object.object_id,
                    scene_object.confidence,
                    scene_object.box.x,
                    scene_object.box.y,
                    scene_object.box.width,
                    scene_object.box.height,
                    scene_object.depth.value,
                    scene_object.provider,
                ),
            )
            connection.execute(
                "INSERT INTO scene_tracks(timestamp, object_id, state, velocity_x, velocity_y) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    snapshot.timestamp,
                    scene_object.object_id,
                    scene_object.state.value,
                    *scene_object.velocity,
                ),
            )
        for zone in snapshot.zones:
            connection.execute(
                "INSERT OR REPLACE INTO scene_zones VALUES (?, ?, ?, ?, ?)",
                (
                    zone.zone_id,
                    zone.label,
                    zone.confidence,
                    int(zone.inferred),
                    json.dumps(zone.evidence),
                ),
            )
        connection.executemany(
            "INSERT INTO scene_relations(timestamp, source_id, target_id, relation, confidence) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                (edge.timestamp, edge.source_id, edge.target_id, edge.type.value, edge.confidence)
                for edge in snapshot.graph.edges
            ),
        )
        for interaction in snapshot.interactions:
            connection.execute(
                "INSERT OR REPLACE INTO scene_interactions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    interaction.interaction_id,
                    interaction.person_id,
                    interaction.object_id,
                    interaction.type.value,
                    interaction.confidence,
                    interaction.started_at,
                    interaction.last_seen_at,
                    interaction.evidence_frames,
                ),
            )
        connection.executemany(
            "INSERT OR IGNORE INTO scene_changes VALUES (?, ?, ?, ?, ?, ?)",
            (
                (
                    item.change_id,
                    item.timestamp,
                    item.type.value,
                    item.object_id,
                    item.confidence,
                    item.description,
                )
                for item in snapshot.changes
            ),
        )
        connection.executemany(
            "INSERT INTO expression_events(timestamp, face_track_id, cue, confidence, duration) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                (
                    item.timestamp,
                    item.face_track_id,
                    item.cue.value,
                    item.confidence,
                    item.duration_seconds,
                )
                for item in snapshot.expressions
            ),
        )
        connection.commit()


class LocalSemanticMemory:
    """Optional dependency-free semantic fallback using normalized token overlap."""

    def __init__(self) -> None:
        self._items: list[tuple[str, frozenset[str]]] = []

    def add(self, text: str) -> None:
        self._items.append((text, self._tokens(text)))

    def search(self, query: str, limit: int = 3) -> tuple[tuple[str, float], ...]:
        query_tokens = self._tokens(query)
        scored = [(text, self._jaccard(query_tokens, tokens)) for text, tokens in self._items]
        return tuple(sorted(scored, key=lambda item: item[1], reverse=True)[:limit])

    @staticmethod
    def _tokens(text: str) -> frozenset[str]:
        return frozenset(part.strip(".,:;!?()[]").casefold() for part in text.split() if part)

    @staticmethod
    def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
        union = left | right
        return 0.0 if not union else len(left & right) / len(union)


def ensure_no_image_columns(columns: Iterable[str]) -> bool:
    forbidden = {"image", "frame", "pixels", "blob"}
    return not forbidden.intersection(value.casefold() for value in columns)


def embedding_cosine(left: Sequence[float], right: Sequence[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = sum(a * a for a in left) ** 0.5
    right_norm = sum(b * b for b in right) ** 0.5
    return 0.0 if left_norm == 0.0 or right_norm == 0.0 else dot / (left_norm * right_norm)
