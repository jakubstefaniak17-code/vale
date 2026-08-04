from __future__ import annotations

from pathlib import Path


DEFAULT_CAMERA_SELECTION_PATH = Path(".vale-camera-index")


def read_camera_index(path: Path = DEFAULT_CAMERA_SELECTION_PATH) -> int | None:
    if not path.exists():
        return None
    raw = path.read_text(encoding="utf-8").strip()
    try:
        index = int(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid saved camera index in {path}: {raw!r}") from exc
    if index < 0:
        raise ValueError(f"Saved camera index in {path} must not be negative")
    return index


def save_camera_index(
    camera_index: int,
    path: Path = DEFAULT_CAMERA_SELECTION_PATH,
) -> None:
    if camera_index < 0:
        raise ValueError("camera_index must not be negative")
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(f"{camera_index}\n", encoding="utf-8")
    temporary.replace(path)
