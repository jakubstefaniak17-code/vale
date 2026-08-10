from __future__ import annotations

from pathlib import Path

from vale.app.self_test import run_self_test


def test_self_test_passes_without_hardware_or_gui() -> None:
    messages = run_self_test(Path("config/default.yaml"))
    assert "configuration: OK" in messages
    assert "face detector: OK" in messages
    assert "safe tracker: OK" in messages
    assert "simulated controller: OK" in messages
    assert "face renderer: OK" in messages
    assert "scene understanding core: OK" in messages
