from __future__ import annotations

from collections import deque

from vale.perception.models import HumanEvent


class HumanEventBus:
    """Small in-process semantic event bus with per-event cooldown."""

    def __init__(self, cooldown_seconds: float = 0.8, maximum_events: int = 64) -> None:
        self.cooldown_seconds = cooldown_seconds
        self._events: deque[HumanEvent] = deque(maxlen=maximum_events)
        self._last_emitted: dict[tuple[str, str], float] = {}

    def publish(self, event: HumanEvent) -> bool:
        key = (event.person_id, event.type.value)
        last = self._last_emitted.get(key, float("-inf"))
        if event.timestamp - last < self.cooldown_seconds:
            return False
        self._last_emitted[key] = event.timestamp
        self._events.append(event)
        return True

    def drain(self) -> tuple[HumanEvent, ...]:
        events = tuple(self._events)
        self._events.clear()
        return events

    def clear(self) -> None:
        self._events.clear()
        self._last_emitted.clear()
