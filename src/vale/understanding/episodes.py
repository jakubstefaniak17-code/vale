from __future__ import annotations

from collections import Counter, deque

from vale.understanding.models import Episode, SemanticEventType, SemanticHumanEvent


class EpisodeBuilder:
    """Groups event sequences into compact structural episodes without an LLM."""

    def __init__(self, timeout_seconds: float = 120.0, maximum_closed: int = 32) -> None:
        self.timeout_seconds = max(5.0, timeout_seconds)
        self._counter = 0
        self.current: Episode | None = None
        self.closed: deque[Episode] = deque(maxlen=max(1, maximum_closed))

    def update(self, events: tuple[SemanticHumanEvent, ...], now: float) -> Episode | None:
        if self.current is not None and now - self._last_time(self.current) >= self.timeout_seconds:
            self._close(now, "episode timed out")
        for event in events:
            if self.current is None:
                self._counter += 1
                self.current = Episode(
                    f"episode-{self._counter:04d}",
                    event.person_id,
                    event.timestamp,
                    None,
                    (),
                    "UNKNOWN",
                    "",
                    0.0,
                )
            assert self.current is not None
            combined = self.current.events + (event,)
            self.current = Episode(
                self.current.episode_id,
                self.current.person_id,
                self.current.started_at,
                None,
                combined,
                self._dominant(combined),
                self._summary(combined, False),
                sum(item.confidence for item in combined) / len(combined),
            )
            if event.type is SemanticEventType.PERSON_LEFT:
                self._close(event.timestamp, self._summary(combined, True))
        return self.current

    def clear(self) -> None:
        self.current = None
        self.closed.clear()

    def _close(self, now: float, summary: str) -> None:
        if self.current is None:
            return
        closed = Episode(
            self.current.episode_id,
            self.current.person_id,
            self.current.started_at,
            now,
            self.current.events,
            self.current.dominant_activity,
            summary,
            self.current.confidence,
            self.current.source,
            False,
        )
        self.closed.append(closed)
        self.current = None

    @staticmethod
    def _last_time(episode: Episode) -> float:
        return episode.events[-1].timestamp if episode.events else episode.started_at

    @staticmethod
    def _dominant(events: tuple[SemanticHumanEvent, ...]) -> str:
        counts = Counter(
            event.type.value
            for event in events
            if event.type
            not in {
                SemanticEventType.PERSON_ENTERED,
                SemanticEventType.PERSON_LEFT,
                SemanticEventType.USER_RETURNED,
            }
        )
        return counts.most_common(1)[0][0] if counts else "PRESENCE"

    @staticmethod
    def _summary(events: tuple[SemanticHumanEvent, ...], closed: bool) -> str:
        types = tuple(event.type for event in events)
        if (
            closed
            and SemanticEventType.DESK_ACTIVITY in types
            and (
                SemanticEventType.USER_STOOD_UP in types
                or SemanticEventType.USER_STARTED_WALKING in types
            )
        ):
            return "possible desk session interruption (inference)"
        trail = " -> ".join(event.value for event in types[-6:])
        return f"structural event sequence: {trail}"
