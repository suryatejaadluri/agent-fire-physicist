"""Executor contracts: staging-only, resumable, typed refusals (no network).

Every HTTP interaction goes through the stub client pattern shared with
test_fetch_connectors.py; the DINS-points transform is pinned byte-for-byte
against the original ``scripts/acquire/la_fires.py`` implementation.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")
rasterio = pytest.importorskip("rasterio", reason="rasterio not installed (gate venv runs this)")

import numpy as np  # noqa: E402
from pyproj import Transformer  # noqa: E402
from rasterio.transform import from_bounds  # noqa: E402

from src import receipts  # noqa: E402
from src.fetch import transforms as transforms_mod  # noqa: E402
from src.fetch.executor import ExecutorError, run_plan  # noqa: E402
from src.fetch.plan import PLAN_SCHEMA, parse_plan  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CATALOG = load_catalog()

BBOX = [-118.23, 34.11, -117.98, 34.25]
WINDOW = {"start": "2025-01-07T00:00:00+00:00", "end": "2025-02-28T23:59:59+00:00"}


def load_script(name: str):
    path = ROOT / "scripts" / "acquire" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"{name}_for_fetch_executor_test", path)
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
        self.calls.append({"method": method, "url": url, "params": params})
        if not self.responses:
            raise AssertionError(f"unexpected network call: {method} {url}")
        return self.responses.pop(0)


class DeadClient:
    """Every request fails at the socket level (source-death simulation)."""

    def request(self, *args, **kwargs):
        raise ConnectionError("upstream is gone")


DINS_FIELDS = ["OBJECTID", "GLOBALID", "DAMAGE"]
DINS_FEATURES = [
    {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-118.1, 34.2]},
        "properties": {"OBJECTID": 1, "GLOBALID": "g1", "DAMAGE": "Destroyed (>50%)"},
    },
    {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [-118.05, 34.15]},
        "properties": {"OBJECTID": 2, "GLOBALID": "g2", "DAMAGE": "No Damage"},
    },
    {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [0.0, 0.0]},
        "properties": {"OBJECTID": 3, "GLOBALID": "g3", "DAMAGE": "Destroyed (>50%)"},
    },
]


def dins_responses():
    info = {
        "maxRecordCount": 2000,
        "objectIdField": "OBJECTID",
        "fields": [{"name": name} for name in DINS_FIELDS],
    }
    count = {"count": len(DINS_FEATURES)}
    page = {"type": "FeatureCollection", "features": DINS_FEATURES}
    return [
        StubResponse(json_data=info),
        StubResponse(json_data=count),
        StubResponse(json_data=page),
    ]


def dins_plan(event="testevent", with_transform=True):
    doc = {
        "schema": PLAN_SCHEMA,
        "event": event,
        "event_window": {
            "start": "2025-01-07T00:00:00+00:00",
            "end": "2025-01-31T23:59:59+00:00",
        },
        "requests": [
            {
                "id": "eaton_dins",
                "variable": "damage_labels",
                "source": "calfire_dins_2025",
                "endpoint_params": {"fire": "Eaton"},
                "bbox": BBOX,
                "time_window": WINDOW,
                "fetch": {"where": "1=1"},
                "outputs": ["eaton/eaton_dins_raw.geojson"],
            },
        ],
    }
    if with_transform:
        doc["transforms"] = [
            {
                "id": "eaton_dins_points",
                "kind": "dins_points",
                "from": "eaton_dins",
                "output": "eaton/eaton_dins_points.csv",
                "params": {"fire": "eaton"},
            },
        ]
    return parse_plan(doc, CATALOG)


def make_tiff_bytes(tmp_path, bbox=BBOX, dtype="float32", epsg=3857):
    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    minx, miny = transformer.transform(bbox[0], bbox[1])
    maxx, maxy = transformer.transform(bbox[2], bbox[3])
    path = tmp_path / "fixture.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=8,
        width=8,
        count=1,
        dtype=dtype,
        crs=f"EPSG:{epsg}",
        transform=from_bounds(minx, miny, maxx, maxy, 8, 8),
    ) as dst:
        dst.write(np.ones((8, 8), dtype=dtype), 1)
    return path.read_bytes()


def dem_plan():
    return parse_plan(
        {
            "schema": PLAN_SCHEMA,
            "event": "testevent",
            "event_window": {
                "start": "2025-01-07T00:00:00+00:00",
                "end": "2025-01-31T23:59:59+00:00",
            },
            "requests": [
                {
                    "id": "eaton_dem",
                    "variable": "dem",
                    "source": "usgs_3dep_imageserver",
                    "bbox": BBOX,
                    "time_window": {
                        "start": "2024-01-01T00:00:00+00:00",
                        "end": "2025-01-06T23:59:59+00:00",
                    },
                    "fetch": {"cell_size_m": 30, "pixel_type": "F32"},
                    "outputs": ["eaton/rasters/eaton_dem_3dep.tif"],
                },
            ],
        },
        CATALOG,
    )


def test_feature_plan_runs_green(tmp_path):
    staging = tmp_path / "staging"
    client = StubClient(dins_responses())
    report = run_plan(dins_plan(), staging, client=client, catalog=CATALOG)

    assert report.complete
    record = report.records[0]
    assert record.status == "fetched"
    assert record.result is not None
    assert record.result.temporal_class == "post_event_evaluation_only"

    # The data file is deterministic: the retrieval timestamp lives in the
    # receipt, never in the bytes (ADR-002 decision 5).
    raw = json.loads((staging / "eaton/eaton_dins_raw.geojson").read_text())
    assert "retrieved_at" not in raw["metadata"]
    assert raw["metadata"]["downloaded_count"] == 3
    receipt = receipts.load_receipt(staging / "receipts" / "eaton_dins.fetch.json")
    assert receipt["upstream"]["retrieved_at"]
    assert receipt["temporal_class"] == "post_event_evaluation_only"
    assert receipt["checks"]

    # Transform derived the labeled points inside the bbox only.
    csv_text = (staging / "eaton/eaton_dins_points.csv").read_text()
    assert csv_text.splitlines()[0] == "fire,source_objectid,source_globalid,lon,lat,damage_label,is_destroyed"
    assert len(csv_text.splitlines()) == 3  # header + 2 in-bbox labeled points
    assert report.transforms[0].status == "derived"
    assert report.transforms[0].sha256 == receipts.sha256_file(
        staging / "eaton/eaton_dins_points.csv"
    )


def test_resume_skips_the_network(tmp_path):
    staging = tmp_path / "staging"
    run_plan(dins_plan(), staging, client=StubClient(dins_responses()), catalog=CATALOG)
    before = receipts.sha256_file(staging / "eaton/eaton_dins_raw.geojson")

    # Second run gets a client with zero queued responses: any network call
    # would raise AssertionError inside the stub.
    report = run_plan(dins_plan(), staging, client=StubClient([]), catalog=CATALOG)
    assert report.records[0].status == "resumed"
    assert report.complete
    assert receipts.sha256_file(staging / "eaton/eaton_dins_raw.geojson") == before


def test_stale_staging_refetches(tmp_path):
    staging = tmp_path / "staging"
    run_plan(dins_plan(), staging, client=StubClient(dins_responses()), catalog=CATALOG)
    (staging / "eaton/eaton_dins_raw.geojson").write_text("{tampered")

    report = run_plan(dins_plan(), staging, client=StubClient(dins_responses()), catalog=CATALOG)
    assert report.records[0].status == "fetched"
    assert report.complete


def test_dead_source_is_typed_unfilled_not_crash(tmp_path):
    report = run_plan(dins_plan(), tmp_path / "staging", client=DeadClient(), catalog=CATALOG)
    record = report.records[0]
    assert record.status == "unfilled"
    assert "SourceUnavailable" in record.error
    assert not report.complete
    # The dependent transform is skipped with the reason attached.
    assert report.transforms[0].status == "skipped"
    assert "unfilled" in report.transforms[0].error


def test_staging_under_data_is_refused():
    with pytest.raises(ExecutorError, match="staging"):
        run_plan(
            dins_plan(),
            receipts.PROJECT_ROOT / "data" / "nested_staging",
            client=StubClient([]),
            catalog=CATALOG,
        )


def test_image_plan_runs_green(tmp_path):
    tiff = make_tiff_bytes(tmp_path)
    info = {
        "name": "3DEPElevation",
        "extent": {"spatialReference": {"latestWkid": 3857}},
    }
    client = StubClient(
        [
            StubResponse(json_data=info),
            StubResponse(content=tiff, headers={"content-type": "image/tiff"}),
        ]
    )
    staging = tmp_path / "staging"
    report = run_plan(dem_plan(), staging, client=client, catalog=CATALOG)
    assert report.complete
    record = report.records[0]
    assert record.result.upstream.extra["service_wkid"] == 3857
    assert (staging / "eaton/rasters/eaton_dem_3dep.tif").read_bytes() == tiff
    # exportImage was called with the plan's pixel type.
    assert client.calls[-1]["params"]["pixelType"] == "F32"


def test_failed_check_blocks_completeness(tmp_path):
    # Upstream drops the DAMAGE field: schema check must FAIL and the report
    # must not be complete (lock_pack will refuse it).
    broken = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-118.1, 34.2]},
            "properties": {"OBJECTID": 1, "GLOBALID": "g1"},
        },
    ]
    info = {"maxRecordCount": 2000, "objectIdField": "OBJECTID",
            "fields": [{"name": "OBJECTID"}, {"name": "GLOBALID"}]}
    client = StubClient(
        [
            StubResponse(json_data=info),
            StubResponse(json_data={"count": 1}),
            StubResponse(json_data={"type": "FeatureCollection", "features": broken}),
        ]
    )
    report = run_plan(
        dins_plan(with_transform=False), tmp_path / "staging", client=client, catalog=CATALOG
    )
    assert not report.complete
    assert any(check.name.startswith("schema:") for check in report.failed_checks)


def test_dins_points_transform_matches_la_fires_byte_for_byte(tmp_path):
    la_fires = load_script("la_fires")
    data = {"type": "FeatureCollection", "features": DINS_FEATURES}

    fire = la_fires.FIRES["eaton"]
    script_csv = tmp_path / "script.csv"
    script_report = la_fires.extract_dins_points(fire, data, script_csv)

    raw = tmp_path / "raw.geojson"
    raw.write_text(json.dumps(data), encoding="utf-8")
    spine_csv = tmp_path / "spine.csv"
    spine_report = transforms_mod.dins_points(
        raw, spine_csv, bbox=fire.bbox, params={"fire": "eaton"}
    )

    assert spine_csv.read_bytes() == script_csv.read_bytes()
    assert spine_report["written_points"] == script_report["written_points"]
    assert spine_report["excluded_count"] == script_report["excluded_count"]
