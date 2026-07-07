"""Resolver behaviour in both layouts, on a synthetic root (never the real data)."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.data_paths import (
    classify_event,
    event_pack_relpath,
    is_pack_relpath,
    legacy_relpath,
    resolve_data_path,
    resolve_manifest_path,
)


def _write(path: Path, text: str = "x") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "relpath, event, pack_rel",
    [
        ("external/landfire/fbfm40.tif", "camp2018", "external/landfire/fbfm40.tif"),
        ("processed/camp_fire_final.geojson", "camp2018", "processed/camp_fire_final.geojson"),
        ("test_buildings_10.csv", "camp2018", "test_buildings_10.csv"),
        ("external/la2025/eaton/rasters/eaton_dem_3dep.tif", "la2025", "eaton/rasters/eaton_dem_3dep.tif"),
        ("external/la2025/la2025_acquisition_summary.json", "la2025", "la2025_acquisition_summary.json"),
    ],
)
def test_classify_event(relpath: str, event: str, pack_rel: str) -> None:
    assert classify_event(relpath) == (event, pack_rel)
    assert event_pack_relpath(relpath) == f"events/{event}/{pack_rel}"


def test_leading_data_prefix_is_tolerated() -> None:
    assert classify_event("data/external/landfire/fbfm40.tif") == (
        "camp2018",
        "external/landfire/fbfm40.tif",
    )


def test_la2025_is_not_confused_with_a_similarly_named_dir() -> None:
    # "external/la2025xyz/..." must NOT match the "external/la2025/" prefix.
    event, pack_rel = classify_event("external/la2025xyz/foo.tif")
    assert event == "camp2018"
    assert pack_rel == "external/la2025xyz/foo.tif"


def test_is_pack_relpath() -> None:
    assert is_pack_relpath("events/camp2018/test_buildings_10.csv")
    assert not is_pack_relpath("external/landfire/fbfm40.tif")


def test_resolver_falls_back_to_legacy_when_pack_absent(tmp_path: Path) -> None:
    legacy = _write(tmp_path / "external/landfire/fbfm40.tif")
    resolved = resolve_data_path("external/landfire/fbfm40.tif", root=tmp_path)
    assert resolved == legacy
    assert resolved.read_text() == "x"


def test_resolver_prefers_event_pack_when_present(tmp_path: Path) -> None:
    _write(tmp_path / "external/landfire/fbfm40.tif", "legacy")
    pack = _write(tmp_path / "events/camp2018/external/landfire/fbfm40.tif", "pack")
    resolved = resolve_data_path("external/landfire/fbfm40.tif", root=tmp_path)
    assert resolved == pack
    assert resolved.read_text() == "pack"


def test_resolver_la2025_pack_first(tmp_path: Path) -> None:
    _write(tmp_path / "external/la2025/eaton/x.tif", "legacy")
    pack = _write(tmp_path / "events/la2025/eaton/x.tif", "pack")
    resolved = resolve_data_path("external/la2025/eaton/x.tif", root=tmp_path)
    assert resolved == pack


def test_resolver_returns_legacy_path_object_when_nothing_exists(tmp_path: Path) -> None:
    # A caller may .exists()-guard the result; resolver must not invent a pack path.
    resolved = resolve_data_path("processed/missing.geojson", root=tmp_path)
    assert resolved == tmp_path / "processed/missing.geojson"
    assert not resolved.exists()


# ---------------------------------------------------------------------------
# Inverse mapping + pack-form requests on an unmigrated tree.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "pack_rel, legacy",
    [
        ("events/camp2018/external/landfire/fbfm40.tif", "external/landfire/fbfm40.tif"),
        ("events/camp2018/test_buildings_10.csv", "test_buildings_10.csv"),
        ("events/la2025/eaton/x.tif", "external/la2025/eaton/x.tif"),
        ("data/events/camp2018/raw/dins.csv", "raw/dins.csv"),
        # Not in a pack (or unknown pack): unchanged, never guessed.
        ("external/landfire/fbfm40.tif", "external/landfire/fbfm40.tif"),
        ("events/unknown2099/x.tif", "events/unknown2099/x.tif"),
    ],
)
def test_legacy_relpath_inverts_pack_paths(pack_rel: str, legacy: str) -> None:
    assert legacy_relpath(pack_rel) == legacy


def test_round_trip_pack_and_legacy_forms() -> None:
    for rel in ("external/landfire/fbfm40.tif", "raw/x.csv", "external/la2025/eaton/y.tif"):
        assert legacy_relpath(event_pack_relpath(rel)) == rel


def test_resolver_pack_request_falls_back_to_legacy_location(tmp_path: Path) -> None:
    legacy = _write(tmp_path / "external/landfire/fbfm40.tif")
    resolved = resolve_data_path("events/camp2018/external/landfire/fbfm40.tif", root=tmp_path)
    assert resolved == legacy


def test_resolver_pack_request_prefers_pack_location(tmp_path: Path) -> None:
    _write(tmp_path / "external/landfire/fbfm40.tif", "legacy")
    pack = _write(tmp_path / "events/camp2018/external/landfire/fbfm40.tif", "pack")
    resolved = resolve_data_path("events/camp2018/external/landfire/fbfm40.tif", root=tmp_path)
    assert resolved == pack


def test_resolver_pack_request_returns_pack_path_when_nothing_exists(tmp_path: Path) -> None:
    resolved = resolve_data_path("events/camp2018/processed/missing.geojson", root=tmp_path)
    assert resolved == tmp_path / "events/camp2018/processed/missing.geojson"
    assert not resolved.exists()


# ---------------------------------------------------------------------------
# Manifest resolution, event-pack-first with legacy fallback.
# ---------------------------------------------------------------------------


def test_manifest_resolves_to_pack_when_present(tmp_path: Path) -> None:
    _write(tmp_path / "MANIFEST.sha256", "legacy")
    pack = _write(tmp_path / "events/camp2018/MANIFEST.sha256", "pack")
    assert resolve_manifest_path("camp2018", root=tmp_path) == pack


def test_manifest_falls_back_to_legacy_per_event(tmp_path: Path) -> None:
    camp = _write(tmp_path / "MANIFEST.sha256")
    la = _write(tmp_path / "MANIFEST-la2025.sha256")
    assert resolve_manifest_path("camp2018", root=tmp_path) == camp
    assert resolve_manifest_path("la2025", root=tmp_path) == la


def test_manifest_returns_pack_path_when_nothing_exists(tmp_path: Path) -> None:
    resolved = resolve_manifest_path("camp2018", root=tmp_path)
    assert resolved == tmp_path / "events/camp2018/MANIFEST.sha256"
    assert not resolved.exists()
