from __future__ import annotations

from dataclasses import dataclass

from vale.conversation.models import MemorySource, MemoryType


@dataclass(frozen=True, slots=True)
class MemoryRecord:
    memory_id: str
    memory_type: MemoryType
    content: str
    created_at: float
    updated_at: float
    source: MemorySource
    confidence: float
    confirmed: bool
    last_accessed: float
    expires_at: float | None
    stale: bool
    related_entity_ids: tuple[str, ...]
    sensitivity: str
    retention: str


@dataclass(frozen=True, slots=True)
class ObjectLastSeen:
    object_id: str
    label: str
    last_seen: float
    x: float
    y: float
    relative_depth: str
    confidence: float

    @property
    def location_pl(self) -> str:
        horizontal = (
            "po lewej stronie"
            if self.x < 0.36
            else "po prawej stronie"
            if self.x > 0.64
            else "na środku"
        )
        return f"{horizontal} biurka"
