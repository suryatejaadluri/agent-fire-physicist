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
