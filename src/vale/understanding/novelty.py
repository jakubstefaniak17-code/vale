from __future__ import annotations

from collections import Counter

from vale.understanding.models import ActionType, SemanticEventType, SemanticHumanEvent


class NoveltyScorer:
    def __init__(self) -> None:
        self._counts: Counter[SemanticEventType] = Counter()
        self._last_at: dict[SemanticEventType, float] = {}

    def score(
        self,
        action: ActionType,
        motion_salience: float,
        events: tuple[SemanticHumanEvent, ...],
        now: float,
    ) -> float:
        if not events:
            return min(0.25, motion_salience * 0.25) if action is not ActionType.UNKNOWN else 0.0
        values: list[float] = []
        for event in events:
            count = self._counts[event.type]
            rarity = 1.0 / (1.0 + count * 0.45)
            previous = self._last_at.get(event.type)
            recency = 1.0 if previous is None else min(1.0, max(0.05, (now - previous) / 20.0))
            social_bonus = (
                0.25
                if event.type
                in {
                    SemanticEventType.USER_WAVED,
                    SemanticEventType.PERSON_ENTERED,
                    SemanticEventType.USER_RETURNED,
                    SemanticEventType.PERSON_LEFT,
                }
                else 0.0
            )
            values.append(
                min(1.0, 0.45 * rarity + 0.25 * recency + 0.2 * motion_salience + social_bonus)
            )
            self._counts[event.type] += 1
            self._last_at[event.type] = now
        return max(values)

    def clear(self) -> None:
        self._counts.clear()
        self._last_at.clear()
