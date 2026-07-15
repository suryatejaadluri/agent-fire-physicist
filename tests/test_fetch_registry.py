"""The committed catalog obeys the registry contract and matches the harvested scripts.

The equivalence tests load the original scripts (the way
test_acquire_helper_safety.py does) and pin catalog endpoints to the exact
constants the scripts fetch from — the no-behavior-change receipt for the
P0 harvest.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

# GitHub CI installs a fixed dependency list without PyYAML; the full catalog
# suite runs on the review-gate venv (requirements.lock pins PyYAML==6.0.3).
# Same by-design pattern as the sklearn importorskip in the receipt-recompute
# test. Adding PyYAML to the workflow install list removes the skip.
pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")

from src.fetch.registry import (  # noqa: E402
    AVAILABLE_CONNECTORS,
    CATALOG_DIR,
    CatalogError,
    load_catalog,
)

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    # Harvested one-offs live in scripts/acquire/ while active; the smoke-exposure
    # pair was retired to attic/smoke-exposure/ (see its POSTMORTEM.md).
    candidates = [
        ROOT / "scripts" / "acquire" / f"{name}.py",
        ROOT / "attic" / "smoke-exposure" / f"{name}.py",
    ]
    path = next(p for p in candidates if p.is_file())
    spec = importlib.util.spec_from_file_location(f"{name}_for_fetch_registry_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


# ---------------------------------------------------------------------------
# Registry contract
# ---------------------------------------------------------------------------

def test_catalog_loads_from_the_committed_files(catalog) -> None:
    assert CATALOG_DIR.name == "catalog"
    assert len(catalog.sources) == 23  # +copernicus_dem_glo30 (summit2026 drill)
    assert len(catalog.variables) == 13


# Negative-control ratchet (ADR-002 decision 4): the count of sources whose
# control is still the explicit TODO placeholder is pinned and may only ever
# DECREASE. Lower the pin when you convert a TODO into a machine-readable
# control; never raise it.
NEGATIVE_CONTROL_TODO_PIN = 20


def test_every_source_carries_license_temporal_and_control(catalog) -> None:
    for spec in catalog.sources.values():
        assert spec.license, spec.source_id
        assert spec.temporal.model in ("archive_cycled", "revisioned", "live_service")
        # A control is either machine-readable or an explicit TODO — never absent.
        assert spec.has_negative_control or spec.negative_control == "TODO", spec.source_id


def test_negative_control_todo_count_only_ever_decreases(catalog) -> None:
    todo_sources = sorted(
        spec.source_id
        for spec in catalog.sources.values()
        if spec.negative_control == "TODO"
    )
    assert len(todo_sources) <= NEGATIVE_CONTROL_TODO_PIN, (
        f"{len(todo_sources)} sources carry a TODO negative control, above the pinned "
        f"{NEGATIVE_CONTROL_TODO_PIN}. A new source must ship a machine-readable negative "
        "control (ADR-002 decision 4) — add the control; do NOT bump the pin. "
        f"TODO sources: {todo_sources}"
    )


def test_every_harvested_from_script_exists_on_disk(catalog) -> None:
    # P0 sources were all extracted from proven scripts and must keep those
    # citations; sources added by drills (P2+) may have none — they originate
    # from a reviewed plan PR (ADR-002 decision 10), not a script.
    drill_sources = {
        "fema_marshall_damage_assessment",
        "boulder_county_marshall_damage",
        "microsoft_us_building_footprints_v2",
        "usfs_rds_wrc_v1",
        "copernicus_dem_glo30",  # summit2026 drill: dated static DEM for slope physics
    }
    for spec in catalog.sources.values():
        if spec.source_id not in drill_sources:
            assert spec.harvested_from, f"{spec.source_id} must name its origin script"
        for script in spec.harvested_from:
            assert (ROOT / script).is_file(), f"{spec.source_id}: missing {script}"


def test_unbuilt_connectors_are_registered_only(catalog) -> None:
    for spec in catalog.sources.values():
        if spec.connector not in AVAILABLE_CONNECTORS:
            assert spec.status == "registered_only", spec.source_id
    # The stac connector landed in P2 (ADR-002 decision 8).
    stac = catalog.source("planetary_computer_sentinel2_l2a")
    assert stac.connector == "stac"
    assert stac.status == "harvested"
    # Dead-upstream sources stay unplannable even with a built connector.
    assert catalog.source("usfs_rds_wrc_v1").status == "registered_only"


def test_discovery_endpoints_are_marked_as_scout_territory(catalog) -> None:
    search = catalog.source("arcgis_online_search")
    assert search.role == "discovery"
    assert search.status == "registered_only"
    assert search.variables == ()


def test_damage_labels_are_eval_only(catalog) -> None:
    assert catalog.variables["damage_labels"].eval_only is True
    dins = catalog.source("calfire_dins_2025")
    assert dins.variables == ("damage_labels",)
    assert dins.temporal.model == "live_service"


def test_sources_for_queries_by_variable(catalog) -> None:
    perimeter_ids = {spec.source_id for spec in catalog.sources_for("perimeter")}
    assert perimeter_ids == {
        "frap_fire_perimeters",
        "la_county_dissolved_perimeters",
        "nifc_perimeter_history",
        "nifc_geomac_historic",
    }
    dem_ids = {spec.source_id for spec in catalog.sources_for("dem")}
    assert dem_ids == {"usgs_3dep_imageserver", "usgs_3dep_s3_tiles", "copernicus_dem_glo30"}
    with pytest.raises(CatalogError, match="unknown variable"):
        catalog.sources_for("not_a_variable")
    with pytest.raises(CatalogError, match="unknown source"):
        catalog.source("not_a_source")


def test_hrrr_carries_the_real_negative_control(catalog) -> None:
    hrrr = catalog.source("noaa_hrrr_conus")
    control = hrrr.negative_control
    assert hrrr.has_negative_control
    assert control["kind"] == "grib_idx_probe"
    assert control["expect"] == {"field": "MASSDEN", "count": 0}
    assert control["probe_key"] == "hrrr.20181108/conus/hrrr.t12z.wrfsfcf00.grib2.idx"
    assert len(control["positive_controls"]) == 2
    assert hrrr.temporal.model == "archive_cycled"
    assert hrrr.temporal.publication_lag_hours == 1


def test_snapshot_dated_service_pins_its_publication_date(catalog) -> None:
    la = catalog.source("la_county_dissolved_perimeters")
    assert la.temporal.model == "revisioned"
    assert la.temporal.version_published == datetime(2025, 1, 21, tzinfo=timezone.utc)


# ---------------------------------------------------------------------------
# Equivalence with the harvested scripts (no behavior change)
# ---------------------------------------------------------------------------

def test_dins_endpoints_match_la_fires_script(catalog) -> None:
    la_fires = load_script("la_fires")
    dins = catalog.source("calfire_dins_2025")
    assert dins.render_endpoint({"fire": "Palisades"}) == la_fires.FIRES["palisades"].dins_url
    assert dins.render_endpoint({"fire": "Eaton"}) == la_fires.FIRES["eaton"].dins_url


def test_la_raster_and_perimeter_endpoints_match_la_fires_script(catalog) -> None:
    la_fires = load_script("la_fires")
    assert catalog.source("frap_fire_perimeters").endpoint == la_fires.FRAP_PERIMETERS
    assert catalog.source("landfire_fbfm40").endpoint == la_fires.LANDFIRE_FBFM40
    assert catalog.source("usgs_3dep_imageserver").endpoint == la_fires.USGS_3DEP_ELEVATION
    assert catalog.source("nlcd_tree_canopy").endpoint == la_fires.NLCD_TCC
    dissolved = catalog.source("la_county_dissolved_perimeters")
    for layer, fire in (("1", "palisades"), ("0", "eaton")):
        expected = f"{la_fires.LA_DISSOLVED_PERIMETERS}/{la_fires.FIRES[fire].fallback_layer}"
        assert dissolved.render_endpoint({"layer": layer}) == expected


def test_dem_tile_urls_match_download_dem_3dep_script(catalog) -> None:
    dem_script = load_script("download_dem_3dep")
    spec = catalog.source("usgs_3dep_s3_tiles")
    for res_key, res_param in (("1/3", "13"), ("1", "1")):
        expected = dem_script.S3_TILES[res_key]["url_template"].format(tile="n40w122")
        assert spec.render_endpoint({"res": res_param, "tile": "n40w122"}) == expected


def test_hms_urls_match_fetch_hms_smoke_script(catalog) -> None:
    hms_script = load_script("fetch_hms_smoke")
    spec = catalog.source("noaa_hms_smoke")
    expected = hms_script.HMS_URL_TEMPLATE.format(year=2018, month=11, day=8)
    assert spec.render_endpoint({"year": "2018", "month": "11", "day": "08"}) == expected


def test_hrrr_cycle_urls_match_fetch_hrrr_script(catalog) -> None:
    hrrr_script = load_script("fetch_hrrr_smoke_la2025")
    spec = catalog.source("noaa_hrrr_conus")
    cycle = datetime(2025, 1, 7, 18, tzinfo=timezone.utc)
    expected = hrrr_script.HRRR_ARCHIVE_BASE + hrrr_script.CYCLE_KEY_TEMPLATE.format(
        day=cycle, hour=cycle.hour
    )
    assert spec.render_endpoint({"day": "20250107", "hour": "18"}) == expected
    negative_key = dict(hrrr_script.HRRR_IDX_PROBES)["hrrr_20181108_t12z_negative_control"]
    assert spec.negative_control["probe_key"] == negative_key


def test_overpass_mirrors_match_download_osm_script(catalog) -> None:
    osm_script = load_script("download_osm")
    spec = catalog.source("overpass_osm")
    assert [spec.endpoint, *spec.mirrors] == osm_script.SERVERS
