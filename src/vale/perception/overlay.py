from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

from vale.perception.models import HumanEvent, HumanObservation, HumanState, Landmark

POSE_CONNECTIONS = (
    ("left_shoulder", "right_shoulder"),
    ("left_shoulder", "left_elbow"),
    ("left_elbow", "left_wrist"),
    ("right_shoulder", "right_elbow"),
    ("right_elbow", "right_wrist"),
    ("left_shoulder", "left_hip"),
    ("right_shoulder", "right_hip"),
    ("left_hip", "right_hip"),
    ("left_hip", "left_knee"),
    ("left_knee", "left_ankle"),
    ("right_hip", "right_knee"),
    ("right_knee", "right_ankle"),
)
HAND_CONNECTIONS = (
    (0, 1),
    (1, 2),
    (2, 3),
    (3, 4),
    (0, 5),
    (5, 6),
    (6, 7),
    (7, 8),
    (5, 9),
    (9, 10),
    (10, 11),
    (11, 12),
    (9, 13),
    (13, 14),
    (14, 15),
    (15, 16),
    (13, 17),
    (17, 18),
    (18, 19),
    (19, 20),
    (0, 17),
)


@dataclass(slots=True)
class OverlaySettings:
    face: bool = True
    pose: bool = True
    hands: bool = True
    events: bool = True
    objects: bool = True
    depth: bool = False
    segmentation: bool = False
    relations: bool = False
    pointing: bool = True
    expressions: bool = True


def draw_human_overlay(
    panel: np.ndarray,
    observation: HumanObservation | None,
    state: HumanState,
    events: tuple[HumanEvent, ...],
    settings: OverlaySettings,
    attention_xy: tuple[float, float] | None = None,
) -> np.ndarray:
    if observation is None:
        cv2.putText(panel, "HUMAN: --", (16, 62), 0, 0.55, (130, 170, 220), 1)
        return panel
    height, width = panel.shape[:2]
    x1 = int((observation.body_center_x - observation.body_width / 2.0) * width)
    y1 = int((observation.body_center_y - observation.body_height / 2.0) * height)
    x2 = int((observation.body_center_x + observation.body_width / 2.0) * width)
    y2 = int((observation.body_center_y + observation.body_height / 2.0) * height)
    cv2.rectangle(panel, (x1, y1), (x2, y2), (210, 170, 50), 2)
    if settings.pose:
        for first_name, second_name in POSE_CONNECTIONS:
            first = observation.point(first_name)
            second = observation.point(second_name)
            if first is not None and second is not None:
                cv2.line(
                    panel,
                    _pixel(first.x, first.y, width, height),
                    _pixel(second.x, second.y, width, height),
                    (80, 210, 240),
                    2,
                )
        for point in observation.landmarks.values():
            if point.confidence >= 0.35:
                cv2.circle(panel, _pixel(point.x, point.y, width, height), 3, (40, 230, 230), -1)
    if settings.hands:
        _draw_hand(panel, observation.left_hand, width, height, (230, 120, 220))
        _draw_hand(panel, observation.right_hand, width, height, (220, 190, 80))
    if settings.face and observation.face_center is not None:
        face = observation.face_center
        cv2.circle(panel, _pixel(face.x, face.y, width, height), 12, (100, 240, 120), 2)
    if attention_xy is not None:
        ax = int((attention_xy[0] + 1.0) * 0.5 * width)
        ay = int((attention_xy[1] + 1.0) * 0.5 * height)
        cv2.drawMarker(panel, (ax, ay), (80, 80, 255), cv2.MARKER_DIAMOND, 18, 2)
    cv2.putText(
        panel,
        f"{observation.person_id}  {state.activity.value}  {state.gesture.value}",
        (16, 62),
        0,
        0.52,
        (235, 220, 150),
        2,
    )
    cv2.putText(
        panel,
        f"pose={observation.confidence:.2f} salience={state.motion_salience:.2f}",
        (16, 86),
        0,
        0.5,
        (220, 220, 220),
        1,
    )
    if settings.events and events:
        label = " | ".join(event.type.value for event in events[-3:])
        cv2.putText(panel, label, (16, 112), 0, 0.46, (120, 220, 250), 1)
    return panel


def draw_mini_skeleton(
    observation: HumanObservation | None,
    state: HumanState,
    width: int = 240,
    height: int = 210,
) -> np.ndarray:
    canvas = np.zeros((height, width, 3), dtype=np.uint8)
    canvas[:] = (25, 28, 34)
    cv2.putText(canvas, "HUMAN PERCEPTION", (10, 20), 0, 0.45, (200, 210, 220), 1)
    if observation is None:
        cv2.putText(canvas, "NO BODY", (70, 110), 0, 0.6, (100, 120, 180), 2)
        return canvas
    for first_name, second_name in POSE_CONNECTIONS:
        first = observation.point(first_name)
        second = observation.point(second_name)
        if first is not None and second is not None:
            cv2.line(
                canvas,
                _pixel(first.x, first.y, width, height),
                _pixel(second.x, second.y, width, height),
                (70, 210, 230),
                2,
            )
    for point in observation.landmarks.values():
        if point.confidence >= 0.35:
            cv2.circle(canvas, _pixel(point.x, point.y, width, height), 3, (100, 240, 130), -1)
    cv2.putText(canvas, state.activity.value, (10, height - 28), 0, 0.5, (230, 220, 130), 1)
    cv2.putText(canvas, state.gesture.value, (10, height - 10), 0, 0.42, (220, 180, 230), 1)
    return canvas


def _draw_hand(
    panel: np.ndarray,
    hand: tuple[Landmark, ...],
    width: int,
    height: int,
    color: tuple[int, int, int],
) -> None:
    if len(hand) < 21:
        return
    for first, second in HAND_CONNECTIONS:
        a = hand[first]
        b = hand[second]
        cv2.line(panel, _pixel(a.x, a.y, width, height), _pixel(b.x, b.y, width, height), color, 1)
    for point in hand:
        cv2.circle(panel, _pixel(point.x, point.y, width, height), 2, color, -1)


def _pixel(x: float, y: float, width: int, height: int) -> tuple[int, int]:
    return int(max(0.0, min(1.0, x)) * width), int(max(0.0, min(1.0, y)) * height)
