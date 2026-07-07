"""Migration-script tests on SYNTHETIC fixture trees only.

Every fixture is built with tiny fake files under pytest's tmp_path. The real
data root is never read or written by this suite.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

import scripts.migrate_data_events as mig


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write(path: Path, data: bytes) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return _sha(data)


def _manifest(path: Path, entries: dict[str, str]) -> None:
    """Write a ``<sha>␠␠data/<rel>`` manifest from {repo_relative_path: sha}."""
    path.write_text(
        "\n".join(f"{sha}  {rel}" for rel, sha in entries.items()) + "\n",
        encoding="utf-8",
    )


@pytest.fixture()
def fixture_root(tmp_path: Path) -> Path:
    """A legacy-layout data root: two events + a curated subset + an unmapped file."""
    root = tmp_path / "data"

    # camp2018 files (scattered: top-level, external/, processed/, raw/)
    tb10 = _write(root / "test_buildings_10.csv", b"id,lat,lon\n1,39.8,-121.6\n")
    gt150 = _write(root / "ground_truth_150.json", b'{"1": 1}')
    fbfm = _write(root / "external/landfire/fbfm40.tif", b"FBFM40-raster-bytes")
    perim = _write(root / "processed/camp_fire_final.geojson", b'{"type":"FeatureCollection"}')
    dins = _write(root / "raw/camp_fire_full_with_addresses.csv", b"addr\n123 Main\n")

    # la2025 files (already a self-contained subtree under external/la2025/)
    eaton = _write(root / "external/la2025/eaton/rasters/eaton_dem_3dep.tif", b"eaton-dem")
    pal = _write(root / "external/la2025/palisades/palisades_dins_points.csv", b"lat,lon\n34,-118\n")
    summary = _write(root / "external/la2025/la2025_acquisition_summary.json", b'{"ok": true}')

    # an un-manifested file that must be LEFT IN PLACE
    _write(root / "external/hrrr/wind.grib2", b"grib-bytes-not-in-any-manifest")

    _manifest(
        root / "MANIFEST.sha256",
        {
            "data/test_buildings_10.csv": tb10,
            "data/ground_truth_150.json": gt150,
            "data/external/landfire/fbfm40.tif": fbfm,
            "data/processed/camp_fire_final.geojson": perim,
            "data/raw/camp_fire_full_with_addresses.csv": dins,
        },
    )
    _manifest(
        root / "MANIFEST-la2025.sha256",
        {
            "data/external/la2025/eaton/rasters/eaton_dem_3dep.tif": eaton,
            "data/external/la2025/palisades/palisades_dins_points.csv": pal,
            "data/external/la2025/la2025_acquisition_summary.json": summary,
        },
    )
    # curated subset of camp2018 (same bytes/hashes as MANIFEST.sha256)
    _manifest(
        root / "MANIFEST-r4.sha256",
        {
            "data/test_buildings_10.csv": tb10,
            "data/external/landfire/fbfm40.tif": fbfm,
            "data/processed/camp_fire_final.geojson": perim,
        },
    )
    return root


def _entries(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(maxsplit=1)
            out[rel.strip()] = digest
    return out


# --------------------------------------------------------------------------- #
# Dry-run plan correctness
# --------------------------------------------------------------------------- #

def test_dry_run_plan_maps_paths_correctly(fixture_root: Path) -> None:
    plan = mig.build_plan(fixture_root)

    moves = {
        str(mv.src.relative_to(fixture_root)): str(mv.dst.relative_to(fixture_root))
        for mv in plan.moves
    }
    # camp2018 keeps its sub-structure under events/camp2018/
    assert moves["test_buildings_10.csv"] == "events/camp2018/test_buildings_10.csv"
    assert moves["external/landfire/fbfm40.tif"] == "events/camp2018/external/landfire/fbfm40.tif"
    assert moves["processed/camp_fire_final.geojson"] == "events/camp2018/processed/camp_fire_final.geojson"
    assert moves["raw/camp_fire_full_with_addresses.csv"] == "events/camp2018/raw/camp_fire_full_with_addresses.csv"
    # la2025 drops the external/la2025/ prefix
    assert moves["external/la2025/eaton/rasters/eaton_dem_3dep.tif"] == "events/la2025/eaton/rasters/eaton_dem_3dep.tif"
    assert moves["external/la2025/la2025_acquisition_summary.json"] == "events/la2025/la2025_acquisition_summary.json"

    # r4 is curated: its files also appear as camp2018 moves (deduped), never doubled
    assert len(plan.moves) == 8  # 5 camp2018 + 3 la2025 (r4 adds no new paths)


def test_dry_run_changes_nothing_on_disk(fixture_root: Path) -> None:
    before = sorted(p.relative_to(fixture_root).as_posix() for p in fixture_root.rglob("*") if p.is_file())
    mig.build_plan(fixture_root)  # building the plan hashes files but writes nothing
    rc = mig.main(["--root", str(fixture_root)])  # default dry-run
    after = sorted(p.relative_to(fixture_root).as_posix() for p in fixture_root.rglob("*") if p.is_file())
    assert rc == 0
    assert before == after
    assert not (fixture_root / "events").exists()


def test_unmapped_file_is_reported_not_moved(fixture_root: Path) -> None:
    plan = mig.build_plan(fixture_root)
    unmapped = [p.relative_to(fixture_root).as_posix() for p in plan.unmapped]
    assert unmapped == ["external/hrrr/wind.grib2"]


# --------------------------------------------------------------------------- #
# Apply: moves, hash preservation, manifest remap
# --------------------------------------------------------------------------- #

def test_apply_moves_files_and_preserves_hashes(fixture_root: Path) -> None:
    original = _entries(fixture_root / "MANIFEST.sha256") | _entries(fixture_root / "MANIFEST-la2025.sha256")
    rc = mig.main(["--root", str(fixture_root), "--apply"])
    assert rc == 0

    # files now live under their event packs; legacy locations are gone
    assert (fixture_root / "events/camp2018/external/landfire/fbfm40.tif").exists()
    assert (fixture_root / "events/la2025/eaton/rasters/eaton_dem_3dep.tif").exists()
    assert not (fixture_root / "external/landfire/fbfm40.tif").exists()
    assert not (fixture_root / "external/la2025/eaton/rasters/eaton_dem_3dep.tif").exists()

    # per-event manifests exist, remap paths, and keep the ORIGINAL hashes
    camp = _entries(fixture_root / "events/camp2018/MANIFEST.sha256")
    la = _entries(fixture_root / "events/la2025/MANIFEST.sha256")
    assert camp["data/events/camp2018/external/landfire/fbfm40.tif"] == original["data/external/landfire/fbfm40.tif"]
    assert la["data/events/la2025/eaton/rasters/eaton_dem_3dep.tif"] == original["data/external/la2025/eaton/rasters/eaton_dem_3dep.tif"]
    assert len(camp) == 5
    assert len(la) == 3

    # curated r4 remapped in place, same hashes, still top-level
    r4 = _entries(fixture_root / "MANIFEST-r4.sha256")
    assert set(r4) == {
        "data/events/camp2018/test_buildings_10.csv",
        "data/events/camp2018/external/landfire/fbfm40.tif",
        "data/events/camp2018/processed/camp_fire_final.geojson",
    }
    assert r4["data/events/camp2018/external/landfire/fbfm40.tif"] == original["data/external/landfire/fbfm40.tif"]

    # superseded top-level primaries removed; unmapped file untouched
    assert not (fixture_root / "MANIFEST.sha256").exists()
    assert not (fixture_root / "MANIFEST-la2025.sha256").exists()
    assert (fixture_root / "external/hrrr/wind.grib2").read_bytes() == b"grib-bytes-not-in-any-manifest"


def test_apply_is_idempotent(fixture_root: Path) -> None:
    assert mig.main(["--root", str(fixture_root), "--apply"]) == 0
    snapshot = {
        p.relative_to(fixture_root).as_posix(): p.read_bytes()
        for p in fixture_root.rglob("*")
        if p.is_file()
    }
    # second run: nothing to move, verifies in place, rewrites identical manifests
    plan2 = mig.build_plan(fixture_root)
    assert plan2.moves == []
    assert len(plan2.in_place) == 8
    assert mig.main(["--root", str(fixture_root), "--apply"]) == 0
    after = {
        p.relative_to(fixture_root).as_posix(): p.read_bytes()
        for p in fixture_root.rglob("*")
        if p.is_file()
    }
    assert snapshot == after


# --------------------------------------------------------------------------- #
# Fail-loud aborts (nothing moved)
# --------------------------------------------------------------------------- #

def test_hash_mismatch_aborts_and_moves_nothing(fixture_root: Path) -> None:
    # Corrupt a file so its bytes no longer match the manifest hash.
    (fixture_root / "external/landfire/fbfm40.tif").write_bytes(b"TAMPERED")
    with pytest.raises(mig.MigrationAbort, match="content change would be required"):
        mig.build_plan(fixture_root)
    # CLI surfaces it as a non-zero exit and changes nothing
    assert mig.main(["--root", str(fixture_root), "--apply"]) == 1
    assert not (fixture_root / "events").exists()
    assert (fixture_root / "external/landfire/fbfm40.tif").read_bytes() == b"TAMPERED"


def test_unknown_manifest_aborts(fixture_root: Path) -> None:
    _manifest(fixture_root / "MANIFEST-mystery.sha256", {"data/test_buildings_10.csv": _sha(b"x")})
    with pytest.raises(mig.MigrationAbort, match="unknown top-level manifest"):
        mig.build_plan(fixture_root)


def test_hash_conflict_between_manifests_aborts(fixture_root: Path) -> None:
    # r4 claims a different hash for a file than the canonical manifest.
    _manifest(
        fixture_root / "MANIFEST-r4.sha256",
        {"data/test_buildings_10.csv": _sha(b"a-different-content")},
    )
    with pytest.raises(mig.MigrationAbort, match="hash conflict"):
        mig.build_plan(fixture_root)


def test_missing_file_aborts(fixture_root: Path) -> None:
    (fixture_root / "external/landfire/fbfm40.tif").unlink()
    with pytest.raises(mig.MigrationAbort, match="not found"):
        mig.build_plan(fixture_root)
