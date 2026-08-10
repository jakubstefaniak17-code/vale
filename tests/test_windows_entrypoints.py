from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINTS = {
    "1_INSTALUJ_VALE.bat",
    "2_URUCHOM_VALE.bat",
    "3_SPRAWDZ_VALE.bat",
}


def test_root_has_only_three_clear_windows_entrypoints() -> None:
    assert {path.name for path in ROOT.glob("*.bat")} == ENTRYPOINTS


def test_readme_describes_entrypoints_in_order() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    positions = [readme.index(name) for name in sorted(ENTRYPOINTS)]
    assert positions == sorted(positions)


def test_entrypoints_delegate_to_existing_scripts() -> None:
    expected_targets = {
        "1_INSTALUJ_VALE.bat": ("scripts\\setup_windows.bat", "scripts\\setup_local_ai.bat"),
        "2_URUCHOM_VALE.bat": ("scripts\\run_motion_lab.bat",),
        "3_SPRAWDZ_VALE.bat": ("scripts\\check_installation.bat",),
    }
    for entrypoint, targets in expected_targets.items():
        content = (ROOT / entrypoint).read_text(encoding="utf-8")
        for target in targets:
            assert target in content
