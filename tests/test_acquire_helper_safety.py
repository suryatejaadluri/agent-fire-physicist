from __future__ import annotations

import importlib.util
import math
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_road_accessibility_defaults_to_untracked_derived_output() -> None:
    module = load_module(
        ROOT / "scripts" / "acquire" / "road_accessibility.py",
        "road_accessibility_for_test",
    )

    args = module.build_parser().parse_args([])

    assert args.output == module.DEFAULT_OUTPUT
    assert module.DEFAULT_OUTPUT.parts[-2:] == ("derived", "building_accessibility.json")
    assert module.DEFAULT_OUTPUT.resolve() not in module.manifest_paths()


def test_road_accessibility_refuses_manifest_locked_output() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "road_accessibility.py"),
            "--output",
            "data/building_accessibility.json",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "Refusing to overwrite manifest-locked output" in result.stdout + result.stderr


def test_quarantined_viirs_script_is_inert_by_default() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "quarantine" / "construct_viirs_perimeters.py"),
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    assert "quarantined" in result.stdout.lower()


def test_ndvi_writer_preserves_nan_nodata_and_valid_zero() -> None:
    np = pytest.importorskip("numpy")
    module = load_module(ROOT / "scripts" / "acquire" / "download_ndvi.py", "download_ndvi_for_test")
    captured = {}

    class FakeDataset:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, traceback) -> None:
            return None

        def write(self, data, band) -> None:
            captured["written"] = data.copy()
            captured["band"] = band

    class FakeRasterio:
        def open(self, path, mode, **profile):
            captured["path"] = path
            captured["mode"] = mode
            captured["profile"] = profile
            return FakeDataset()

    ndvi = np.array([[np.nan, 0.0, 0.42]], dtype=np.float64)
    module.write_ndvi_raster(
        ROOT / "derived" / "test_ndvi.tif",
        ndvi,
        crs="EPSG:4326",
        transform="fake-transform",
        rasterio_module=FakeRasterio(),
    )

    assert captured["mode"] == "w"
    assert captured["band"] == 1
    assert math.isnan(captured["profile"]["nodata"])
    assert captured["written"].dtype == np.float32
    assert math.isnan(float(captured["written"][0, 0]))
    assert captured["written"][0, 1] == pytest.approx(0.0)
