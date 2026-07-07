from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from src.data_paths import legacy_relpath, resolve_data_path, resolve_manifest_path


ROOT = Path(__file__).resolve().parents[1]
# Dual-layout (ADR-001 M2): event-pack manifests first, legacy fallback.
MANIFEST = resolve_manifest_path("camp2018")
LA2025_MANIFEST = resolve_manifest_path("la2025")
KEY_INPUTS = {
    "data/processed/camp_fire_final.geojson",
    "data/raw/camp_fire_full_with_addresses.csv",
}


def legacy_form(rel_path: str) -> str:
    """Normalize a manifest entry to its legacy-form repo path."""
    return "data/" + legacy_relpath(rel_path)


def manifest_entries() -> dict[str, str]:
    return manifest_entries_for(MANIFEST)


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
    return all(resolve_data_path(rel_path).exists() for rel_path in manifest_entries())


def manifest_data_available(path: Path) -> bool:
    if not path.exists():
        return False
    return all(resolve_data_path(rel_path).exists() for rel_path in manifest_entries_for(path))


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


def test_camp_manifest_entries_belong_to_camp2018() -> None:
    """In the events layout every camp entry must live inside its own pack."""
    entries = manifest_entries()
    if MANIFEST.parent.name != "camp2018":
        pytest.skip("legacy layout: entries are flat data/ paths by construction")
    assert all(rel_path.startswith("data/events/camp2018/") for rel_path in entries)


def test_key_inputs_are_listed_in_manifest() -> None:
    entries = manifest_entries()

    assert KEY_INPUTS <= {legacy_form(rel_path) for rel_path in entries}


def test_la2025_manifest_parses_when_present() -> None:
    if not LA2025_MANIFEST.exists():
        pytest.skip("LA 2025 manifest is absent until acquisition is run")

    entries = manifest_entries_for(LA2025_MANIFEST)

    assert entries
    assert all(len(digest) == 64 for digest in entries.values())
    assert all(
        legacy_form(rel_path).startswith("data/external/la2025/") for rel_path in entries
    )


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


# ---------------------------------------------------------------------------
# Dual-layout verification on synthetic roots (never the real data): a
# pack-form manifest entry must verify against bytes at its event-pack
# location (migrated tree) AND at its legacy location (unmigrated tree), and
# a hash mismatch must still fail through the fallback.
# ---------------------------------------------------------------------------


def _run_acquire_verify(data_root: Path, manifest: Path) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ, DATA_DIR=str(data_root))
    return subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire_verify.py"),
            "--manifest",
            str(manifest),
            "--json",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
        env=env,
    )


def _synthetic_root(tmp_path: Path, *, file_rel: str, content: bytes) -> tuple[Path, Path]:
    data_root = tmp_path / "data"
    target = data_root / file_rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    manifest = data_root / "events" / "camp2018" / "MANIFEST.sha256"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(f"{digest}  data/events/camp2018/example.txt\n", encoding="utf-8")
    return data_root, manifest


def test_acquire_verify_pack_manifest_on_events_layout(tmp_path: Path) -> None:
    data_root, manifest = _synthetic_root(
        tmp_path, file_rel="events/camp2018/example.txt", content=b"locked\n"
    )
    result = _run_acquire_verify(data_root, manifest)
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["passed"] is True
    assert report["checked"] == 1


def test_acquire_verify_pack_manifest_on_legacy_layout(tmp_path: Path) -> None:
    data_root, manifest = _synthetic_root(tmp_path, file_rel="example.txt", content=b"locked\n")
    result = _run_acquire_verify(data_root, manifest)
    assert result.returncode == 0, result.stdout + result.stderr
    report = json.loads(result.stdout)
    assert report["passed"] is True
    assert report["missing"] == []


def test_acquire_verify_fails_on_hash_mismatch_through_fallback(tmp_path: Path) -> None:
    data_root, manifest = _synthetic_root(tmp_path, file_rel="example.txt", content=b"locked\n")
    (data_root / "example.txt").write_bytes(b"tampered\n")
    result = _run_acquire_verify(data_root, manifest)
    assert result.returncode != 0
    report = json.loads(result.stdout)
    assert report["passed"] is False
    assert [item["path"] for item in report["mismatched"]] == [
        "data/events/camp2018/example.txt"
    ]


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
        if legacy_form(raster["path"]) == "data/external/nlcd/tree_canopy_cover.tif"
    )
    fbfm40 = next(
        raster
        for raster in report["audit"]["raster_checks"]
        if legacy_form(raster["path"]) == "data/external/landfire/fbfm40.tif"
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
        legacy_form(raster["path"]): raster["reason"]
        for raster in report["audit"]["excluded_raster_sample_scope"]
    }
    assert "data/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif" in excluded
    assert "partial NAIP source tile" in excluded[
        "data/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif"
    ]
