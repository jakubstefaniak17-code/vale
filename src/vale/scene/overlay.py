from __future__ import annotations

import cv2
import numpy as np

from vale.perception.overlay import OverlaySettings
from vale.scene.models import SceneSnapshot, TrackState


def draw_scene_overlay(
    panel: np.ndarray, snapshot: SceneSnapshot, settings: OverlaySettings
) -> np.ndarray:
    height, width = panel.shape[:2]
    if settings.objects:
        for item in snapshot.objects:
            if item.state is TrackState.LOST:
                continue
            x1 = int(item.box.x * width)
            y1 = int(item.box.y * height)
            x2 = int((item.box.x + item.box.width) * width)
            y2 = int((item.box.y + item.box.height) * height)
            cv2.rectangle(panel, (x1, y1), (x2, y2), (100, 220, 120), 2)
            label = f"{item.object_id} {item.confidence:.2f}"
            if settings.depth:
                label += f" {item.depth.value}*"
            cv2.putText(panel, label, (x1, max(18, y1 - 6)), 0, 0.45, (100, 240, 140), 1)
    if settings.pointing:
        for ray in snapshot.pointing:
            ox, oy = int(ray.origin[0] * width), int(ray.origin[1] * height)
            ex = int((ray.origin[0] + ray.direction[0] * 0.35) * width)
            ey = int((ray.origin[1] + ray.direction[1] * 0.35) * height)
            cv2.arrowedLine(panel, (ox, oy), (ex, ey), (230, 180, 70), 2, tipLength=0.12)
    lines: list[str] = []
    if settings.relations:
        lines.append(f"GRAPH nodes={len(snapshot.graph.nodes)} edges={len(snapshot.graph.edges)}")
    if settings.expressions and snapshot.expressions:
        lines.append("CUES " + ", ".join(event.cue.value for event in snapshot.expressions[:2]))
    if snapshot.changes:
        lines.append("CHANGE " + snapshot.changes[-1].description)
    for index, line in enumerate(lines):
        cv2.putText(panel, line, (16, height - 45 - index * 20), 0, 0.45, (220, 210, 90), 1)
    return panel
