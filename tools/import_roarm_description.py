"""Convert the official RoArm description package into browser-ready VALE assets."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from vale.embodiment.geometry import (  # noqa: E402
    WAVESHARE_DESCRIPTION_REVISION,
    WAVESHARE_DESCRIPTION_SOURCE,
    ArmGeometry,
    RobotDescription,
)

MESH_NAMES = ("base_link.STL", "link1.STL", "link2.STL", "link3.STL")


def build_manifest(description: RobotDescription) -> dict[str, object]:
    geometry = ArmGeometry()
    return {
        "schema": "vale.robot-description.v1",
        "name": "VALE / Waveshare RoArm-M2-S wrist",
        "source": WAVESHARE_DESCRIPTION_SOURCE,
        "source_revision": WAVESHARE_DESCRIPTION_REVISION,
        "license": "MIT (roarm_description package.xml)",
        "units": "metres / radians",
        "root_link": description.root_link,
        "links": [asdict(link) for link in description.links if link.name != "gripper_link"],
        "joints": [asdict(joint) for joint in description.joints],
        "joint_aliases": {
            "base_link_to_link1": "J1",
            "link1_to_link2": "J2",
            "link2_to_link3": "J3",
            "link3_to_gripper_link": "J4",
        },
        "vale_prototype": {
            "display": asdict(geometry.display),
            "display_mount_offset_m": [value / 1000 for value in geometry.display_mount_offset_mm],
            "base_station_m": [value / 1000 for value in geometry.base_station_mm],
            "camera_position_m": [value / 1000 for value in geometry.camera_position_mm],
            "camera_fov_deg": geometry.camera_fov_deg,
        },
        "provenance": geometry.provenance,
    }


def import_package(source_root: Path, destination: Path) -> Path:
    urdf_path = source_root / "urdf" / "roarm_description.urdf"
    mesh_root = source_root / "meshes"
    package_path = source_root / "package.xml"
    missing = [path for path in (urdf_path, package_path) if not path.is_file()]
    missing.extend(mesh_root / name for name in MESH_NAMES if not (mesh_root / name).is_file())
    if missing:
        raise FileNotFoundError("Missing official RoArm assets: " + ", ".join(map(str, missing)))
    description = RobotDescription.from_urdf(urdf_path)
    if len(description.joints) != 4:
        raise ValueError(f"Expected four RoArm joints, found {len(description.joints)}")
    destination.mkdir(parents=True, exist_ok=True)
    for name in MESH_NAMES:
        shutil.copy2(mesh_root / name, destination / name)
    shutil.copy2(urdf_path, destination / "roarm_description.urdf")
    shutil.copy2(package_path, destination / "package.xml")
    manifest = destination / "robot-description.json"
    manifest.write_text(
        json.dumps(build_manifest(description), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "source_root",
        type=Path,
        help="Path to official roarm_description containing urdf/, meshes/ and package.xml",
    )
    parser.add_argument(
        "--destination",
        type=Path,
        default=ROOT / "src" / "vale" / "control_room" / "static" / "assets" / "robot" / "roarm",
    )
    args = parser.parse_args()
    print(import_package(args.source_root, args.destination))


if __name__ == "__main__":
    main()
