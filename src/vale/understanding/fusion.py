from __future__ import annotations

from vale.understanding.models import ActionType, RecognizedAction, SemanticInference


class SemanticFusion:
    """Explicit source-weighted fusion that preserves material conflicts."""

    def fuse(self, action: RecognizedAction, vision: SemanticInference) -> SemanticInference:
        if vision.action == "UNKNOWN" or vision.confidence <= 0.0:
            if action.type is ActionType.HAND_TO_MOUTH:
                return SemanticInference(
                    "POSSIBLE_DRINKING_OR_EATING",
                    action.confidence * 0.75,
                    action.evidence,
                    {
                        "POSSIBLE_DRINKING": action.confidence * 0.7,
                        "POSSIBLE_EATING": action.confidence * 0.65,
                    },
                    uncertainty="high",
                )
            return SemanticInference()
        temporal_candidate = self._semantic_candidate(action.type)
        if temporal_candidate is None:
            return vision
        temporal_score = action.confidence * 0.72
        vision_score = vision.confidence * 0.95
        if temporal_candidate == vision.action:
            fused = 1.0 - (1.0 - temporal_score) * (1.0 - vision_score)
            return SemanticInference(
                vision.action,
                min(0.98, fused),
                action.evidence + vision.evidence,
                {vision.action: min(0.98, fused)},
                vision.object_name,
                "low",
            )
        if temporal_score >= 0.55 and vision_score >= 0.55:
            return SemanticInference(
                "UNKNOWN",
                0.0,
                action.evidence + vision.evidence,
                {vision.action: vision_score, temporal_candidate: temporal_score},
                vision.object_name,
                "conflict",
            )
        return (
            vision
            if vision_score > temporal_score
            else SemanticInference(
                temporal_candidate,
                temporal_score,
                action.evidence,
                {temporal_candidate: temporal_score},
                uncertainty="medium",
            )
        )

    @staticmethod
    def _semantic_candidate(action: ActionType) -> str | None:
        return {
            ActionType.DRINKING_MOTION: "DRINKING",
            ActionType.EATING_MOTION: "EATING",
            ActionType.USING_PHONE_MOTION: "PHONE_USE",
            ActionType.HAND_TO_MOUTH: "POSSIBLE_DRINKING_OR_EATING",
        }.get(action)
