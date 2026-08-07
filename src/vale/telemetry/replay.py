from __future__ import annotations

import csv
from pathlib import Path

from vale.motion.models import FaceObservation


def load_target_replay(path: str | Path) -> list[FaceObservation | None]:
    """Load recorded target geometry for deterministic controller comparisons."""
    observations: list[FaceObservation | None] = []
    with Path(path).open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row.get("target_x", "") == "" or row.get("target_y", "") == "":
                observations.append(None)
            else:
                observations.append(
                    FaceObservation(
                        float(row["target_x"]),
                        float(row["target_y"]),
                        face_size_normalized=float(row.get("face_size", 0.0)),
                        timestamp=float(row["timestamp"]),
                    )
                )
    return observations
