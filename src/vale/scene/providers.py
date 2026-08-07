from __future__ import annotations

import importlib
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from vale.scene.models import BoundingBox, ObjectDetection, RelativeDepth


class ObjectDetectorProvider(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[ObjectDetection, ...]: ...

    def close(self) -> None: ...


class DepthProvider(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def classify(
        self, frame: np.ndarray, detections: Sequence[ObjectDetection]
    ) -> tuple[ObjectDetection, ...]: ...

    def close(self) -> None: ...


class SegmentationProvider(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def segment(
        self, frame: np.ndarray, boxes: Sequence[BoundingBox]
    ) -> tuple[np.ndarray, ...]: ...

    def close(self) -> None: ...


class DisabledObjectDetector:
    name = "disabled"
    available = False

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[ObjectDetection, ...]:
        del frame, timestamp
        return ()

    def close(self) -> None:
        return None


class DisabledDepthProvider:
    name = "disabled"
    available = False

    def classify(
        self, frame: np.ndarray, detections: Sequence[ObjectDetection]
    ) -> tuple[ObjectDetection, ...]:
        del frame
        return tuple(detections)

    def close(self) -> None:
        return None


class DisabledSegmentationProvider:
    name = "disabled"
    available = False

    def segment(self, frame: np.ndarray, boxes: Sequence[BoundingBox]) -> tuple[np.ndarray, ...]:
        del frame, boxes
        return ()

    def close(self) -> None:
        return None


class ApproximateRelativeDepthProvider:
    """Explicit fallback: apparent size produces ordinal depth, never metres."""

    name = "apparent-size-relative-depth"
    available = True

    def classify(
        self, frame: np.ndarray, detections: Sequence[ObjectDetection]
    ) -> tuple[ObjectDetection, ...]:
        del frame
        output: list[ObjectDetection] = []
        for detection in detections:
            area = detection.box.area
            depth = (
                RelativeDepth.VERY_NEAR
                if area >= 0.32
                else RelativeDepth.NEAR
                if area >= 0.14
                else RelativeDepth.MID
                if area >= 0.045
                else RelativeDepth.FAR
                if area >= 0.012
                else RelativeDepth.BACKGROUND
            )
            output.append(
                ObjectDetection(
                    detection.timestamp,
                    detection.label,
                    detection.confidence,
                    detection.box,
                    detection.provider,
                    depth,
                    min(0.45, detection.confidence * 0.45),
                    self.name,
                )
            )
        return tuple(output)

    def close(self) -> None:
        return None


class MediaPipeObjectDetector:
    """Lazy MediaPipe Tasks detector; no model is loaded until this object is created."""

    name = "mediapipe-efficientdet-lite0"

    def __init__(
        self,
        model_path: Path,
        minimum_confidence: float = 0.35,
        category_allowlist: Sequence[str] = (),
    ) -> None:
        self._detector: Any = None
        self._error: str | None = None
        self._allowlist = {value.casefold() for value in category_allowlist}
        try:
            mediapipe = importlib.import_module("mediapipe")
            base_options = mediapipe.tasks.BaseOptions(model_asset_path=str(model_path))
            options = mediapipe.tasks.vision.ObjectDetectorOptions(
                base_options=base_options,
                score_threshold=minimum_confidence,
                max_results=20,
            )
            self._detector = mediapipe.tasks.vision.ObjectDetector.create_from_options(options)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            self._error = str(error)

    @property
    def available(self) -> bool:
        return self._detector is not None

    @property
    def error(self) -> str | None:
        return self._error

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[ObjectDetection, ...]:
        if self._detector is None:
            return ()
        mediapipe = importlib.import_module("mediapipe")
        rgb = np.ascontiguousarray(frame[:, :, ::-1])
        image = mediapipe.Image(image_format=mediapipe.ImageFormat.SRGB, data=rgb)
        result = self._detector.detect(image)
        height, width = frame.shape[:2]
        detections: list[ObjectDetection] = []
        for item in result.detections:
            if not item.categories:
                continue
            category = item.categories[0]
            label = str(category.category_name or "unknown").casefold()
            if self._allowlist and label not in self._allowlist:
                continue
            box = item.bounding_box
            detections.append(
                ObjectDetection(
                    timestamp,
                    label,
                    float(category.score),
                    BoundingBox(
                        max(0.0, float(box.origin_x) / width),
                        max(0.0, float(box.origin_y) / height),
                        min(1.0, float(box.width) / width),
                        min(1.0, float(box.height) / height),
                    ),
                    self.name,
                )
            )
        return tuple(detections)

    def close(self) -> None:
        if self._detector is not None:
            self._detector.close()
            self._detector = None


DEFAULT_OBJECT_CLASSES = (
    "person",
    "chair",
    "couch",
    "sofa",
    "dining table",
    "table",
    "desk",
    "tv",
    "monitor",
    "laptop",
    "keyboard",
    "mouse",
    "cell phone",
    "phone",
    "cup",
    "bottle",
    "book",
    "door",
    "lamp",
    "remote",
    "backpack",
    "handbag",
    "bag",
    "potted plant",
    "plant",
)
