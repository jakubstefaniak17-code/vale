from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace

from vale.understanding.models import (
    Episode,
    HumanUnderstandingState,
    Presence,
    SemanticHumanEvent,
)


@dataclass(frozen=True, slots=True)
class WorldModelView:
    current: HumanUnderstandingState
    immediate_events: tuple[SemanticHumanEvent, ...]
    recent_events: tuple[SemanticHumanEvent, ...]
    session_events: tuple[SemanticHumanEvent, ...]
    current_episode: Episode | None


class HumanWorldModel:
    """Bounded local working context: immediate, recent and session windows."""

    def __init__(
        self,
        immediate_seconds: float = 8.0,
        recent_seconds: float = 300.0,
        maximum_session_events: int = 512,
    ) -> None:
        self.immediate_seconds = immediate_seconds
        self.recent_seconds = recent_seconds
        self.current = HumanUnderstandingState()
        self._events: deque[SemanticHumanEvent] = deque(maxlen=max(16, maximum_session_events))
        self.current_episode: Episode | None = None

    def update(
        self,
        state: HumanUnderstandingState,
        events: tuple[SemanticHumanEvent, ...],
        episode: Episode | None,
    ) -> WorldModelView:
        self.current = state
        self._events.extend(events)
        self.current_episode = episode
        return self.view(state.timestamp)

    def view(self, now: float) -> WorldModelView:
        session = tuple(self._events)
        immediate = tuple(
            event for event in session if event.timestamp >= now - self.immediate_seconds
        )
        recent = tuple(event for event in session if event.timestamp >= now - self.recent_seconds)
        return WorldModelView(self.current, immediate, recent, session, self.current_episode)

    def mark_absent(self, now: float) -> None:
        self.current = replace(
            self.current,
            timestamp=now,
            presence=Presence.ABSENT,
            visibility=0.0,
            pose_confidence=0.0,
        )

    def clear(self) -> None:
        self.current = HumanUnderstandingState()
        self._events.clear()
        self.current_episode = None
