from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "MANIFEST.sha256"
KEY_INPUTS = {
    "data/processed/camp_fire_final.geojson",
    "data/raw/camp_fire_full_with_addresses.csv",
}


def manifest_entries() -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel_path = line.split(maxsplit=1)
        entries[rel_path] = digest
    return entries


def full_data_available() -> bool:
    if not MANIFEST.exists():
        return False
    return all((ROOT / rel_path).exists() for rel_path in manifest_entries())


def test_manifest_exists_and_parses() -> None:
    assert MANIFEST.exists()
    entries = manifest_entries()

    assert len(entries) == 97
    assert all(len(digest) == 64 for digest in entries.values())
    assert all(rel_path.startswith("data/") for rel_path in entries)


def test_key_inputs_are_listed_in_manifest() -> None:
    entries = manifest_entries()

    assert KEY_INPUTS <= set(entries)


@pytest.mark.skipif(not full_data_available(), reason="locked data files are absent")
def test_acquire_verify_quick_passes_when_data_is_present() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "acquire_verify.py"), "--quick"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(not full_data_available(), reason="locked data files are absent")
def test_acquire_verify_full_hash_passes_when_data_is_present() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "acquire_verify.py")],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0, result.stdout + result.stderr
