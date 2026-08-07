from __future__ import annotations

from vale.scene.models import (
    GraphNode,
    NodeType,
    RelationType,
    RelativeDepth,
    SceneGraph,
    SceneObject,
    SceneRelation,
    SceneZone,
    TrackState,
)
from vale.scene.tracking import intersection_over_union

_DEPTH_ORDER = {
    RelativeDepth.VERY_NEAR: 0,
    RelativeDepth.NEAR: 1,
    RelativeDepth.MID: 2,
    RelativeDepth.FAR: 3,
    RelativeDepth.BACKGROUND: 4,
    RelativeDepth.UNKNOWN: 2,
}


def default_zones() -> tuple[SceneZone, ...]:
    from vale.scene.models import BoundingBox

    return (
        SceneZone("left", "left field", BoundingBox(0.0, 0.0, 0.34, 1.0), 1.0),
        SceneZone("front", "front field", BoundingBox(0.34, 0.0, 0.32, 1.0), 1.0),
        SceneZone("right", "right field", BoundingBox(0.66, 0.0, 0.34, 1.0), 1.0),
    )


class SceneGraphBuilder:
    def build(
        self,
        objects: tuple[SceneObject, ...],
        timestamp: float,
        person_ids: tuple[str, ...] = (),
        zones: tuple[SceneZone, ...] | None = None,
        extra_edges: tuple[SceneRelation, ...] = (),
    ) -> SceneGraph:
        active = tuple(item for item in objects if item.state is not TrackState.LOST)
        used_zones = default_zones() if zones is None else zones
        nodes = [
            GraphNode(item.object_id, NodeType.OBJECT, item.label, item.confidence)
            for item in active
        ]
        nodes.extend(
            GraphNode(person_id, NodeType.PERSON, "person", 1.0) for person_id in person_ids
        )
        nodes.extend(
            GraphNode(zone.zone_id, NodeType.ZONE, zone.label, zone.confidence)
            for zone in used_zones
        )
        edges: list[SceneRelation] = list(extra_edges)
        for item in active:
            edges.append(
                SceneRelation(item.object_id, item.zone_id, RelationType.INSIDE, 0.95, timestamp)
            )
        for index, left in enumerate(active):
            for right in active[index + 1 :]:
                edges.extend(self._pair(left, right, timestamp))
        return SceneGraph(timestamp, tuple(nodes), tuple(edges))

    @staticmethod
    def _pair(left: SceneObject, right: SceneObject, timestamp: float) -> tuple[SceneRelation, ...]:
        lx, ly = left.box.center
        rx, ry = right.box.center
        relations: list[SceneRelation] = []
        horizontal = RelationType.LEFT_OF if lx < rx else RelationType.RIGHT_OF
        relations.append(SceneRelation(left.object_id, right.object_id, horizontal, 0.8, timestamp))
        vertical = RelationType.ABOVE if ly < ry else RelationType.BELOW
        relations.append(SceneRelation(left.object_id, right.object_id, vertical, 0.75, timestamp))
        if intersection_over_union(left.box, right.box) > 0.1:
            relations.append(
                SceneRelation(
                    left.object_id, right.object_id, RelationType.OVERLAPPING, 0.85, timestamp
                )
            )
        depth_delta = _DEPTH_ORDER[left.depth] - _DEPTH_ORDER[right.depth]
        if depth_delta <= -1:
            relations.append(
                SceneRelation(
                    left.object_id, right.object_id, RelationType.IN_FRONT_OF, 0.65, timestamp
                )
            )
        elif depth_delta >= 1:
            relations.append(
                SceneRelation(left.object_id, right.object_id, RelationType.BEHIND, 0.65, timestamp)
            )
        distance = abs(lx - rx) + abs(ly - ry)
        proximity = RelationType.NEAR if distance < 0.35 else RelationType.FAR
        relations.append(SceneRelation(left.object_id, right.object_id, proximity, 0.7, timestamp))
        return tuple(relations)
