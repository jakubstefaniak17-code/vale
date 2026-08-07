from __future__ import annotations

from typing import Protocol

from vale.perception.models import HumanEvent, HumanState


class SceneUnderstandingProvider(Protocol):
    """Future semantic provider; intentionally absent from the real-time control loop."""

    def interpret(self, state: HumanState, events: tuple[HumanEvent, ...]) -> str | None: ...
