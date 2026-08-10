from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from vale.scene.models import Evidence, EvidenceType


@dataclass(frozen=True, slots=True)
class FusedClaim:
    claim: str
    confidence: float
    evidence: tuple[Evidence, ...]
    status: str


class EvidenceFusion:
    """Conservative evidence combiner; semantic models cannot invent physical actions."""

    PHYSICAL_CLAIMS = {"touching", "holding", "object_near_face", "object_near_mouth"}
    FORBIDDEN_UNOBSERVED = {"drinking", "eating", "owns", "belongs_to"}

    def fuse(self, evidence: tuple[Evidence, ...], now: float) -> tuple[FusedClaim, ...]:
        relevant = [item for item in evidence if item.relevant_at(now)]
        grouped: defaultdict[str, list[Evidence]] = defaultdict(list)
        for item in relevant:
            normalized = item.claim.casefold().strip()
            if normalized in self.FORBIDDEN_UNOBSERVED:
                continue
            grouped[normalized].append(item)
        output: list[FusedClaim] = []
        for claim, items in grouped.items():
            sources = {item.source for item in items}
            types = {item.type for item in items}
            physical_support = bool(
                types.intersection(
                    {EvidenceType.DEPTH, EvidenceType.TRACK, EvidenceType.TEMPORAL_RULE}
                )
            )
            if claim in self.PHYSICAL_CLAIMS and not physical_support:
                output.append(FusedClaim(claim, 0.0, tuple(items), "unsupported"))
                continue
            confidence = 1.0
            for item in items:
                confidence *= 1.0 - max(0.0, min(0.95, item.confidence))
            confidence = 1.0 - confidence
            if len(sources) == 1:
                confidence *= 0.82
            output.append(FusedClaim(claim, min(0.98, confidence), tuple(items), "supported"))
        return tuple(sorted(output, key=lambda item: item.confidence, reverse=True))
