from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any, Protocol

import cv2
import numpy as np

from vale.perception.models import CoordinateSpace, Landmark, RawHumanDetection

if TYPE_CHECKING:
    from vale.common.config import PerceptionConfig

_LOGGER = logging.getLogger(__name__)

POSE_LANDMARK_NAMES = (
    "nose",
    "left_eye_inner",
    "left_eye",
    "left_eye_outer",
    "right_eye_inner",
    "right_eye",
    "right_eye_outer",
    "left_ear",
    "right_ear",
    "mouth_left",
    "mouth_right",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_pinky",
    "right_pinky",
    "left_index",
    "right_index",
    "left_thumb",
    "right_thumb",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
    "left_heel",
    "right_heel",
    "left_foot_index",
    "right_foot_index",
)


class HumanPoseProvider(Protocol):
    name: str
    available: bool
    last_pose_latency_ms: float
    last_hand_latency_ms: float
    error: str | None

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[RawHumanDetection, ...]: ...

    def close(self) -> None: ...


class UnavailableHumanPoseProvider:
    name = "unavailable"
    available = False
    last_pose_latency_ms = 0.0
    last_hand_latency_ms = 0.0

    def __init__(self, error: str = "Human pose provider is unavailable") -> None:
        self.error: str | None = error

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[RawHumanDetection, ...]:
        del frame, timestamp
        return ()

    def close(self) -> None:
        return None


class MediaPipeTasksProvider:
    """Local MediaPipe Pose + Hand Tasks backend for Windows/Python 3.12."""

    name = "mediapipe_tasks"
    available = True
    error: str | None = None

    def __init__(
        self,
        pose_model_path: str | Path,
        hand_model_path: str | Path,
        maximum_people: int = 2,
        minimum_confidence: float = 0.5,
    ) -> None:
        import mediapipe as mp

        pose_path = Path(pose_model_path)
        hand_path = Path(hand_model_path)
        if not pose_path.is_file():
            raise FileNotFoundError(f"Missing pose model: {pose_path}")
        if not hand_path.is_file():
            raise FileNotFoundError(f"Missing hand model: {hand_path}")
        self._mp = mp
        self._last_timestamp_ms = -1
        self.last_pose_latency_ms = 0.0
        self.last_hand_latency_ms = 0.0
        pose_options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(pose_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=max(1, maximum_people),
            min_pose_detection_confidence=minimum_confidence,
            min_pose_presence_confidence=minimum_confidence,
            min_tracking_confidence=minimum_confidence,
        )
        hand_options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(hand_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=max(2, maximum_people * 2),
            min_hand_detection_confidence=minimum_confidence,
            min_hand_presence_confidence=minimum_confidence,
            min_tracking_confidence=minimum_confidence,
        )
        self._pose = mp.tasks.vision.PoseLandmarker.create_from_options(pose_options)
        self._hands = mp.tasks.vision.HandLandmarker.create_from_options(hand_options)

    def detect(self, frame: np.ndarray, timestamp: float) -> tuple[RawHumanDetection, ...]:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        timestamp_ms = max(self._last_timestamp_ms + 1, int(timestamp * 1000.0))
        self._last_timestamp_ms = timestamp_ms
        started = time.perf_counter()
        pose_result = self._pose.detect_for_video(image, timestamp_ms)
        self.last_pose_latency_ms = (time.perf_counter() - started) * 1000.0
        started = time.perf_counter()
        hand_result = self._hands.detect_for_video(image, timestamp_ms)
        self.last_hand_latency_ms = (time.perf_counter() - started) * 1000.0
        left_hand, right_hand = self._hands_from_result(hand_result)
        detections: list[RawHumanDetection] = []
        world_sets = pose_result.pose_world_landmarks
        for index, pose in enumerate(pose_result.pose_landmarks):
            landmarks = {
                name: _landmark(point, CoordinateSpace.NORMALIZED_IMAGE)
                for name, point in zip(POSE_LANDMARK_NAMES, pose, strict=False)
            }
            world_pose = world_sets[index] if index < len(world_sets) else []
            world_landmarks = {
                name: _landmark(point, CoordinateSpace.WORLD_METERS)
                for name, point in zip(POSE_LANDMARK_NAMES, world_pose, strict=False)
            }
            core = [
                landmarks[name].confidence
                for name in (
                    "left_shoulder",
                    "right_shoulder",
                    "left_hip",
                    "right_hip",
                    "left_knee",
                    "right_knee",
                )
                if name in landmarks
            ]
            confidence = sum(core) / len(core) if core else 0.0
            detections.append(
                RawHumanDetection(
                    timestamp,
                    confidence,
                    landmarks,
                    world_landmarks,
                    left_hand,
                    right_hand,
                )
            )
        return tuple(detections)

    def close(self) -> None:
        self._pose.close()
        self._hands.close()

    @staticmethod
    def _hands_from_result(result: Any) -> tuple[tuple[Landmark, ...], tuple[Landmark, ...]]:
        left: tuple[Landmark, ...] = ()
        right: tuple[Landmark, ...] = ()
        for index, hand in enumerate(result.hand_landmarks):
            converted = tuple(_landmark(point, CoordinateSpace.NORMALIZED_IMAGE) for point in hand)
            category = result.handedness[index][0] if index < len(result.handedness) else None
            label = "" if category is None else str(category.category_name).lower()
            if label == "left":
                left = converted
            elif label == "right":
                right = converted
        return left, right


def build_human_pose_provider(config: PerceptionConfig) -> HumanPoseProvider:
    if not config.enabled:
        return UnavailableHumanPoseProvider("Human perception disabled in configuration")
    if config.provider != "mediapipe_tasks":
        return UnavailableHumanPoseProvider(f"Unsupported human pose provider: {config.provider}")
    try:
        return MediaPipeTasksProvider(
            config.pose_model_path,
            config.hand_model_path,
            config.maximum_people,
            config.minimum_confidence,
        )
    except (ImportError, FileNotFoundError, RuntimeError, ValueError) as exc:
        message = f"Human perception unavailable; V0 face tracking remains active: {exc}"
        _LOGGER.warning(message)
        return UnavailableHumanPoseProvider(message)


def _landmark(point: Any, space: CoordinateSpace) -> Landmark:
    visibility = float(getattr(point, "visibility", 1.0) or 0.0)
    presence = float(getattr(point, "presence", 1.0) or 0.0)
    return Landmark(
        float(point.x),
        float(point.y),
        float(getattr(point, "z", 0.0)),
        visibility,
        presence,
        space,
    )
