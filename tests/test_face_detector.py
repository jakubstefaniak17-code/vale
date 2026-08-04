from __future__ import annotations

from collections import deque

import cv2
import numpy as np

from vale.common.config import VisionConfig
from vale.vision.face_detector import (
    MultiViewHaarFaceDetector,
    _map_rotated_box_to_original,
    _mirror_box,
    build_face_detector,
)


def vision_config() -> VisionConfig:
    return VisionConfig(
        detector="multiview_haar",
        minimum_face_size_px=40,
        detection_scale_factor=1.1,
        detection_min_neighbors=5,
        profile_detection_min_neighbors=4,
        rotated_detection_min_neighbors=5,
        enable_profile_detection=True,
        enable_rotated_detection=True,
        equalize_histogram=True,
        rotation_angles_deg=(-20.0, 20.0),
    )


def test_mirror_box_maps_flipped_profile_to_original_frame() -> None:
    assert _mirror_box(10, 20, 30, 40, 100) == (60, 20, 30, 40)


def test_rotated_box_identity_mapping_is_preserved() -> None:
    identity = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    assert _map_rotated_box_to_original((10, 20, 30, 40), identity, 100, 100) == (
        10,
        20,
        30,
        40,
    )


def test_multiview_detector_recovers_left_profile_from_flipped_frame() -> None:
    class FakeCascade:
        def __init__(self, results: list[list[tuple[int, int, int, int]]]) -> None:
            self.results = deque(results)

        def detectMultiScale(self, *_args: object, **_kwargs: object) -> np.ndarray:
            result = self.results.popleft() if self.results else []
            return np.array(result, dtype=np.int32)

    detector = object.__new__(MultiViewHaarFaceDetector)
    detector._config = vision_config()
    detector._cascade = FakeCascade([[]])
    detector._alternate_frontal_cascade = FakeCascade([[]])
    detector._profile_cascade = FakeCascade([[], [(10, 20, 30, 40)]])

    frame = np.zeros((100, 100, 3), dtype=np.uint8)
    detection = detector.detect_largest(frame)

    assert detection is not None
    assert detection.source == "profile-left"
    assert (detection.x, detection.y, detection.width, detection.height) == (60, 20, 30, 40)


def test_default_multiview_detector_loads_and_ignores_blank_frame() -> None:
    detector = build_face_detector(vision_config())
    blank = np.zeros((240, 320, 3), dtype=np.uint8)
    assert detector.detect_largest(blank) is None
    assert isinstance(detector, MultiViewHaarFaceDetector)
    assert cv2.data.haarcascades
