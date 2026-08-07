from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import cv2
import numpy as np

from vale.common.config import VisionConfig
from vale.motion.models import FaceObservation


@dataclass(frozen=True, slots=True)
class FaceDetection:
    x: int
    y: int
    width: int
    height: int
    observation: FaceObservation
    source: str = "face"


class FaceDetector(Protocol):
    def detect_largest(self, frame: np.ndarray) -> FaceDetection | None: ...


def _observation_for_box(
    x: int,
    y: int,
    width: int,
    height: int,
    frame_width: int,
    frame_height: int,
) -> FaceObservation:
    center_x = x + width / 2
    center_y = y + height / 2
    normalized_x = (center_x - frame_width / 2) / (frame_width / 2)
    normalized_y = (center_y - frame_height / 2) / (frame_height / 2)
    return FaceObservation(float(normalized_x), float(normalized_y))


def _mirror_box(
    x: int,
    y: int,
    width: int,
    height: int,
    frame_width: int,
) -> tuple[int, int, int, int]:
    return frame_width - x - width, y, width, height


def _map_rotated_box_to_original(
    box: tuple[int, int, int, int],
    inverse_matrix: np.ndarray,
    frame_width: int,
    frame_height: int,
) -> tuple[int, int, int, int] | None:
    x, y, width, height = box
    corners = np.array(
        [
            [x, y, 1.0],
            [x + width, y, 1.0],
            [x, y + height, 1.0],
            [x + width, y + height, 1.0],
        ],
        dtype=np.float64,
    )
    mapped = corners @ inverse_matrix.T
    minimum_x = int(np.floor(mapped[:, 0].min()))
    maximum_x = int(np.ceil(mapped[:, 0].max()))
    minimum_y = int(np.floor(mapped[:, 1].min()))
    maximum_y = int(np.ceil(mapped[:, 1].max()))

    minimum_x = max(0, min(frame_width - 1, minimum_x))
    maximum_x = max(0, min(frame_width, maximum_x))
    minimum_y = max(0, min(frame_height - 1, minimum_y))
    maximum_y = max(0, min(frame_height, maximum_y))

    mapped_width = maximum_x - minimum_x
    mapped_height = maximum_y - minimum_y
    if mapped_width <= 0 or mapped_height <= 0:
        return None
    return minimum_x, minimum_y, mapped_width, mapped_height


class HaarFaceDetector:
    """Fast frontal detector kept for backwards compatibility."""

    def __init__(self, config: VisionConfig) -> None:
        self._config = config
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"  # type: ignore[attr-defined]
        self._cascade = cv2.CascadeClassifier(cascade_path)
        if self._cascade.empty():
            raise RuntimeError("OpenCV frontal Haar cascade could not be loaded")

    def detect_largest(self, frame: np.ndarray) -> FaceDetection | None:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self._config.equalize_histogram:
            gray = cv2.equalizeHist(gray)
        faces = self._detect(self._cascade, gray, self._config.detection_min_neighbors)
        return self._largest_detection(faces, frame.shape[1], frame.shape[0], "frontal")

    def _detect(
        self,
        cascade: cv2.CascadeClassifier,
        gray: np.ndarray,
        min_neighbors: int,
    ) -> list[tuple[int, int, int, int]]:
        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=self._config.detection_scale_factor,
            minNeighbors=min_neighbors,
            minSize=(self._config.minimum_face_size_px, self._config.minimum_face_size_px),
        )
        return [(int(face[0]), int(face[1]), int(face[2]), int(face[3])) for face in faces]

    @staticmethod
    def _largest_detection(
        boxes: list[tuple[int, int, int, int]],
        frame_width: int,
        frame_height: int,
        source: str,
    ) -> FaceDetection | None:
        if not boxes:
            return None
        x, y, width, height = max(boxes, key=lambda item: item[2] * item[3])
        return FaceDetection(
            x,
            y,
            width,
            height,
            _observation_for_box(x, y, width, height, frame_width, frame_height),
            source,
        )


class MultiViewHaarFaceDetector(HaarFaceDetector):
    """Detects frontal, side-profile and mildly tilted faces.

    The frontal cascade is evaluated first for speed. Profile and rotated views are
    only evaluated when the frontal pass cannot find a target.
    """

    def __init__(self, config: VisionConfig) -> None:
        super().__init__(config)
        alternate_path = cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml"  # type: ignore[attr-defined]
        self._alternate_frontal_cascade = cv2.CascadeClassifier(alternate_path)
        if self._alternate_frontal_cascade.empty():
            raise RuntimeError("OpenCV alternate frontal Haar cascade could not be loaded")

        profile_path = cv2.data.haarcascades + "haarcascade_profileface.xml"  # type: ignore[attr-defined]
        self._profile_cascade = cv2.CascadeClassifier(profile_path)
        if self._profile_cascade.empty():
            raise RuntimeError("OpenCV profile Haar cascade could not be loaded")

    def detect_largest(self, frame: np.ndarray) -> FaceDetection | None:
        frame_height, frame_width = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self._config.equalize_histogram:
            gray = cv2.equalizeHist(gray)

        frontal_boxes = self._detect(
            self._cascade,
            gray,
            self._config.detection_min_neighbors,
        )
        frontal = self._largest_detection(
            frontal_boxes,
            frame_width,
            frame_height,
            "frontal",
        )
        if frontal is not None:
            return frontal

        alternate_boxes = self._detect(
            self._alternate_frontal_cascade,
            gray,
            self._config.detection_min_neighbors,
        )
        alternate = self._largest_detection(
            alternate_boxes,
            frame_width,
            frame_height,
            "frontal-alt2",
        )
        if alternate is not None:
            return alternate

        candidates: list[tuple[tuple[int, int, int, int], str]] = []
        if self._config.enable_profile_detection:
            right_profile = self._detect(
                self._profile_cascade,
                gray,
                self._config.profile_detection_min_neighbors,
            )
            candidates.extend((box, "profile-right") for box in right_profile)

            flipped = cv2.flip(gray, 1)
            left_profile = self._detect(
                self._profile_cascade,
                flipped,
                self._config.profile_detection_min_neighbors,
            )
            candidates.extend(
                (
                    _mirror_box(*box, frame_width),
                    "profile-left",
                )
                for box in left_profile
            )

        if self._config.enable_rotated_detection:
            center = (frame_width / 2.0, frame_height / 2.0)
            for angle in self._config.rotation_angles_deg:
                matrix = cv2.getRotationMatrix2D(center, float(angle), 1.0)
                inverse = cv2.invertAffineTransform(matrix)
                rotated = cv2.warpAffine(
                    gray,
                    matrix,
                    (frame_width, frame_height),
                    flags=cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE,
                )
                rotated_boxes = self._detect(
                    self._cascade,
                    rotated,
                    self._config.rotated_detection_min_neighbors,
                )
                for box in rotated_boxes:
                    mapped = _map_rotated_box_to_original(
                        box,
                        inverse,
                        frame_width,
                        frame_height,
                    )
                    if mapped is not None:
                        candidates.append((mapped, f"tilted-{angle:+g}"))

        if not candidates:
            return None

        box, source = max(candidates, key=lambda item: item[0][2] * item[0][3])
        x, y, width, height = box
        return FaceDetection(
            x,
            y,
            width,
            height,
            _observation_for_box(x, y, width, height, frame_width, frame_height),
            source,
        )


def build_face_detector(config: VisionConfig) -> FaceDetector:
    detector_name = config.detector.strip().lower()
    if detector_name == "haar":
        return HaarFaceDetector(config)
    if detector_name in {"multiview_haar", "multiview-haar"}:
        return MultiViewHaarFaceDetector(config)
    raise ValueError(f"Unsupported face detector: {config.detector}")
