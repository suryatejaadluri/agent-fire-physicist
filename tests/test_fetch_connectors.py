"""Connector request-building and offline execution contracts (no live network).

Every HTTP interaction goes through stub clients; the equivalence tests pin
extracted logic against the original scripts loaded the way
test_acquire_helper_safety.py loads them.
"""

from __future__ import annotations

import importlib.util
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import pytest

# GitHub CI installs a fixed dependency list without PyYAML; the full catalog
# suite runs on the review-gate venv (requirements.lock pins PyYAML==6.0.3).
pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")

from src import receipts  # noqa: E402
from src.fetch.connectors import ConnectorError, SourceUnavailable  # noqa: E402
from src.fetch.connectors import arcgis, file_drop, http_tile  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402
from src.fetch.types import FetchRequest, SourceSpec, TemporalSpec  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    # Harvested one-offs live in scripts/acquire/ while active; the smoke-exposure
    # pair was retired to attic/smoke-exposure/ (see its POSTMORTEM.md).
    candidates = [
        ROOT / "scripts" / "acquire" / f"{name}.py",
        ROOT / "attic" / "smoke-exposure" / f"{name}.py",
    ]
    path = next(p for p in candidates if p.is_file())
    spec = importlib.util.spec_from_file_location(f"{name}_for_fetch_connector_test", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class StubResponse:
    def __init__(self, status_code=200, json_data=None, content=b"", headers=None, text=""):
        self.status_code = status_code
        self._json = json_data
        self.content = content
        self.headers = headers or {}
        self.text = text

    def json(self):
        return self._json


class StubClient:
    """Returns queued responses in order and records every request made."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, headers=None, params=None, content=None):
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "params": params,
             "content": content}
        )
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


# A GRIB .idx fixture in the archive's line format: seq:byte_offset:date:var:level:fcst
IDX_FIXTURE = "\n".join(
    [
        "1:0:d=2025010718:REFC:entire atmosphere:anl:",
        "2:120:d=2025010718:MASSDEN:8 m above ground:anl:",
        "3:340:d=2025010718:GUST:surface:anl:",
    ]
)
MASSDEN_TOKEN = ":MASSDEN:8 m above ground:"


# ---------------------------------------------------------------------------
# http_tile: request building
# ---------------------------------------------------------------------------

def test_build_get_renders_only_from_the_registered_template(catalog) -> None:
    spec = catalog.source("usgs_3dep_s3_tiles")
    prepared = http_tile.build_get(spec, {"res": "13", "tile": "n40w122"})
    assert prepared.method == "GET"
    assert prepared.url == (
        "https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/"
        "n40w122/USGS_13_n40w122.tif"
    )
    with pytest.raises(ValueError):
        http_tile.build_get(spec, {"res": "13", "tile": "https://evil.example.com"})


def test_range_header_matches_the_hrrr_script_construction(catalog) -> None:
    spec = catalog.source("noaa_hrrr_conus")
    params = {"day": "20250107", "hour": "18"}
    open_ended = http_tile.build_range_get(spec, params, start=120, end_inclusive=None)
    bounded = http_tile.build_range_get(spec, params, start=120, end_inclusive=339)
    # fetch_hrrr_smoke_la2025.py: f"bytes={start}-" if end is None else f"bytes={start}-{end}"
    assert open_ended.headers["Range"] == "bytes=120-"
    assert bounded.headers["Range"] == "bytes=120-339"
    with pytest.raises(ConnectorError, match="invalid byte range"):
        http_tile.build_range_get(spec, params, start=200, end_inclusive=100)


def test_idx_url_is_the_grib_url_plus_idx(catalog) -> None:
    spec = catalog.source("noaa_hrrr_conus")
    prepared = http_tile.build_idx_get(spec, {"day": "20181108", "hour": "12"})
    assert prepared.url.endswith("hrrr.20181108/conus/hrrr.t12z.wrfsfcf00.grib2.idx")


def test_grib_idx_byte_range_matches_the_harvested_parser() -> None:
    hrrr_script = load_script("fetch_hrrr_smoke_la2025")
    ours = http_tile.grib_idx_byte_range(IDX_FIXTURE, MASSDEN_TOKEN)
    theirs = hrrr_script.massden_byte_range(IDX_FIXTURE)
    assert ours == theirs == (120, 339)

    tail = "\n".join(IDX_FIXTURE.splitlines()[:2])  # MASSDEN as the final message
    assert http_tile.grib_idx_byte_range(tail, MASSDEN_TOKEN) == (120, None)
    assert hrrr_script.massden_byte_range(tail) == (120, None)

    with pytest.raises(ConnectorError, match="exactly one"):
        http_tile.grib_idx_byte_range("1:0:d=x:GUST:surface:anl:", MASSDEN_TOKEN)
    with pytest.raises(ConnectorError, match="exactly one"):
        http_tile.grib_idx_byte_range(IDX_FIXTURE + "\n4:400" + MASSDEN_TOKEN, MASSDEN_TOKEN)


def test_overpass_post_body_matches_download_osm_encoding(catalog) -> None:
    spec = catalog.source("overpass_osm")
    query = '[out:xml][timeout:120];(way["highway"](39.62,-121.85,39.83,-121.38););out body;'
    prepared = http_tile.build_post_form(spec, {"data": query})
    # download_osm.py: urllib.parse.urlencode({"data": query}).encode()
    assert prepared.content == urllib.parse.urlencode({"data": query}).encode()
    assert prepared.method == "POST"
    assert prepared.url == spec.endpoint

    with pytest.raises(ConnectorError, match="not derived"):
        http_tile.build_post_form(spec, {"data": query}, endpoint_url="https://evil.example.com")
    mirror = spec.mirrors[0]
    assert http_tile.build_post_form(spec, {"data": query}, endpoint_url=mirror).url == mirror


def test_candidate_urls_keep_the_scripts_failover_order(catalog) -> None:
    spec = catalog.source("overpass_osm")
    urls = http_tile.candidate_urls(spec)
    assert urls[0] == spec.endpoint
    assert tuple(urls[1:]) == spec.mirrors


# ---------------------------------------------------------------------------
# http_tile: execution against stub clients
# ---------------------------------------------------------------------------

def test_execute_retries_then_raises_typed_unavailability(catalog) -> None:
    spec = catalog.source("ics209_plus_figshare")
    client = StubClient([ConnectionError("boom"), ConnectionError("boom"), ConnectionError("boom")])
    with pytest.raises(SourceUnavailable, match="boom"):
        http_tile.execute(http_tile.build_get(spec), client)
    assert len(client.calls) == http_tile.FETCH_ATTEMPTS


def test_execute_with_failover_walks_the_mirror_list(catalog) -> None:
    spec = catalog.source("overpass_osm")
    prepared = [
        http_tile.PreparedRequest(method="GET", url=url)
        for url in http_tile.candidate_urls(spec)
    ]
    client = StubClient([StubResponse(status_code=504), StubResponse(content=b"<osm/>")])
    used, response = http_tile.execute_with_failover(prepared, client, attempts=1)
    assert used.url == spec.mirrors[0]
    assert response.content == b"<osm/>"

    exhausted = StubClient([StubResponse(status_code=500)] * 4)
    with pytest.raises(SourceUnavailable):
        http_tile.execute_with_failover(prepared, exhausted, attempts=1)


def test_download_hashes_at_write_time_and_refuses_bad_status(
    catalog, tmp_path: Path
) -> None:
    spec = catalog.source("usgs_3dep_s3_tiles")
    prepared = http_tile.build_get(spec, {"res": "13", "tile": "n40w122"})

    ok = http_tile.download(
        prepared, StubClient([StubResponse(content=b"tile-bytes")]), tmp_path / "tile.tif"
    )
    assert ok["sha256"] == receipts.sha256_file(tmp_path / "tile.tif")
    assert ok["bytes"] == len(b"tile-bytes")

    missing = http_tile.download(
        prepared, StubClient([StubResponse(status_code=404)]), tmp_path / "missing.tif"
    )
    assert missing["error"] == "HTTP 404"
    assert not (tmp_path / "missing.tif").exists()


# ---------------------------------------------------------------------------
# arcgis: request building + paged assembly
# ---------------------------------------------------------------------------

def test_page_query_params_walk_offsets_like_query_all_features() -> None:
    pages = arcgis.page_query_params(
        where="1=1", total=4500, max_records=2000, object_id_field="OBJECTID"
    )
    assert [page["resultOffset"] for page in pages] == [0, 2000, 4000]
    for page in pages:
        assert page["f"] == "geojson"
        assert page["where"] == "1=1"
        assert page["outFields"] == "*"
        assert page["returnGeometry"] == "true"
        assert page["outSR"] == 4326
        assert page["orderByFields"] == "OBJECTID"
        assert page["resultRecordCount"] == 2000
    assert arcgis.page_query_params(
        where="1=1", total=0, max_records=2000, object_id_field="OBJECTID"
    ) == []
    with pytest.raises(ConnectorError):
        arcgis.page_query_params(where="1=1", total=1, max_records=0, object_id_field="OID")


def test_fetch_all_features_counts_then_pages(catalog) -> None:
    spec = catalog.source("calfire_dins_2025")
    params = {"fire": "Eaton"}
    features_a = [{"type": "Feature", "id": 1}, {"type": "Feature", "id": 2}]
    features_b = [{"type": "Feature", "id": 3}]
    client = StubClient(
        [
            StubResponse(json_data={
                "maxRecordCount": 2,
                "objectIdField": "OBJECTID",
                "fields": [{"name": "OBJECTID"}, {"name": "DAMAGE"}],
            }),
            StubResponse(json_data={"count": 3}),
            StubResponse(json_data={"type": "FeatureCollection", "features": features_a}),
            StubResponse(json_data={"type": "FeatureCollection", "features": features_b}),
        ]
    )

    collection = arcgis.fetch_all_features(spec, client, where="1=1", params=params)

    assert collection["features"] == features_a + features_b
    meta = collection["metadata"]
    assert meta["source_url"] == spec.render_endpoint(params)
    assert meta["reported_count"] == 3
    assert meta["downloaded_count"] == 3
    assert meta["fields"] == ["OBJECTID", "DAMAGE"]

    info_call, count_call, page_one, page_two = client.calls
    assert info_call["params"] == {"f": "json"}
    assert count_call["params"]["returnCountOnly"] == "true"
    assert page_one["url"].endswith("/query")
    assert page_one["params"]["resultOffset"] == 0
    assert page_two["params"]["resultOffset"] == 2


def test_arcgis_error_payloads_are_refused(catalog) -> None:
    spec = catalog.source("frap_fire_perimeters")
    client = StubClient([StubResponse(json_data={"error": {"code": 400, "message": "bad"}})])
    with pytest.raises(ConnectorError, match="ArcGIS error"):
        arcgis.layer_info(spec, client)


def test_export_image_query_reprojects_into_the_service_crs() -> None:
    from pyproj import Transformer

    bbox = (-118.75, 33.98, -118.40, 34.13)
    info = {"name": "demo", "extent": {"spatialReference": {"latestWkid": 5070}}}
    query = arcgis.build_export_image_query(info, bbox, cell_size_m=30, pixel_type="F32")

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    left, bottom, right, top = transformer.transform_bounds(*bbox, densify_pts=21)
    assert query["bbox"] == f"{left},{bottom},{right},{top}"
    assert query["bboxSR"] == 5070
    assert query["imageSR"] == 5070
    assert query["format"] == "tiff"
    assert query["noDataInterpretation"] == "esriNoDataMatchAny"
    assert query["pixelType"] == "F32"
    width, height = (int(part) for part in query["size"].split(","))
    assert 1 <= width <= arcgis.MAX_EXPORT_PIXELS
    assert 1 <= height <= arcgis.MAX_EXPORT_PIXELS

    # A continent-sized request hits the harvested 8000-pixel cap, never more.
    huge = arcgis.build_export_image_query(info, (-124.0, 32.0, -114.0, 42.0), cell_size_m=1)
    assert huge["size"] == f"{arcgis.MAX_EXPORT_PIXELS},{arcgis.MAX_EXPORT_PIXELS}"

    with pytest.raises(ConnectorError, match="spatial reference"):
        arcgis.build_export_image_query({"name": "x", "extent": {}}, bbox)


def test_export_image_bbox_covers_the_whole_wgs84_rectangle_in_conic_crs() -> None:
    # Regression for the two-corner reprojection clip: transforming only the
    # SW and NE corners into EPSG:5070 left the NW/SE corners of the Eaton
    # plan bbox ~5.3 km outside the query box on both Y edges (Palisades:
    # ~7.5 km). Every corner and edge point of the requested WGS84 rectangle
    # must land inside the service-CRS bbox — expand-to-cover, never clip.
    from pyproj import Transformer

    bbox = (-118.23, 34.11, -117.98, 34.25)  # eaton, data/events/la2025/PLAN.yaml
    info = {"name": "LF2024", "extent": {"spatialReference": {"latestWkid": 5070}}}
    query = arcgis.build_export_image_query(info, bbox, cell_size_m=30, pixel_type="S16")
    left, bottom, right, top = (float(part) for part in query["bbox"].split(","))

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:5070", always_xy=True)
    steps = 20
    lons = [bbox[0] + (bbox[2] - bbox[0]) * i / steps for i in range(steps + 1)]
    lats = [bbox[1] + (bbox[3] - bbox[1]) * i / steps for i in range(steps + 1)]
    edge_points = (
        [(lon, bbox[1]) for lon in lons]
        + [(lon, bbox[3]) for lon in lons]
        + [(bbox[0], lat) for lat in lats]
        + [(bbox[2], lat) for lat in lats]
    )
    slack = 1e-6  # float slop only; any real clip is thousands of metres
    for lon, lat in edge_points:
        x, y = transformer.transform(lon, lat)
        assert left - slack <= x <= right + slack, f"({lon}, {lat}) clipped in x: {x}"
        assert bottom - slack <= y <= top + slack, f"({lon}, {lat}) clipped in y: {y}"


def test_export_image_refuses_json_disguised_as_imagery(catalog) -> None:
    spec = catalog.source("landfire_fbfm40")
    info = {"name": "LF2024", "extent": {"spatialReference": {"latestWkid": 5070}}}
    ok_client = StubClient(
        [
            StubResponse(json_data=info),
            StubResponse(content=b"II*tiff", headers={"content-type": "image/tiff"}),
        ]
    )
    content, record = arcgis.export_image(
        spec, ok_client, bbox_wgs84=(-118.75, 33.98, -118.40, 34.13), pixel_type="S16"
    )
    assert content == b"II*tiff"
    assert record["service_name"] == "LF2024"
    assert record["service_wkid"] == 5070

    err_client = StubClient(
        [
            StubResponse(json_data=info),
            StubResponse(
                content=b"{}", headers={"content-type": "application/json"}, text='{"error":1}'
            ),
        ]
    )
    with pytest.raises(ConnectorError, match="JSON error"):
        arcgis.export_image(spec, err_client, bbox_wgs84=(-118.75, 33.98, -118.40, 34.13))


# ---------------------------------------------------------------------------
# file_drop: operator-supplied files with a provenance sidecar
# ---------------------------------------------------------------------------

def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


EVENT_WINDOW = (utc(2025, 1, 7, 18), utc(2025, 1, 31, 23))


def drop_spec() -> SourceSpec:
    return SourceSpec(
        source_id="vendor_drop_demo",
        name="Commercial vendor drop (test fixture)",
        connector="file_drop",
        protocol="manual",
        endpoint="https://vendor.example.com/exports",
        variables=("perimeter",),
        license="vendor terms on file",
        temporal=TemporalSpec(model="revisioned", version_published=utc(2024, 12, 1)),
        negative_control="TODO",
        replayable=False,
    )


def drop_request() -> FetchRequest:
    return FetchRequest(
        variable="perimeter",
        source_id="vendor_drop_demo",
        bbox=(-118.75, 33.98, -118.40, 34.13),
        time_window=(utc(2024, 12, 1), utc(2024, 12, 31)),
    )


def test_file_drop_stages_hashes_and_computes_temporal_class(tmp_path: Path) -> None:
    dropped = tmp_path / "incoming" / "vendor.geojson"
    dropped.parent.mkdir()
    dropped.write_text('{"type": "FeatureCollection", "features": []}')
    staging = tmp_path / "staging"

    result = file_drop.ingest(
        drop_spec(),
        drop_request(),
        [dropped],
        provenance={"urls": ["https://vendor.example.com/exports/42"],
                    "retrieved_at": "2026-07-07T00:00:00+00:00"},
        staging_dir=staging,
        event_window=EVENT_WINDOW,
    )

    staged = staging / "vendor.geojson"
    assert result.files == (staged,)
    assert staged.read_bytes() == dropped.read_bytes()
    assert list(result.sha256.values()) == [receipts.sha256_file(staged)]
    # version_published 2024-12-01 predates the 2025-01-07 ignition.
    assert result.temporal_class == "forecast_clean"
    assert result.upstream.license == "vendor terms on file"


def test_file_drop_refusals(tmp_path: Path) -> None:
    dropped = tmp_path / "vendor.geojson"
    dropped.write_text("{}")
    staging = tmp_path / "staging"
    good_provenance = {"urls": ["https://vendor.example.com/x"], "retrieved_at": "2026-07-07"}

    with pytest.raises(ConnectorError, match="missing required keys"):
        file_drop.ingest(
            drop_spec(), drop_request(), [dropped],
            provenance={"urls": ["https://vendor.example.com/x"]},
            staging_dir=staging, event_window=EVENT_WINDOW,
        )
    with pytest.raises(ConnectorError, match="does not exist"):
        file_drop.ingest(
            drop_spec(), drop_request(), [tmp_path / "ghost.bin"],
            provenance=good_provenance, staging_dir=staging, event_window=EVENT_WINDOW,
        )
    with pytest.raises(ConnectorError, match="not a file_drop source"):
        wrong = drop_request()
        file_drop.ingest(
            dataclasses_replace_connector(drop_spec()), wrong, [dropped],
            provenance=good_provenance, staging_dir=staging, event_window=EVENT_WINDOW,
        )

    file_drop.ingest(
        drop_spec(), drop_request(), [dropped],
        provenance=good_provenance, staging_dir=staging, event_window=EVENT_WINDOW,
    )
    with pytest.raises(ConnectorError, match="refusing to overwrite"):
        file_drop.ingest(
            drop_spec(), drop_request(), [dropped],
            provenance=good_provenance, staging_dir=staging, event_window=EVENT_WINDOW,
        )


def dataclasses_replace_connector(spec: SourceSpec) -> SourceSpec:
    import dataclasses

    return dataclasses.replace(spec, connector="http_tile")
