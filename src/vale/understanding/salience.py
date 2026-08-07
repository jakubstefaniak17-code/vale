from __future__ import annotations

from vale.understanding.models import ActionType, SemanticEventType, SemanticHumanEvent


class SocialSalienceScorer:
    _EVENT_WEIGHTS = {
        SemanticEventType.USER_WAVED: 1.0,
        SemanticEventType.USER_POINTED: 0.88,
        SemanticEventType.USER_APPROACHED_VALE: 0.85,
        SemanticEventType.USER_RETURNED: 0.82,
        SemanticEventType.PERSON_ENTERED: 0.72,
        SemanticEventType.PERSON_LEFT: 0.7,
        SemanticEventType.USER_STOOD_UP: 0.58,
        SemanticEventType.USER_STARTED_WALKING: 0.5,
        SemanticEventType.DESK_ACTIVITY: 0.05,
    }

    def score(self, action: ActionType, events: tuple[SemanticHumanEvent, ...]) -> float:
        event_value = max(
            (self._EVENT_WEIGHTS.get(event.type, 0.25) for event in events), default=0.0
        )
        action_value = {
            ActionType.WAVING: 1.0,
            ActionType.POINTING: 0.88,
            ActionType.REACHING: 0.55,
            ActionType.WORKING_AT_DESK_MOTION: 0.03,
            ActionType.TYPING_MOTION: 0.02,
            ActionType.IDLE: 0.0,
        }.get(action, 0.15)
        return max(event_value, action_value)
