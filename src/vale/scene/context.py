from __future__ import annotations

from dataclasses import dataclass

from vale.scene.models import RelativeDepth, SceneSnapshot, TrackState


@dataclass(frozen=True, slots=True)
class ContextObject:
    object_id: str
    label: str
    alias: str | None
    depth: RelativeDepth
    zone: str
    confidence: float


@dataclass(frozen=True, slots=True)
class ConversationContextPacket:
    """Data-only boundary for V4. It deliberately performs no language inference."""

    timestamp: float
    person_present: bool
    visible_objects: tuple[ContextObject, ...]
    active_interactions: tuple[str, ...]
    recent_changes: tuple[str, ...]
    attention_target_id: str | None
    privacy_active: bool


class ObjectAliasRegistry:
    def __init__(self) -> None:
        self._aliases: dict[str, str] = {}

    def set_alias(self, object_id: str, alias: str) -> None:
        cleaned = alias.strip()
        if not cleaned:
            raise ValueError("alias cannot be empty")
        self._aliases[object_id] = cleaned

    def get(self, object_id: str) -> str | None:
        return self._aliases.get(object_id)


def build_context_packet(
    snapshot: SceneSnapshot,
    aliases: ObjectAliasRegistry | None = None,
    attention_target_id: str | None = None,
) -> ConversationContextPacket:
    aliases = ObjectAliasRegistry() if aliases is None else aliases
    if snapshot.privacy_active:
        return ConversationContextPacket(snapshot.timestamp, False, (), (), (), None, True)
    objects = tuple(
        ContextObject(
            item.object_id,
            item.label,
            aliases.get(item.object_id),
            item.depth,
            item.zone_id,
            item.confidence,
        )
        for item in snapshot.objects
        if item.state is not TrackState.LOST
    )
    interactions = tuple(f"{item.type.value}:{item.object_id}" for item in snapshot.interactions)
    changes = tuple(item.description for item in snapshot.changes[-8:])
    return ConversationContextPacket(
        snapshot.timestamp,
        any(item.label == "person" for item in snapshot.objects),
        objects,
        interactions,
        changes,
        attention_target_id,
        False,
    )
