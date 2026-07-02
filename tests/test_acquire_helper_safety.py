from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_road_accessibility_refuses_manifest_locked_output() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "road_accessibility.py"),
            "--output",
            "data/building_accessibility.json",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "Refusing to overwrite manifest-locked output" in result.stdout + result.stderr


def test_quarantined_viirs_script_is_inert_by_default() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "quarantine" / "construct_viirs_perimeters.py"),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "quarantined" in result.stdout.lower()
