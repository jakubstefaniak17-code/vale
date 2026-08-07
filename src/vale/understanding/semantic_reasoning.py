from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from vale.understanding.world_model import WorldModelView


class SemanticReasoningProvider(Protocol):
    name: str
    available: bool

    def reason(self, context: WorldModelView) -> Mapping[str, object]: ...


class DisabledSemanticReasoningProvider:
    name = "disabled"
    available = False

    def reason(self, context: WorldModelView) -> Mapping[str, object]:
        del context
        return {}
