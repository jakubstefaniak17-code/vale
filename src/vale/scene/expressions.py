from __future__ import annotations

import importlib
from collections import deque
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from vale.scene.models import ExpressionCue, ExpressionEvent, ExpressionObservation


class FacialExpressionProvider(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def observe(self, frame: np.ndarray, timestamp: float) -> ExpressionObservation | None: ...

    def close(self) -> None: ...


class DisabledFacialExpressionProvider:
    name = "disabled"
    available = False

    def observe(self, frame: np.ndarray, timestamp: float) -> ExpressionObservation | None:
        del frame, timestamp
        return None

    def close(self) -> None:
        return None


class MediaPipeBlendshapeProvider:
    """Observable blendshape provider; it deliberately does not label emotions."""

    name = "mediapipe-face-landmarker-blendshapes"

    def __init__(self, model_path: Path) -> None:
        self._landmarker: Any = None
        self._error: str | None = None
        try:
            mediapipe = importlib.import_module("mediapipe")
            options = mediapipe.tasks.vision.FaceLandmarkerOptions(
                base_options=mediapipe.tasks.BaseOptions(model_asset_path=str(model_path)),
                output_face_blendshapes=True,
                output_facial_transformation_matrixes=True,
                num_faces=1,
            )
            self._landmarker = mediapipe.tasks.vision.FaceLandmarker.create_from_options(options)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self._error = str(error)

    @property
    def available(self) -> bool:
        return self._landmarker is not None

    @property
    def error(self) -> str | None:
        return self._error

    def observe(self, frame: np.ndarray, timestamp: float) -> ExpressionObservation | None:
        if self._landmarker is None:
            return None
        mediapipe = importlib.import_module("mediapipe")
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        image = mediapipe.Image(image_format=mediapipe.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect(image)
        if not result.face_blendshapes:
            return None
        values = {
            str(category.category_name): float(category.score)
            for category in result.face_blendshapes[0]
        }
        action_units = action_units_from_blendshapes(values)
        return ExpressionObservation(
            timestamp,
            "face-1",
            cues_from_blendshapes(values),
            action_units,
            confidence=max(values.values(), default=0.0),
            quality=0.8,
            source=self.name,
        )

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None


class ExpressionSmoother:
    """Temporal cue filter. Labels describe visible cues, never inferred emotions."""

    def __init__(self, window_seconds: float = 0.4, minimum_confidence: float = 0.45) -> None:
        self.window_seconds = window_seconds
        self.minimum_confidence = minimum_confidence
        self._history: deque[ExpressionObservation] = deque()
        self._active: dict[tuple[str, ExpressionCue], float] = {}

    def clear(self) -> None:
        self._history.clear()
        self._active.clear()

    def update(self, observation: ExpressionObservation) -> tuple[ExpressionEvent, ...]:
        self._history.append(observation)
        while (
            self._history
            and observation.timestamp - self._history[0].timestamp > self.window_seconds
        ):
            self._history.popleft()
        relevant = [
            item for item in self._history if item.face_track_id == observation.face_track_id
        ]
        if not relevant or observation.quality < 0.35 or observation.occlusion > 0.65:
            return ()
        totals: dict[ExpressionCue, float] = {}
        weights: dict[ExpressionCue, float] = {}
        for item in relevant:
            weight = item.quality * (1.0 - item.occlusion)
            for cue, score in item.candidates.items():
                totals[cue] = totals.get(cue, 0.0) + score * weight
                weights[cue] = weights.get(cue, 0.0) + weight
        output: list[ExpressionEvent] = []
        for cue, total in totals.items():
            score = total / max(0.001, weights[cue])
            key = observation.face_track_id, cue
            if score < self.minimum_confidence:
                self._active.pop(key, None)
                continue
            started = self._active.setdefault(key, relevant[0].timestamp)
            duration = observation.timestamp - started
            if duration < min(0.3, self.window_seconds * 0.75):
                continue
            output.append(
                ExpressionEvent(
                    observation.timestamp,
                    observation.face_track_id,
                    cue,
                    min(score, observation.confidence),
                    duration,
                    min(1.0, score * observation.quality),
                    ("temporally smoothed visible facial cue", observation.source),
                )
            )
        return tuple(sorted(output, key=lambda item: item.confidence, reverse=True))


def cues_from_blendshapes(values: dict[str, float]) -> dict[ExpressionCue, float]:
    """Map MediaPipe blendshapes into conservative, observable facial cues."""

    smile = (values.get("mouthSmileLeft", 0.0) + values.get("mouthSmileRight", 0.0)) / 2.0
    frown = (values.get("mouthFrownLeft", 0.0) + values.get("mouthFrownRight", 0.0)) / 2.0
    eye_wide = (values.get("eyeWideLeft", 0.0) + values.get("eyeWideRight", 0.0)) / 2.0
    squint = (values.get("eyeSquintLeft", 0.0) + values.get("eyeSquintRight", 0.0)) / 2.0
    brow_up = (
        values.get("browInnerUp", 0.0)
        + values.get("browOuterUpLeft", 0.0)
        + values.get("browOuterUpRight", 0.0)
    ) / 3.0
    jaw_open = values.get("jawOpen", 0.0)
    press = (values.get("mouthPressLeft", 0.0) + values.get("mouthPressRight", 0.0)) / 2.0
    surprise_like = (eye_wide + brow_up + jaw_open) / 3.0
    tension_like = (press + squint) / 2.0
    candidates = {
        ExpressionCue.SMILE: smile,
        ExpressionCue.FROWN: frown,
        ExpressionCue.EYES_WIDE: eye_wide,
        ExpressionCue.EYES_NARROWED: squint,
        ExpressionCue.MOUTH_OPEN: jaw_open,
        ExpressionCue.BROW_RAISED: brow_up,
        ExpressionCue.SURPRISE_LIKE: surprise_like,
        ExpressionCue.TENSION_LIKE: tension_like,
    }
    if max(candidates.values(), default=0.0) < 0.35:
        candidates[ExpressionCue.NEUTRAL] = 0.65
    return candidates


def action_units_from_blendshapes(values: Mapping[str, float]) -> dict[str, float]:
    """Documented approximations, not certified FACS measurements."""

    return {
        "AU01_approx_inner_brow_raise": values.get("browInnerUp", 0.0),
        "AU02_approx_outer_brow_raise": (
            values.get("browOuterUpLeft", 0.0) + values.get("browOuterUpRight", 0.0)
        )
        / 2.0,
        "AU12_approx_lip_corner_pull": (
            values.get("mouthSmileLeft", 0.0) + values.get("mouthSmileRight", 0.0)
        )
        / 2.0,
        "AU26_approx_jaw_drop": values.get("jawOpen", 0.0),
    }
