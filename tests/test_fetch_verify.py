"""Post-fetch verification contracts (ADR-002 P1; fixtures only, no network)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")
rasterio = pytest.importorskip("rasterio", reason="rasterio not installed (gate venv runs this)")

import numpy as np  # noqa: E402
from rasterio.transform import from_bounds  # noqa: E402

from src.fetch.types import (  # noqa: E402
    FetchRequest,
    UpstreamProvenance,
    VariableSpec,
    fetch_result_from_files,
)
from src.fetch.verify import POST_FIRE_FIELD_TOKENS, has_failures, verify_result  # noqa: E402

BBOX = (-118.23, 34.11, -117.98, 34.25)
WINDOW = (
    datetime(2025, 1, 7, tzinfo=timezone.utc),
    datetime(2025, 1, 31, tzinfo=timezone.utc),
)

DEM_VARIABLE = VariableSpec(
    name="dem",
    description="test dem",
    checks={"dtype": "float32", "max_nodata_fraction": 0.5},
)
PERIMETER_VARIABLE = VariableSpec(
    name="perimeter",
    description="test perimeter",
    checks={"geometry": ["Polygon", "MultiPolygon"]},
)
DINS_VARIABLE = VariableSpec(
    name="damage_labels",
    description="test labels",
    eval_only=True,
    checks={"geometry": ["Point"], "required_fields": ["OBJECTID", "GLOBALID", "DAMAGE"]},
)


def request(variable="dem", source="usgs_3dep_imageserver"):
    return FetchRequest(variable=variable, source_id=source, bbox=BBOX, time_window=WINDOW)


def result_for(path, variable="dem", source="usgs_3dep_imageserver", extra=None):
    upstream = UpstreamProvenance(
        source_id=source,
        urls=("https://example.test/exact",),
        retrieved_at="2026-07-07T00:00:00+00:00",
        license="test",
        extra=extra or {},
    )
    return fetch_result_from_files(
        request(variable, source), (path,), upstream, "post_event_evaluation_only"
    )


def write_raster(path, *, dtype="float32", crs="EPSG:4326", bbox=BBOX, nodata_rows=0):
    data = np.ones((8, 8), dtype=dtype)
    nodata = None
    if nodata_rows:
        nodata = 0 if dtype != "float32" else -9999.0
        data[:nodata_rows, :] = nodata
    transform = from_bounds(*bbox, 8, 8)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=8,
        width=8,
        count=1,
        dtype=dtype,
        crs=crs,
        transform=transform,
        nodata=nodata,
    ) as dst:
        dst.write(data, 1)
    return path


def feature_collection(features, fields):
    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {"fields": fields},
    }


def point(lon, lat, props):
    return {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lon, lat]},
        "properties": props,
    }


BOWTIE = {
    "type": "Feature",
    "geometry": {
        "type": "Polygon",
        "coordinates": [[[-118.2, 34.12], [-118.1, 34.2], [-118.2, 34.2], [-118.1, 34.12],
                         [-118.2, 34.12]]],
    },
    "properties": {"FIRE_NAME": "EATON"},
}


def by_name(checks, prefix):
    matches = [c for c in checks if c.name.startswith(prefix)]
    assert matches, f"no check named {prefix}* in {[c.name for c in checks]}"
    return matches[0]


# ---------------------------------------------------------------------------
# Rasters
# ---------------------------------------------------------------------------

def test_good_raster_passes_all_checks(tmp_path):
    path = write_raster(tmp_path / "dem.tif")
    checks = verify_result(result_for(path, extra={"service_wkid": 4326}), DEM_VARIABLE)
    assert not has_failures(checks)
    assert by_name(checks, "crs:").status == "PASS"
    assert by_name(checks, "dtype:").status == "PASS"
    assert by_name(checks, "nodata_fraction:").status == "PASS"
    assert by_name(checks, "bbox_coverage:").status == "PASS"


def test_crs_mismatch_fails(tmp_path):
    path = write_raster(tmp_path / "dem.tif")
    checks = verify_result(result_for(path, extra={"service_wkid": 3857}), DEM_VARIABLE)
    assert by_name(checks, "crs:").status == "FAIL"


def test_crs_skip_when_undeclared(tmp_path):
    path = write_raster(tmp_path / "dem.tif")
    checks = verify_result(result_for(path), DEM_VARIABLE)
    assert by_name(checks, "crs:").status == "SKIP"


def test_wrong_dtype_fails(tmp_path):
    path = write_raster(tmp_path / "dem.tif", dtype="int16")
    checks = verify_result(result_for(path, extra={"service_wkid": 4326}), DEM_VARIABLE)
    assert by_name(checks, "dtype:").status == "FAIL"


def test_excess_nodata_fails(tmp_path):
    path = write_raster(tmp_path / "dem.tif", nodata_rows=6)  # 75% masked > 50% limit
    checks = verify_result(result_for(path, extra={"service_wkid": 4326}), DEM_VARIABLE)
    assert by_name(checks, "nodata_fraction:").status == "FAIL"


def test_bbox_undercoverage_fails(tmp_path):
    shrunk = (BBOX[0] + 0.1, BBOX[1] + 0.05, BBOX[2] - 0.1, BBOX[3] - 0.05)
    path = write_raster(tmp_path / "dem.tif", bbox=shrunk)
    checks = verify_result(result_for(path, extra={"service_wkid": 4326}), DEM_VARIABLE)
    assert by_name(checks, "bbox_coverage:").status == "FAIL"


def test_bbox_coverage_catches_conic_crs_corner_clipping(tmp_path):
    # Regression: an EPSG:5070 raster spanning only the transformed SW/NE
    # corners of the request (exactly what the two-corner export bbox used
    # to acquire) misses the request's NW/SE corners by ~5.3 km, yet
    # corner-point comparison in WGS84 blessed it. The densified request
    # envelope must sit inside the raster's own rectangle.
    pyproj = pytest.importorskip("pyproj")

    transformer = pyproj.Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    minx, miny = transformer.transform(BBOX[0], BBOX[1])
    maxx, maxy = transformer.transform(BBOX[2], BBOX[3])
    clipped = write_raster(
        tmp_path / "clipped.tif", crs="EPSG:5070", bbox=(minx, miny, maxx, maxy)
    )
    checks = verify_result(result_for(clipped, extra={"service_wkid": 5070}), DEM_VARIABLE)
    assert by_name(checks, "bbox_coverage:").status == "FAIL"

    envelope = transformer.transform_bounds(*BBOX, densify_pts=21)
    covering = write_raster(tmp_path / "covering.tif", crs="EPSG:5070", bbox=envelope)
    checks = verify_result(result_for(covering, extra={"service_wkid": 5070}), DEM_VARIABLE)
    assert by_name(checks, "bbox_coverage:").status == "PASS"


def test_unreadable_raster_fails(tmp_path):
    path = tmp_path / "dem.tif"
    path.write_bytes(b"not a tiff")
    checks = verify_result(result_for(path), DEM_VARIABLE)
    assert by_name(checks, "raster_readable:").status == "FAIL"


# ---------------------------------------------------------------------------
# Vectors
# ---------------------------------------------------------------------------

def test_good_points_pass(tmp_path):
    path = tmp_path / "dins.geojson"
    features = [point(-118.1, 34.2, {"OBJECTID": 1, "GLOBALID": "g1", "DAMAGE": "Destroyed"})]
    path.write_text(json.dumps(feature_collection(features, ["OBJECTID", "GLOBALID", "DAMAGE"])))
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert not has_failures(checks)
    assert by_name(checks, "schema:").status == "PASS"
    # eval_only variables carry the labels; the token scan must not fire.
    assert by_name(checks, "post_fire_tokens:").status == "SKIP"


def test_zero_features_fail(tmp_path):
    path = tmp_path / "dins.geojson"
    path.write_text(json.dumps(feature_collection([], ["OBJECTID"])))
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert by_name(checks, "feature_count:").status == "FAIL"


def test_ogc_invalid_geometry_warns_not_fails(tmp_path):
    # Calibrated against the locked la2025 pack: trusted FRAP perimeters are
    # parseable but OGC-invalid, so invalidity is a WARN receipt, not a block.
    path = tmp_path / "perimeter.geojson"
    path.write_text(json.dumps(feature_collection([BOWTIE], ["FIRE_NAME"])))
    checks = verify_result(
        result_for(path, "perimeter", "frap_fire_perimeters"), PERIMETER_VARIABLE
    )
    validity = by_name(checks, "geometry_validity:")
    assert validity.status == "WARN"
    assert "OGC-invalid" in validity.detail
    assert not has_failures(checks)


def test_missing_geometry_fails(tmp_path):
    path = tmp_path / "perimeter.geojson"
    broken = {"type": "Feature", "geometry": None, "properties": {}}
    path.write_text(json.dumps(feature_collection([broken], ["FIRE_NAME"])))
    checks = verify_result(
        result_for(path, "perimeter", "frap_fire_perimeters"), PERIMETER_VARIABLE
    )
    assert by_name(checks, "geometry_validity:").status == "FAIL"


def test_wrong_geometry_type_fails(tmp_path):
    path = tmp_path / "perimeter.geojson"
    features = [point(-118.1, 34.2, {"FIRE_NAME": "EATON"})]
    path.write_text(json.dumps(feature_collection(features, ["FIRE_NAME"])))
    checks = verify_result(
        result_for(path, "perimeter", "frap_fire_perimeters"), PERIMETER_VARIABLE
    )
    assert by_name(checks, "geometry_type:").status == "FAIL"


def test_bbox_disjoint_fails(tmp_path):
    path = tmp_path / "dins.geojson"
    features = [point(0.0, 0.0, {"OBJECTID": 1, "GLOBALID": "g", "DAMAGE": "No Damage"})]
    path.write_text(json.dumps(feature_collection(features, ["OBJECTID", "GLOBALID", "DAMAGE"])))
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert by_name(checks, "bbox_intersects:").status == "FAIL"


def test_missing_required_field_fails(tmp_path):
    path = tmp_path / "dins.geojson"
    features = [point(-118.1, 34.2, {"OBJECTID": 1})]
    path.write_text(json.dumps(feature_collection(features, ["OBJECTID"])))
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert by_name(checks, "schema:").status == "FAIL"


def test_post_fire_tokens_fail_on_forecast_variable(tmp_path):
    # A non-eval variable whose schema smells of post-fire knowledge is refused
    # at acquisition time (generalizes la_fires.py POST_FIRE_FIELD_TOKENS).
    assert "damage" in POST_FIRE_FIELD_TOKENS
    path = tmp_path / "perimeter.geojson"
    path.write_text(json.dumps(feature_collection([BOWTIE], ["FIRE_NAME", "DAMAGE_LEVEL"])))
    checks = verify_result(
        result_for(path, "perimeter", "frap_fire_perimeters"), PERIMETER_VARIABLE
    )
    token_check = by_name(checks, "post_fire_tokens:")
    assert token_check.status == "FAIL"
    assert "DAMAGE_LEVEL" in token_check.detail


def test_unparseable_json_fails(tmp_path):
    path = tmp_path / "dins.geojson"
    path.write_text("{not json")
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert by_name(checks, "vector_readable:").status == "FAIL"


def test_csv_token_scan_skips_for_eval_only(tmp_path):
    path = tmp_path / "points.csv"
    path.write_text("fire,damage_label,is_destroyed\neaton,Destroyed,1\n")
    checks = verify_result(
        result_for(path, "damage_labels", "calfire_dins_2025"), DINS_VARIABLE
    )
    assert by_name(checks, "post_fire_tokens:").status == "SKIP"


def test_unknown_suffix_is_declared_skip(tmp_path):
    path = tmp_path / "blob.bin"
    path.write_bytes(b"\x00\x01")
    checks = verify_result(result_for(path), DEM_VARIABLE)
    assert by_name(checks, "file_kind:").status == "SKIP"
