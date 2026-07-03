from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_audit_module():
    path = ROOT / "scripts" / "run_gis_cross_check_audit.py"
    spec = importlib.util.spec_from_file_location("gis_cross_check_audit_for_test", path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_sample_alignment_fails_without_crs_transform_and_passes_with_it(tmp_path: Path) -> None:
    np = pytest.importorskip("numpy")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin
    from rasterio.warp import transform

    module = load_audit_module()
    lon = -121.6219
    lat = 39.7596
    x, y = transform("EPSG:4326", "EPSG:5070", [lon], [lat])
    pixel_size = 30.0
    raster_path = tmp_path / "tiny_5070.tif"
    transform_5070 = from_origin(x[0] - 150.0, y[0] + 150.0, pixel_size, pixel_size)
    data = np.full((10, 10), 42, dtype=np.int16)

    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=data.shape[0],
        width=data.shape[1],
        count=1,
        dtype=data.dtype,
        crs="EPSG:5070",
        transform=transform_5070,
        nodata=-9999,
    ) as dst:
        dst.write(data, 1)

    points = [(lon, lat)]
    correct = module.sample_raster_points(raster_path, points, transform_points=True)
    wrong = module.sample_raster_points(raster_path, points, transform_points=False)

    assert correct.status == "PASS"
    assert correct.on_raster_rate == pytest.approx(1.0)
    assert correct.valid_value_rate == pytest.approx(1.0)
    assert wrong.status == "FAIL"
    assert wrong.on_raster_rate == pytest.approx(0.0)


def test_zero_overlap_bounds_check_is_not_reported_as_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    np = pytest.importorskip("numpy")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    module = load_audit_module()
    raster_path = tmp_path / "tiny.tif"
    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=4,
        width=4,
        count=1,
        dtype="uint8",
        crs="EPSG:4326",
        transform=from_origin(-121.8, 39.9, 0.01, 0.01),
    ) as dst:
        dst.write(np.ones((4, 4), dtype="uint8"), 1)

    monkeypatch.setattr(module, "repo_path", lambda path: raster_path)
    far_vector = module.VectorExtent(
        name="far_vector",
        path="synthetic.geojson",
        crs="EPSG:4326",
        bounds=(-10.0, -10.0, -9.0, -9.0),
    )

    check = module.run_bounds_checks(["tiny.tif"], [far_vector])[0]

    assert check.vector_coverage_rate == 0.0
    assert check.status != "PASS"


def test_expected_zero_overlap_bounds_check_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    np = pytest.importorskip("numpy")
    rasterio = pytest.importorskip("rasterio")
    from rasterio.transform import from_origin

    module = load_audit_module()
    raster_path = tmp_path / "tiny.tif"
    with rasterio.open(
        raster_path,
        "w",
        driver="GTiff",
        height=4,
        width=4,
        count=1,
        dtype="uint8",
        crs="EPSG:4326",
        transform=from_origin(-121.8, 39.9, 0.01, 0.01),
    ) as dst:
        dst.write(np.ones((4, 4), dtype="uint8"), 1)

    monkeypatch.setattr(module, "repo_path", lambda path: raster_path)
    far_vector = module.VectorExtent(
        name="far_vector",
        path="synthetic.geojson",
        crs="EPSG:4326",
        bounds=(-10.0, -10.0, -9.0, -9.0),
    )

    check = module.run_bounds_checks(
        ["tiny.tif"],
        [far_vector],
        relationships={("tiny.tif", "far_vector"): 0.95},
    )[0]

    assert check.vector_coverage_rate == 0.0
    assert check.status == "FAIL"
    assert check.threshold == pytest.approx(0.95)


def test_flagship_bounds_relationships_cover_canonical_perimeter_and_buildings() -> None:
    module = load_audit_module()
    expected_vectors = {
        "camp_fire_final_perimeter",
        "camp_fire_area_buildings",
        "microsoft_buildings",
    }

    for raster in module.FLAGSHIP_RASTER_BOUND_LABELS:
        declared_vectors = {
            vector
            for candidate_raster, vector in module.FLAGSHIP_BOUNDS_RELATIONSHIPS
            if candidate_raster == raster
        }
        assert expected_vectors <= declared_vectors
        assert "camp_fire_2018_perimeter" not in declared_vectors

    assert all(
        0.0 < threshold <= 1.0
        for threshold in module.FLAGSHIP_BOUNDS_RELATIONSHIPS.values()
    )
