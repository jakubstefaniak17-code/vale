from __future__ import annotations

from vale.face.models import FaceIntent


class FaceIntentArbiter:
    """One owner for privacy/error/listening/thinking/speaking/reaction/idle face intent."""

    def __init__(self) -> None:
        self._intents: dict[str, FaceIntent] = {}

    def submit(self, intent: FaceIntent) -> None:
        self._intents[intent.source] = intent.normalized()

    def clear(self, source: str | None = None) -> None:
        if source is None:
            self._intents.clear()
        else:
            self._intents.pop(source, None)

    def current(self, now: float) -> FaceIntent:
        self._intents = {
            source: intent for source, intent in self._intents.items() if intent.expires_at >= now
        }
        return max(
            self._intents.values(),
            key=lambda intent: (intent.priority, intent.strength),
            default=FaceIntent(expires_at=now + 1.0),
        )
