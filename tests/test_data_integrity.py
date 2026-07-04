from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "MANIFEST.sha256"
LA2025_MANIFEST = ROOT / "data" / "MANIFEST-la2025.sha256"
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


def manifest_entries_for(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel_path = line.split(maxsplit=1)
        entries[rel_path] = digest
    return entries


def full_data_available() -> bool:
    if not MANIFEST.exists():
        return False
    return all((ROOT / rel_path).exists() for rel_path in manifest_entries())


def manifest_data_available(path: Path) -> bool:
    if not path.exists():
        return False
    return all((ROOT / rel_path).exists() for rel_path in manifest_entries_for(path))


def load_acquire_verify_module():
    path = ROOT / "scripts" / "acquire_verify.py"
    spec = importlib.util.spec_from_file_location("acquire_verify_for_test", path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_manifest_exists_and_parses() -> None:
    assert MANIFEST.exists()
    entries = manifest_entries()

    assert len(entries) == 97
    assert all(len(digest) == 64 for digest in entries.values())
    assert all(rel_path.startswith("data/") for rel_path in entries)


def test_key_inputs_are_listed_in_manifest() -> None:
    entries = manifest_entries()

    assert KEY_INPUTS <= set(entries)


def test_la2025_manifest_parses_when_present() -> None:
    if not LA2025_MANIFEST.exists():
        pytest.skip("LA 2025 manifest is absent until acquisition is run")

    entries = manifest_entries_for(LA2025_MANIFEST)

    assert entries
    assert all(len(digest) == 64 for digest in entries.values())
    assert all(rel_path.startswith("data/external/la2025/") for rel_path in entries)


def test_acquire_verify_accepts_la2025_manifest_when_present() -> None:
    if not LA2025_MANIFEST.exists():
        pytest.skip("LA 2025 manifest is absent until acquisition is run")
    if not manifest_data_available(LA2025_MANIFEST):
        pytest.skip("LA 2025 locked data files are absent")

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire_verify.py"),
            "--manifest",
            str(LA2025_MANIFEST),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_acquire_verify_fails_when_nested_audit_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_acquire_verify_module()

    monkeypatch.setattr(
        module,
        "audit_data_layer",
        lambda entries, *, quick: {"status": "error", "error": "synthetic audit failure"},
    )

    report = module.verify_entries([], quick=False)

    assert report["audit"]["status"] == "error"
    assert report["passed"] is False


def test_acquire_verify_fails_when_raster_sample_error_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_acquire_verify_module()

    monkeypatch.setattr(
        module,
        "audit_dins_ground_truth",
        lambda: {"status": "reported"},
    )
    monkeypatch.setattr(
        module,
        "audit_rasters",
        lambda entries: [{"path": "data/example.tif", "sample_error": "synthetic read failure"}],
    )

    report = module.verify_entries([], quick=False)

    assert report["passed"] is False
    assert report["audit"]["status"] == "error"
    assert report["audit"]["errors"] == [
        {"path": "data/example.tif", "sample_error": "synthetic read failure"}
    ]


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


@pytest.mark.skipif(not full_data_available(), reason="locked data files are absent")
def test_acquire_verify_reports_signed_data_audit_findings() -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "acquire_verify.py"), "--json"],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    dins = report["audit"]["dins_ground_truth"]
    canopy = next(
        raster
        for raster in report["audit"]["raster_checks"]
        if raster["path"] == "data/external/nlcd/tree_canopy_cover.tif"
    )
    fbfm40 = next(
        raster
        for raster in report["audit"]["raster_checks"]
        if raster["path"] == "data/external/landfire/fbfm40.tif"
    )

    assert dins["total_rows"] == 23653
    assert dins["included_rows"] == 23624
    assert dins["excluded_rows"] == 29
    assert dins["incident_name_counts"]["Happy Camp Complex"] == 29
    assert canopy["nodata"] == 0.0
    assert canopy["nodata_hits"] == 2462
    assert fbfm40["nodata"] == 32767.0
    assert not report["audit"]["errors"]
    assert all(not raster["sample_error"] for raster in report["audit"]["raster_checks"])
    excluded = {
        raster["path"]: raster["reason"]
        for raster in report["audit"]["excluded_raster_sample_scope"]
    }
    assert "data/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif" in excluded
    assert "partial NAIP source tile" in excluded[
        "data/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif"
    ]
