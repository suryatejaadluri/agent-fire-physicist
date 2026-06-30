import json
import subprocess
import sys
from pathlib import Path

import geopandas as gpd
import pytest
from shapely.geometry import Point

from scripts import acquire_verify


def test_verify_writes_locked_manifest_with_checksums(tmp_path):
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("lat,lon,value\n39.7,-121.6,1\n39.8,-121.5,2\n", encoding="utf-8")
    manifest_path = tmp_path / "MANIFEST.json"
    report_path = tmp_path / "VERIFY_REPORT.json"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/acquire_verify.py",
            "verify",
            "--dataset",
            "sample",
            "--file",
            str(csv_path),
            "--manifest",
            str(manifest_path),
            "--report-path",
            str(report_path),
            "--source",
            "unit test",
            "--source-url",
            "https://example.invalid/sample.csv",
            "--coverage-pct",
            "100",
            "--lock",
        ],
        check=False,
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["dataset"] == "sample"
    assert manifest["files"][0]["sha256"] == acquire_verify.sha256_file(csv_path)
    assert manifest["files"][0]["bytes"] == csv_path.stat().st_size
    assert manifest["source"] == "unit test"
    assert manifest["source_urls"] == ["https://example.invalid/sample.csv"]
    assert manifest["crs"] == "EPSG:4326"
    assert manifest["feature_count"] == 2
    assert manifest["coverage_pct"] == 100.0
    assert manifest["verify"]["critical"] == 0
    assert manifest["locked"] is True


def test_verify_exits_nonzero_on_critical_bad_lat_lon(tmp_path):
    csv_path = tmp_path / "bad_lat_lon.csv"
    csv_path.write_text("lat,lon,value\n139.7,-221.6,1\n", encoding="utf-8")
    manifest_path = tmp_path / "MANIFEST.json"
    report_path = tmp_path / "VERIFY_REPORT.json"

    result = subprocess.run(
        [
            sys.executable,
            "scripts/acquire_verify.py",
            "verify",
            "--dataset",
            "bad",
            "--file",
            str(csv_path),
            "--manifest",
            str(manifest_path),
            "--report-path",
            str(report_path),
            "--source",
            "unit test",
            "--lock",
        ],
        check=False,
        cwd=Path(__file__).resolve().parents[1],
        text=True,
        capture_output=True,
    )

    assert result.returncode != 0
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["verify"]["status"] == "fail"
    assert manifest["verify"]["critical"] >= 1
    assert manifest["locked"] is False


def test_clean_camp_fire_reports_derived_drop_counts(monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    processed = data_dir / "processed"
    processed.mkdir(parents=True)
    pd = pytest.importorskip("pandas")

    pd.DataFrame(
        {
            "lat": [39.7, 39.8],
            "lon": [-121.6, -121.5],
            "mostly_null": [None, None],
            "kept": [1, 2],
        }
    ).to_csv(processed / "camp_fire_clean.csv", index=False)
    gpd.GeoDataFrame(
        {
            "id": [1, 2],
            "incidentname": ["CAMP", "CAMP"],
            "fireyear": [2018, 2018],
            "latest": ["Y", "Y"],
        },
        geometry=[Point(-121.6, 39.7), Point(-121.6, 39.7)],
        crs="EPSG:4326",
    ).to_file(processed / "camp_fire_2018_perimeter.geojson", driver="GeoJSON")

    monkeypatch.setattr(acquire_verify, "DATA_DIR", data_dir)
    report = acquire_verify.clean_camp_fire(tmp_path / "out", null_threshold=0.9)

    assert report["csv"]["columns_dropped"] == ["mostly_null"]
    assert report["csv"]["columns_dropped_count"] == 1
    assert report["perimeter"]["duplicate_geometries_dropped"] == 1
    assert report["perimeter"]["non_target_perimeters_dropped"] == 0
    assert (tmp_path / "out" / "camp_fire_clean_layer1.csv").exists()
    assert (tmp_path / "out" / "camp_fire_2018_perimeter_layer1.geojson").exists()
