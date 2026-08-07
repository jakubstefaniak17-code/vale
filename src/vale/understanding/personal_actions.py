from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol

from vale.understanding.temporal_features import TemporalFeatures


@dataclass(frozen=True, slots=True)
class PersonalActionExample:
    label: str
    started_at: float
    ended_at: float
    feature_sequence: tuple[TemporalFeatures, ...]


class PersonalActionProvider(Protocol):
    name: str

    def predict(self, sequence: tuple[TemporalFeatures, ...]) -> tuple[str, float]: ...


class PersonalActionDataset:
    """Explicit opt-in geometry dataset; disabled by default and never stores images."""

    def __init__(self, path: str | Path, enabled: bool = False) -> None:
        self.path = Path(path)
        self.enabled = enabled

    def append(self, example: PersonalActionExample) -> bool:
        if not self.enabled:
            return False
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(example), separators=(",", ":")) + "\n")
        return True
