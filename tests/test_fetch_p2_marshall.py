"""P2 marshall2021 drill machinery: offline contracts (no live network).

Covers the four harvest additions the drill forced: the STAC connector's
pure pieces, the two new transforms, per-source expected-shape overrides,
and the per-fetch version_published lane of the temporal law.
"""

from __future__ import annotations

import csv
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")

from src.fetch import transforms  # noqa: E402
from src.fetch.connectors import stac  # noqa: E402
from src.fetch.executor import _effective_variable, _upstream_version_published  # noqa: E402
from src.fetch.plan import load_plan  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402
from src.fetch.types import (  # noqa: E402
    SourceSpec,
    TemporalSpec,
    UpstreamProvenance,
    VariableSpec,
    compute_temporal_class,
)

ROOT = Path(__file__).resolve().parents[1]
MARSHALL_BBOX = (-105.30, 39.91, -105.10, 40.02)


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


# ---------------------------------------------------------------------------
# STAC connector: pure pieces
# ---------------------------------------------------------------------------

class FakeItem:
    def __init__(self, item_id: str, tile: str, cloud: float):
        self.id = item_id
        self.properties = {"s2:mgrs_tile": tile, "eo:cloud_cover": cloud}


def test_production_datetime_parses_the_l2a_id_stamp() -> None:
    parsed = stac.production_datetime_from_id(
        "S2A_MSIL2A_20211204T174721_R098_T13TDE_20211205T043411"
    )
    assert parsed == datetime(2021, 12, 5, 4, 34, 11, tzinfo=timezone.utc)


def test_production_datetime_never_guesses() -> None:
    assert stac.production_datetime_from_id("not-a-sentinel-id") is None
    assert stac.production_datetime_from_id("S2A_bad_stamp_20211399T996100") is None


def test_select_best_per_tile_is_deterministic() -> None:
    items = [
        FakeItem("b_scene", "13TDE", 5.0),
        FakeItem("a_scene", "13TDE", 5.0),  # tie -> lexicographic id wins
        FakeItem("clear_scene", "13TDF", 0.1),
        FakeItem("cloudy_scene", "13TDF", 19.0),
    ]
    selected = stac.select_best_per_tile(items)
    assert [item.id for item in selected] == ["a_scene", "clear_scene"]


def test_compute_ndvi_matches_the_harvested_formula() -> None:
    np = pytest.importorskip("numpy")
    nir = np.array([[4000.0, 0.0]], dtype=np.float32)
    red = np.array([[1000.0, 0.0]], dtype=np.float32)
    ndvi = stac.compute_ndvi(nir, red)
    assert ndvi.dtype == np.float32
    assert ndvi[0, 0] == pytest.approx(0.6)
    assert np.isnan(ndvi[0, 1])  # zero denominator is nodata, never 0


# ---------------------------------------------------------------------------
# damage_points transform (county points + FEMA polygons)
# ---------------------------------------------------------------------------

def _write_geojson(path: Path, features: list[dict]) -> None:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))


def test_damage_points_maps_county_schema(tmp_path: Path) -> None:
    raw = tmp_path / "rda.geojson"
    _write_geojson(
        raw,
        [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-105.2, 39.95]},
                "properties": {"FID": 1, "damage": "Destroyed"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-105.2, 39.96]},
                "properties": {"FID": 2, "damage": "Major"},
            },
            {  # the county list's literal 'null' damage rows are unlabeled
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-105.2, 39.97]},
                "properties": {"FID": 3, "damage": "null"},
            },
            {  # outside the bbox
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-106.9, 39.95]},
                "properties": {"FID": 4, "damage": "Destroyed"},
            },
        ],
    )
    out = tmp_path / "points.csv"
    report = transforms.damage_points(
        raw,
        out,
        bbox=MARSHALL_BBOX,
        params={
            "fire": "marshall",
            "id_field": "FID",
            "damage_field": "damage",
            "destroyed_values": ["Destroyed"],
        },
    )
    rows = list(csv.DictReader(out.open()))
    assert [row["is_destroyed"] for row in rows] == ["1", "0"]  # Major survives as 0
    assert report["written_points"] == 2
    assert report["destroyed_count"] == 1
    assert report["excluded_count"] == 2
    assert rows[0]["fire"] == "marshall"
    # One CSV shape across DINS and non-DINS label sources.
    assert list(rows[0]) == transforms.DINS_POINT_FIELDS


def test_damage_points_uses_polygon_centroids_and_exclusions(tmp_path: Path) -> None:
    square = [[[-105.20, 39.95], [-105.20, 39.951], [-105.199, 39.951], [-105.199, 39.95], [-105.20, 39.95]]]
    raw = tmp_path / "fema.geojson"
    _write_geojson(
        raw,
        [
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": square},
                "properties": {"BUILD_ID": 10, "DewDamageClass": "Destroyed"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": square},
                "properties": {"BUILD_ID": 11, "DewDamageClass": "Not Building/Remove"},
            },
        ],
    )
    out = tmp_path / "points.csv"
    report = transforms.damage_points(
        raw,
        out,
        bbox=MARSHALL_BBOX,
        params={
            "fire": "marshall",
            "id_field": "BUILD_ID",
            "damage_field": "DewDamageClass",
            "destroyed_values": ["Destroyed"],
            "exclude_values": ["Not Building/Remove", "UNK"],
        },
    )
    rows = list(csv.DictReader(out.open()))
    assert len(rows) == 1 and rows[0]["is_destroyed"] == "1"
    assert float(rows[0]["lon"]) == pytest.approx(-105.1995, abs=1e-3)
    assert report["excluded_count"] == 1


def test_damage_points_requires_the_full_field_mapping(tmp_path: Path) -> None:
    raw = tmp_path / "raw.geojson"
    _write_geojson(raw, [])
    with pytest.raises(transforms.TransformError, match="destroyed_values"):
        transforms.damage_points(
            raw, tmp_path / "o.csv", bbox=MARSHALL_BBOX, params={"fire": "x"}
        )


# ---------------------------------------------------------------------------
# geojson_zip_clip transform (statewide footprint archives)
# ---------------------------------------------------------------------------

def test_geojson_zip_clip_keeps_only_bbox_intersectors(tmp_path: Path) -> None:
    inside = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-105.2, 39.95], [-105.2, 39.9501], [-105.1999, 39.9501], [-105.1999, 39.95], [-105.2, 39.95]]],
        },
        "properties": {},
    }
    outside = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-104.0, 38.0], [-104.0, 38.0001], [-103.9999, 38.0001], [-103.9999, 38.0], [-104.0, 38.0]]],
        },
        "properties": {},
    }
    archive = tmp_path / "Colorado.geojson.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr(
            "Colorado.geojson",
            json.dumps({"type": "FeatureCollection", "features": [inside, outside]}),
        )
    out = tmp_path / "clip.geojson"
    report = transforms.geojson_zip_clip(
        archive, out, bbox=MARSHALL_BBOX, params={"member": "Colorado.geojson"}
    )
    kept = json.loads(out.read_text())["features"]
    assert report["input_features"] == 2 and report["kept_features"] == 1
    assert len(kept) == 1
    # Determinism: identical input bytes -> identical output bytes.
    first = out.read_bytes()
    transforms.geojson_zip_clip(
        archive, out, bbox=MARSHALL_BBOX, params={"member": "Colorado.geojson"}
    )
    assert out.read_bytes() == first


def test_geojson_zip_clip_refuses_a_missing_member(tmp_path: Path) -> None:
    archive = tmp_path / "x.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("other.geojson", "{}")
    with pytest.raises(transforms.TransformError, match="Colorado.geojson"):
        transforms.geojson_zip_clip(
            archive, tmp_path / "o.geojson", bbox=MARSHALL_BBOX, params={"member": "Colorado.geojson"}
        )


# ---------------------------------------------------------------------------
# Per-source expected-shape overrides
# ---------------------------------------------------------------------------

def _spec(checks=None) -> SourceSpec:
    return SourceSpec(
        source_id="s",
        name="s",
        connector="arcgis",
        protocol="arcgis_feature",
        endpoint="https://example.test/FeatureServer/0",
        variables=("damage_labels",),
        license="test",
        temporal=TemporalSpec(model="live_service"),
        negative_control="TODO",
        replayable=False,
        checks=checks or {},
    )


def test_source_checks_override_the_variable_contract() -> None:
    variable = VariableSpec(
        name="damage_labels",
        description="d",
        eval_only=True,
        checks={"geometry": ["Point"], "required_fields": ["OBJECTID", "GLOBALID", "DAMAGE"]},
    )
    spec = _spec(checks={"geometry": ["Polygon"], "required_fields": ["BUILD_ID"]})
    merged = _effective_variable(variable, spec)
    assert merged.checks["geometry"] == ["Polygon"]
    assert merged.checks["required_fields"] == ["BUILD_ID"]
    assert merged.eval_only is True  # overrides never touch the leakage flag
    assert _effective_variable(variable, _spec()) is variable


def test_source_checks_reject_unknown_keys() -> None:
    with pytest.raises(ValueError, match="unknown checks keys"):
        _spec(checks={"dtypo": "float32"})


def test_marshall_label_sources_declare_their_schemas(catalog) -> None:
    fema = catalog.source("fema_marshall_damage_assessment")
    county = catalog.source("boulder_county_marshall_damage")
    assert fema.checks["required_fields"] == ["BUILD_ID", "DewDamageClass"]
    assert fema.checks["geometry"] == ["Polygon", "MultiPolygon"]
    assert county.checks["required_fields"] == ["addr", "damage"]
    assert catalog.variables["damage_labels"].eval_only


# ---------------------------------------------------------------------------
# Per-fetch version_published lane of the temporal law
# ---------------------------------------------------------------------------

def _upstream(extra) -> UpstreamProvenance:
    return UpstreamProvenance(
        source_id="s", urls=("https://example.test",), retrieved_at="now", license="l", extra=extra
    )


def test_version_published_flows_only_for_revisioned_sources() -> None:
    revisioned = _spec()
    object.__setattr__(revisioned, "temporal", TemporalSpec(model="revisioned"))
    parsed = _upstream_version_published(
        revisioned, _upstream({"version_published": "2021-12-05T04:34:11+00:00"})
    )
    assert parsed == datetime(2021, 12, 5, 4, 34, 11, tzinfo=timezone.utc)
    # live_service never takes a per-fetch date; junk and naive dates are absent, not guessed.
    assert _upstream_version_published(_spec(), _upstream({"version_published": "2021-12-05T04:34:11+00:00"})) is None
    assert _upstream_version_published(revisioned, _upstream({"version_published": "garbage"})) is None
    assert _upstream_version_published(revisioned, _upstream({"version_published": "2021-12-05T04:34:11"})) is None
    assert _upstream_version_published(revisioned, _upstream({})) is None


def test_prefire_production_stamp_classifies_forecast_clean() -> None:
    window = (
        datetime(2021, 11, 1, tzinfo=timezone.utc),
        datetime(2021, 12, 29, 23, 59, 59, tzinfo=timezone.utc),
    )
    marshall_start = datetime(2021, 12, 30, tzinfo=timezone.utc)
    marshall_end = datetime(2022, 1, 2, 23, 59, 59, tzinfo=timezone.utc)
    assert (
        compute_temporal_class(
            TemporalSpec(model="revisioned"),
            data_window=window,
            event_start=marshall_start,
            event_end=marshall_end,
            version_published=datetime(2021, 12, 5, 4, 34, 11, tzinfo=timezone.utc),
        )
        == "forecast_clean"
    )
    # No proven publication date -> quarantined, never assumed.
    assert (
        compute_temporal_class(
            TemporalSpec(model="revisioned"),
            data_window=window,
            event_start=marshall_start,
            event_end=marshall_end,
        )
        == "post_event_evaluation_only"
    )


# ---------------------------------------------------------------------------
# Drill fixes: restricted out_fields metadata + resume invalidation
# ---------------------------------------------------------------------------

class _StubResponse:
    def __init__(self, json_data):
        self.status_code = 200
        self._json = json_data
        self.headers = {}
        self.content = b""

    def json(self):
        return self._json


class _StubClient:
    def __init__(self, responses):
        self.responses = list(responses)

    def request(self, method, url, headers=None, params=None, content=None):
        if not self.responses:
            raise AssertionError(f"unexpected network call: {method} {url}")
        return self.responses.pop(0)


def _wfigs_responses(fields, features):
    return [
        _StubResponse({"maxRecordCount": 2000, "objectIdField": "OBJECTID",
                       "fields": [{"name": name} for name in fields]}),
        _StubResponse({"count": len(features)}),
        _StubResponse({"type": "FeatureCollection", "features": features}),
    ]


def test_restricted_out_fields_shrink_the_metadata_schema(catalog) -> None:
    """metadata.fields describes what the fetch delivered, not the full layer."""

    from src.fetch.connectors import arcgis

    spec = catalog.source("nifc_perimeter_history")
    layer_fields = ["poly_IncidentName", "attr_ContainmentDateTime", "attr_IrwinID"]
    feature = {
        "type": "Feature",
        "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]},
        "properties": {"poly_IncidentName": "Marshall", "attr_IrwinID": "{X}"},
    }
    data = arcgis.fetch_all_features(
        spec,
        _StubClient(_wfigs_responses(layer_fields, [feature])),
        where="attr_IrwinID = '{X}'",
        params={"service": "WFIGS_Interagency_Perimeters"},
        out_fields="poly_IncidentName,attr_IrwinID",
    )
    assert data["metadata"]["fields"] == ["poly_IncidentName", "attr_IrwinID"]

    unrestricted = arcgis.fetch_all_features(
        spec,
        _StubClient(_wfigs_responses(layer_fields, [feature])),
        where="1=1",
        params={"service": "WFIGS_Interagency_Perimeters"},
    )
    assert unrestricted["metadata"]["fields"] == layer_fields


def test_resume_is_invalidated_when_the_plan_request_changes(catalog, tmp_path: Path) -> None:
    """Staged bytes answer one exact request; a changed plan must refetch."""

    from src.fetch.executor import run_plan
    from src.fetch.plan import parse_plan

    def plan_doc(where: str):
        return parse_plan(
            {
                "schema": "acquisition_plan_v1",
                "event": "testevent",
                "event_window": {
                    "start": "2021-12-30T00:00:00+00:00",
                    "end": "2022-01-02T23:59:59+00:00",
                },
                "requests": [
                    {
                        "id": "perim",
                        "variable": "perimeter",
                        "source": "nifc_perimeter_history",
                        "endpoint_params": {"service": "WFIGS_Interagency_Perimeters"},
                        "bbox": list(MARSHALL_BBOX),
                        "time_window": {
                            "start": "2021-12-30T00:00:00+00:00",
                            "end": "2022-01-31T23:59:59+00:00",
                        },
                        "fetch": {"where": where, "out_fields": "poly_IncidentName"},
                        "outputs": ["perimeter/p.geojson"],
                    },
                ],
            },
            catalog,
        )

    feature = {
        "type": "Feature",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[-105.2, 39.95], [-105.2, 39.96], [-105.19, 39.96], [-105.2, 39.95]]],
        },
        "properties": {"poly_IncidentName": "Marshall"},
    }
    responses = lambda: _wfigs_responses(["poly_IncidentName"], [feature])  # noqa: E731
    staging = tmp_path / "staging"

    run_plan(plan_doc("A = '1'"), staging, client=_StubClient(responses()), catalog=catalog)
    # Identical plan: resumed, zero network.
    report = run_plan(plan_doc("A = '1'"), staging, client=_StubClient([]), catalog=catalog)
    assert report.records[0].status == "resumed"
    # Changed where-clause: the staged receipt no longer matches -> refetch.
    report = run_plan(plan_doc("A = '2'"), staging, client=_StubClient(responses()), catalog=catalog)
    assert report.records[0].status == "fetched"


# ---------------------------------------------------------------------------
# The committed marshall2021 plan
# ---------------------------------------------------------------------------

def test_marshall_plan_validates_against_the_catalog(catalog) -> None:
    plan = load_plan(ROOT / "data" / "events" / "marshall2021" / "PLAN.yaml", catalog)
    assert plan.event == "marshall2021"
    by_id = {entry.request_id: entry for entry in plan.entries}
    # The perimeter is pinned by IRWIN id, never by a name match.
    assert "attr_IrwinID" in by_id["marshall_perimeter"].fetch["where"]
    # The prereg's pre-ignition NDVI window is pinned verbatim.
    assert by_id["marshall_ndvi_pre"].fetch["datetime"] == "2021-11-01T00:00:00Z/2021-12-29T23:59:59Z"
    # Fuel comes from the pre-2021 LANDFIRE edition, not LF2024.
    assert by_id["marshall_fbfm40_lf2016"].request.source_id == "landfire_lf2016_fbfm40"


def test_wrc_v1_stays_unplannable_until_bytes_arrive(catalog) -> None:
    spec = catalog.source("usfs_rds_wrc_v1")
    assert spec.status == "registered_only"
    assert "file_drop" in spec.notes
