from __future__ import annotations

from pathlib import Path

import pytest

from vale.vision.camera_selection import read_camera_index, save_camera_index


def test_save_and_read_camera_index(tmp_path: Path) -> None:
    selection_path = tmp_path / ".vale-camera-index"
    save_camera_index(2, selection_path)
    assert read_camera_index(selection_path) == 2


def test_missing_camera_selection_returns_none(tmp_path: Path) -> None:
    assert read_camera_index(tmp_path / "missing") is None


def test_invalid_camera_selection_is_rejected(tmp_path: Path) -> None:
    selection_path = tmp_path / ".vale-camera-index"
    selection_path.write_text("Creative Live!Cam\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid saved camera index"):
        read_camera_index(selection_path)
