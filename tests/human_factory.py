from __future__ import annotations

from vale.perception.models import HumanObservation, Landmark


def human_observation(
    timestamp: float,
    *,
    center_x: float = 0.5,
    center_y: float = 0.56,
    scale: float = 0.7,
    posture: str = "standing",
    left_wrist: tuple[float, float] | None = None,
    right_wrist: tuple[float, float] | None = None,
    walking_phase: float = 0.0,
    include_face: bool = True,
    confidence: float = 0.95,
    left_hand: tuple[Landmark, ...] = (),
    right_hand: tuple[Landmark, ...] = (),
) -> HumanObservation:
    offset = center_x - 0.5
    points: dict[str, Landmark]
    if posture == "sitting":
        points = {
            "left_shoulder": Landmark(0.43 + offset, 0.28),
            "right_shoulder": Landmark(0.57 + offset, 0.28),
            "left_hip": Landmark(0.45 + offset, 0.55),
            "right_hip": Landmark(0.55 + offset, 0.55),
            "left_knee": Landmark(0.32 + offset, 0.55),
            "right_knee": Landmark(0.68 + offset, 0.55),
            "left_ankle": Landmark(0.32 + offset, 0.80),
            "right_ankle": Landmark(0.68 + offset, 0.80),
        }
    else:
        points = {
            "left_shoulder": Landmark(0.43 + offset, 0.25),
            "right_shoulder": Landmark(0.57 + offset, 0.25),
            "left_hip": Landmark(0.46 + offset, 0.52),
            "right_hip": Landmark(0.54 + offset, 0.52),
            "left_knee": Landmark(0.46 + offset, 0.72),
            "right_knee": Landmark(0.54 + offset, 0.72),
            "left_ankle": Landmark(0.46 + offset + walking_phase, 0.94),
            "right_ankle": Landmark(0.54 + offset - walking_phase, 0.94),
        }
    points.update(
        {
            "left_elbow": Landmark(0.38 + offset, 0.42),
            "right_elbow": Landmark(0.62 + offset, 0.42),
            "left_wrist": Landmark(*(left_wrist or (0.36 + offset, 0.57))),
            "right_wrist": Landmark(*(right_wrist or (0.64 + offset, 0.57))),
        }
    )
    if include_face:
        points.update(
            {
                "nose": Landmark(0.5 + offset, 0.13),
                "left_eye": Landmark(0.48 + offset, 0.12),
                "right_eye": Landmark(0.52 + offset, 0.12),
                "left_ear": Landmark(0.45 + offset, 0.14),
                "right_ear": Landmark(0.55 + offset, 0.14),
            }
        )
    return HumanObservation(
        "person-1",
        timestamp,
        confidence,
        center_x,
        center_y,
        scale * 0.55,
        scale,
        scale,
        points,
        left_hand=left_hand,
        right_hand=right_hand,
    )


def pointing_hand(direction: str) -> tuple[Landmark, ...]:
    points = [Landmark(0.5, 0.4) for _ in range(21)]
    points[0] = Landmark(0.5, 0.5, 0.0)
    points[5] = Landmark(0.5, 0.4, 0.0)
    if direction == "left":
        points[8] = Landmark(0.30, 0.40, 0.0)
    elif direction == "right":
        points[8] = Landmark(0.70, 0.40, 0.0)
    else:
        points[8] = Landmark(0.5, 0.4, -0.2)
    for tip, pip in ((12, 10), (16, 14), (20, 18)):
        points[tip] = Landmark(0.50, 0.43)
        points[pip] = Landmark(0.50, 0.43)
    return tuple(points)
