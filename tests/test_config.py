from __future__ import annotations

from pathlib import Path

from vale.common.config import load_config


def test_default_configuration_loads() -> None:
    config = load_config(Path("config/default.yaml"))
    assert config.app.simulation is True
    assert config.motion.pan.minimum_deg < config.motion.pan.neutral_deg
    assert config.motion.pan.neutral_deg < config.motion.pan.maximum_deg
