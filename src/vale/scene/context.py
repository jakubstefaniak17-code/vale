from __future__ import annotations

from dataclasses import dataclass

from vale.scene.models import RelativeDepth, SceneSnapshot, TrackState
from vale.scene.world_model import UnifiedWorldState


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
    person_posture: str = "UNKNOWN"
    person_activity: str = "UNKNOWN"
    attention_reason: str = ""
    scene_zone: str = "front"
    recent_events: tuple[str, ...] = ()
    user_engaged: bool = False
    recent_gesture: str = "NONE"
    robot_state: str = "IDLE"
    motion_state: str = "DISABLED"
    confidence: float = 0.0
    uncertainty: str = "high"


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


def build_unified_context_packet(
    state: UnifiedWorldState,
    aliases: ObjectAliasRegistry | None = None,
) -> ConversationContextPacket:
    """Stable metadata-only boundary for Conversation V4."""
    base = build_context_packet(
        state.scene,
        aliases,
        None if state.unified_attention is None else state.unified_attention.target_id,
    )
    if state.privacy_active:
        return base
    attention = state.unified_attention
    confidence = max(
        state.human.action_confidence,
        0.0 if attention is None else attention.confidence,
    )
    return ConversationContextPacket(
        timestamp=base.timestamp,
        person_present=base.person_present or bool(state.human.person_id),
        visible_objects=base.visible_objects,
        active_interactions=base.active_interactions,
        recent_changes=base.recent_changes,
        attention_target_id=base.attention_target_id,
        privacy_active=False,
        person_posture=state.human.posture.value,
        person_activity=state.human.primary_action.type.value,
        attention_reason=state.social_presence_reason,
        scene_zone=(
            "front"
            if attention is None or attention.target_id is None
            else next(
                (
                    item.zone_id
                    for item in state.scene.objects
                    if item.object_id == attention.target_id
                ),
                "front",
            )
        ),
        recent_events=tuple(item.type.value for item in state.recent_events[-8:]),
        user_engaged=bool(
            attention is not None and attention.type.value.startswith("USER_")
        ),
        recent_gesture=(
            "NONE"
            if state.human.last_significant_event is None
            else state.human.last_significant_event.value
        ),
        robot_state=state.system_state,
        motion_state="ENABLED" if state.motion_enabled else "DISABLED",
        confidence=confidence,
        uncertainty="low" if confidence >= 0.75 else "medium" if confidence >= 0.45 else "high",
    )
