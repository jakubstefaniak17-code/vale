from __future__ import annotations

import sqlite3
import time
import uuid
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from threading import RLock


class PresenceMemoryType(StrEnum):
    EPISODIC_MEMORY = "EPISODIC_MEMORY"
    SEMANTIC_USER_MEMORY = "SEMANTIC_USER_MEMORY"
    RELATIONAL_MEMORY = "RELATIONAL_MEMORY"
    SHARED_CULTURE = "SHARED_CULTURE"
    SELF_HISTORY = "SELF_HISTORY"
    PREFERENCE_HISTORY = "PREFERENCE_HISTORY"


@dataclass(frozen=True, slots=True)
class PresenceMemory:
    memory_id: str
    memory_type: PresenceMemoryType
    content: str
    importance: float
    confidence: float
    privacy_level: str
    timestamp: float
    last_confirmed: float | None
    decay_rate: float
    evidence: str


class PresenceMemoryStore:
    """Small local memory store with explicit provenance and no fabricated self-history."""

    def __init__(self, path: str | Path) -> None:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(target, check_same_thread=False)
        self._lock = RLock()
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS presence_memories (
                memory_id TEXT PRIMARY KEY,
                memory_type TEXT NOT NULL,
                content TEXT NOT NULL,
                importance REAL NOT NULL,
                confidence REAL NOT NULL,
                privacy_level TEXT NOT NULL,
                timestamp REAL NOT NULL,
                last_confirmed REAL,
                decay_rate REAL NOT NULL,
                evidence TEXT NOT NULL
            )
            """
        )
        self._connection.commit()

    def save(
        self,
        memory_type: PresenceMemoryType,
        content: str,
        *,
        importance: float = 0.5,
        confidence: float = 0.8,
        privacy_level: str = "normal",
        decay_rate: float = 0.01,
        evidence: str,
        timestamp: float | None = None,
    ) -> PresenceMemory:
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("memory content cannot be empty")
        if memory_type is PresenceMemoryType.SELF_HISTORY and not evidence.strip():
            raise ValueError("SELF_HISTORY requires real event/log evidence")
        record = PresenceMemory(
            uuid.uuid4().hex,
            memory_type,
            cleaned,
            _unit(importance),
            _unit(confidence),
            privacy_level,
            time.time() if timestamp is None else timestamp,
            None,
            max(0.0, decay_rate),
            evidence.strip(),
        )
        with self._lock:
            self._connection.execute(
                "INSERT INTO presence_memories VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    record.memory_id,
                    record.memory_type.value,
                    record.content,
                    record.importance,
                    record.confidence,
                    record.privacy_level,
                    record.timestamp,
                    record.last_confirmed,
                    record.decay_rate,
                    record.evidence,
                ),
            )
            self._connection.commit()
        return record

    def retrieve(self, query: str, limit: int = 5) -> tuple[PresenceMemory, ...]:
        tokens = {token for token in query.casefold().split() if len(token) >= 3}
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM presence_memories ORDER BY timestamp DESC LIMIT 100"
            ).fetchall()
        records = tuple(self._from_row(row) for row in rows)
        ranked = sorted(
            records,
            key=lambda item: (
                sum(token in item.content.casefold() for token in tokens),
                item.importance,
                item.timestamp,
            ),
            reverse=True,
        )
        if tokens:
            ranked = [
                item for item in ranked if any(token in item.content.casefold() for token in tokens)
            ]
        return tuple(ranked[: max(0, limit)])

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    @staticmethod
    def _from_row(row: tuple[object, ...]) -> PresenceMemory:
        return PresenceMemory(
            str(row[0]),
            PresenceMemoryType(str(row[1])),
            str(row[2]),
            float(str(row[3])),
            float(str(row[4])),
            str(row[5]),
            float(str(row[6])),
            None if row[7] is None else float(str(row[7])),
            float(str(row[8])),
            str(row[9]),
        )


def _unit(value: float) -> float:
    return max(0.0, min(1.0, float(value)))
