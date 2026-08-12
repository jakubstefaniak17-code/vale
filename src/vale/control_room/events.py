from __future__ import annotations

import queue
import time
from dataclasses import dataclass
from threading import RLock
from typing import Any


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    sequence: int
    timestamp: float
    type: str
    payload: dict[str, Any]


class EventSubscription:
    def __init__(self, owner: EventBus, channel: queue.Queue[RuntimeEvent]) -> None:
        self._owner = owner
        self.channel = channel

    def close(self) -> None:
        self._owner.unsubscribe(self.channel)


class EventBus:
    """Bounded in-process event bus; slow UIs can never block cognition."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._subscribers: list[queue.Queue[RuntimeEvent]] = []
        self._sequence = 0

    def publish(self, event_type: str, payload: dict[str, Any]) -> RuntimeEvent:
        with self._lock:
            self._sequence += 1
            event = RuntimeEvent(self._sequence, time.time(), event_type, payload)
            for channel in tuple(self._subscribers):
                try:
                    channel.put_nowait(event)
                except queue.Full:
                    try:
                        channel.get_nowait()
                        channel.put_nowait(event)
                    except (queue.Empty, queue.Full):
                        pass
            return event

    def subscribe(self, capacity: int = 32) -> EventSubscription:
        channel: queue.Queue[RuntimeEvent] = queue.Queue(maxsize=max(2, capacity))
        with self._lock:
            self._subscribers.append(channel)
        return EventSubscription(self, channel)

    def unsubscribe(self, channel: queue.Queue[RuntimeEvent]) -> None:
        with self._lock:
            if channel in self._subscribers:
                self._subscribers.remove(channel)
