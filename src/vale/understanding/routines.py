from __future__ import annotations

import json
import sqlite3
from collections import defaultdict, deque
from pathlib import Path

from vale.understanding.models import Episode, RoutinePattern, SemanticEventType


class RoutineStore:
    """Local metadata-only SQLite storage. No frames, audio or biometric data."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def save(self, pattern: RoutinePattern) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS routine_patterns ("
                "pattern_id TEXT PRIMARY KEY, signature_json TEXT NOT NULL, "
                "occurrences INTEGER NOT NULL, support REAL NOT NULL, "
                "typical_duration_seconds REAL NOT NULL, typical_hour INTEGER, "
                "confidence REAL NOT NULL)"
            )
            connection.execute(
                "INSERT OR REPLACE INTO routine_patterns VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    pattern.pattern_id,
                    json.dumps([item.value for item in pattern.signature]),
                    pattern.occurrences,
                    pattern.support,
                    pattern.typical_duration_seconds,
                    pattern.typical_hour,
                    pattern.confidence,
                ),
            )

    def load(self) -> tuple[RoutinePattern, ...]:
        if not self.path.exists():
            return ()
        with sqlite3.connect(self.path) as connection:
            rows = connection.execute(
                "SELECT pattern_id, signature_json, occurrences, support, "
                "typical_duration_seconds, typical_hour, confidence FROM routine_patterns"
            ).fetchall()
        return tuple(
            RoutinePattern(
                str(row[0]),
                tuple(SemanticEventType(item) for item in json.loads(str(row[1]))),
                int(row[2]),
                float(row[3]),
                float(row[4]),
                None if row[5] is None else int(row[5]),
                float(row[6]),
            )
            for row in rows
        )


class RoutineMiner:
    def __init__(
        self,
        minimum_occurrences: int = 3,
        store: RoutineStore | None = None,
        maximum_episodes: int = 128,
    ) -> None:
        self.minimum_occurrences = max(2, minimum_occurrences)
        self.store = store
        self._episodes: deque[Episode] = deque(maxlen=max(8, maximum_episodes))
        existing = () if store is None else store.load()
        self._patterns = {pattern.signature: pattern for pattern in existing}

    @property
    def patterns(self) -> tuple[RoutinePattern, ...]:
        return tuple(sorted(self._patterns.values(), key=lambda item: item.pattern_id))

    def observe(self, episode: Episode) -> RoutinePattern | None:
        if episode.open or len(episode.events) < 2:
            return None
        self._episodes.append(episode)
        groups: dict[tuple[SemanticEventType, ...], list[Episode]] = defaultdict(list)
        for item in self._episodes:
            signature = self._signature(item)
            if len(signature) >= 2:
                groups[signature].append(item)
        signature = self._signature(episode)
        matches = groups.get(signature, [])
        if len(matches) < self.minimum_occurrences:
            return None
        durations = [(item.ended_at or item.started_at) - item.started_at for item in matches]
        identifier = f"pattern-{len(self._patterns) + 1:03d}"
        previous = self._patterns.get(signature)
        if previous is not None:
            identifier = previous.pattern_id
        support = len(matches) / len(self._episodes)
        pattern = RoutinePattern(
            identifier,
            signature,
            len(matches),
            support,
            sum(durations) / len(durations),
            None,
            min(0.95, 0.45 + 0.1 * len(matches) + 0.25 * support),
        )
        self._patterns[signature] = pattern
        if self.store is not None:
            self.store.save(pattern)
        return pattern

    def clear_session(self) -> None:
        self._episodes.clear()

    @staticmethod
    def _signature(episode: Episode) -> tuple[SemanticEventType, ...]:
        result: list[SemanticEventType] = []
        for event in episode.events:
            if not result or result[-1] is not event.type:
                result.append(event.type)
        return tuple(result)
