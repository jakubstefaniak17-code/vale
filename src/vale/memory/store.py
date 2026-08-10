from __future__ import annotations

import json
import re
import sqlite3
import time
import uuid
from pathlib import Path
from threading import RLock

from vale.conversation.models import MemoryProposal, MemorySource, MemoryType
from vale.memory.models import MemoryRecord, ObjectLastSeen

_MEMORY_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversation_memories (
  memory_id TEXT PRIMARY KEY,
  memory_type TEXT NOT NULL,
  content TEXT NOT NULL,
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  source TEXT NOT NULL,
  confidence REAL NOT NULL,
  confirmed INTEGER NOT NULL,
  last_accessed REAL NOT NULL,
  expires_at REAL,
  stale INTEGER NOT NULL,
  related_entity_ids_json TEXT NOT NULL,
  sensitivity TEXT NOT NULL,
  retention TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conversation_memories_type
  ON conversation_memories(memory_type, confirmed, stale);
CREATE INDEX IF NOT EXISTS idx_conversation_memories_created
  ON conversation_memories(created_at);
CREATE TABLE IF NOT EXISTS conversation_turns (
  turn_id INTEGER PRIMARY KEY,
  timestamp REAL NOT NULL,
  role TEXT NOT NULL,
  text TEXT NOT NULL
);
"""


def _tokens(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"[\wąćęłńóśźż]+", text.casefold(), re.UNICODE))


class ConversationMemoryStore:
    """Thread-safe structured memory in the same SQLite file as SceneMemory."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.executescript(_MEMORY_SCHEMA)
        self._connection.commit()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def remember(
        self,
        content: str,
        memory_type: MemoryType,
        source: MemorySource,
        confidence: float,
        confirmed: bool,
        related_entity_ids: tuple[str, ...] = (),
        sensitivity: str = "normal",
        retention: str = "persistent",
        expires_at: float | None = None,
        now: float | None = None,
    ) -> MemoryRecord:
        cleaned = content.strip()
        if not cleaned:
            raise ValueError("memory content cannot be empty")
        timestamp = time.time() if now is None else now
        memory_id = f"mem-{uuid.uuid4().hex[:12]}"
        record = MemoryRecord(
            memory_id,
            memory_type,
            cleaned,
            timestamp,
            timestamp,
            source,
            max(0.0, min(1.0, confidence)),
            confirmed,
            timestamp,
            expires_at,
            False,
            related_entity_ids,
            sensitivity,
            retention,
        )
        with self._lock:
            self._connection.execute(
                "INSERT INTO conversation_memories VALUES "
                "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                self._to_row(record),
            )
            self._connection.commit()
        return record

    def apply_proposal(self, proposal: MemoryProposal, confirmed: bool) -> MemoryRecord:
        return self.remember(
            proposal.content,
            proposal.memory_type,
            proposal.source,
            proposal.confidence,
            confirmed,
            proposal.related_entity_ids,
            proposal.sensitivity,
            proposal.retention,
        )

    def search(
        self,
        query: str,
        limit: int = 5,
        include_unconfirmed: bool = False,
        now: float | None = None,
    ) -> tuple[MemoryRecord, ...]:
        timestamp = time.time() if now is None else now
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM conversation_memories WHERE stale=0 "
                "AND (expires_at IS NULL OR expires_at>?) "
                + ("" if include_unconfirmed else "AND confirmed=1 "),
                (timestamp,),
            ).fetchall()
        query_tokens = _tokens(query)
        scored: list[tuple[float, MemoryRecord]] = []
        for row in rows:
            record = self._from_row(row)
            content_tokens = _tokens(record.content)
            overlap = len(query_tokens & content_tokens) / max(
                1, len(query_tokens | content_tokens)
            )
            phrase = 0.7 if query.casefold() in record.content.casefold() else 0.0
            entity_bonus = 0.12 if record.related_entity_ids else 0.0
            scored.append((overlap + phrase + entity_bonus + record.confidence * 0.05, record))
        selected = tuple(
            item[1] for item in sorted(scored, key=lambda item: item[0], reverse=True)[:limit]
        )
        if selected:
            with self._lock:
                self._connection.executemany(
                    "UPDATE conversation_memories SET last_accessed=? WHERE memory_id=?",
                    ((timestamp, item.memory_id) for item in selected),
                )
                self._connection.commit()
        return selected

    def list_confirmed(self, limit: int = 50) -> tuple[MemoryRecord, ...]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM conversation_memories WHERE confirmed=1 AND stale=0 "
                "ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def delete(self, memory_id: str) -> bool:
        with self._lock:
            cursor = self._connection.execute(
                "DELETE FROM conversation_memories WHERE memory_id=?", (memory_id,)
            )
            self._connection.commit()
            return cursor.rowcount > 0

    def delete_matching(self, query: str) -> int:
        matches = self.search(query, limit=20, include_unconfirmed=True)
        if not matches:
            return 0
        query_tokens = _tokens(query)
        selected = [
            item
            for item in matches
            if query_tokens & _tokens(item.content) or item.memory_id == query.strip()
        ]
        with self._lock:
            self._connection.executemany(
                "DELETE FROM conversation_memories WHERE memory_id=?",
                ((item.memory_id,) for item in selected),
            )
            self._connection.commit()
        return len(selected)

    def forget_today(self, now: float | None = None) -> int:
        timestamp = time.time() if now is None else now
        local = time.localtime(timestamp)
        start = time.mktime((local.tm_year, local.tm_mon, local.tm_mday, 0, 0, 0, 0, 0, -1))
        with self._lock:
            cursor = self._connection.execute(
                "DELETE FROM conversation_memories WHERE created_at>=?", (start,)
            )
            self._connection.commit()
            return cursor.rowcount

    def clear_all(self) -> int:
        with self._lock:
            count = int(
                self._connection.execute("SELECT COUNT(*) FROM conversation_memories").fetchone()[0]
            )
            self._connection.execute("DELETE FROM conversation_memories")
            self._connection.execute("DELETE FROM conversation_turns")
            self._connection.commit()
            return count

    def record_turn(self, timestamp: float, role: str, text: str) -> None:
        with self._lock:
            self._connection.execute(
                "INSERT INTO conversation_turns(timestamp, role, text) VALUES (?, ?, ?)",
                (timestamp, role, text[:2000]),
            )
            self._connection.commit()

    def last_seen_object(self, label: str) -> ObjectLastSeen | None:
        query = f"%{label.casefold()}%"
        with self._lock:
            try:
                row = self._connection.execute(
                    "SELECT o.object_id, o.label, o.last_seen, s.x, s.y, "
                    "s.relative_depth, s.confidence "
                    "FROM scene_objects o JOIN scene_observations s ON s.object_id=o.object_id "
                    "WHERE lower(o.label) LIKE ? ORDER BY s.timestamp DESC LIMIT 1",
                    (query,),
                ).fetchone()
            except sqlite3.OperationalError:
                return None
        if row is None:
            return None
        return ObjectLastSeen(
            str(row[0]),
            str(row[1]),
            float(row[2]),
            float(str(row[3])),
            float(str(row[4])),
            str(row[5]),
            float(str(row[6])),
        )

    @staticmethod
    def _to_row(record: MemoryRecord) -> tuple[object, ...]:
        return (
            record.memory_id,
            record.memory_type.value,
            record.content,
            record.created_at,
            record.updated_at,
            record.source.value,
            record.confidence,
            int(record.confirmed),
            record.last_accessed,
            record.expires_at,
            int(record.stale),
            json.dumps(record.related_entity_ids, ensure_ascii=False),
            record.sensitivity,
            record.retention,
        )

    @staticmethod
    def _from_row(row: tuple[object, ...]) -> MemoryRecord:
        related_raw = json.loads(str(row[11]))
        return MemoryRecord(
            str(row[0]),
            MemoryType(str(row[1])),
            str(row[2]),
            float(str(row[3])),
            float(str(row[4])),
            MemorySource(str(row[5])),
            float(str(row[6])),
            bool(row[7]),
            float(str(row[8])),
            None if row[9] is None else float(str(row[9])),
            bool(row[10]),
            tuple(str(item) for item in related_raw),
            str(row[12]),
            str(row[13]),
        )
