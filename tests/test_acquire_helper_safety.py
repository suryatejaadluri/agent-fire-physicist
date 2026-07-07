from __future__ import annotations

import importlib.util
import math
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
LOCKED_OUTPUT = "data/building_accessibility.json"
REFUSAL = "Refusing to overwrite manifest-locked output"


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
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
    assert "data" not in module.DEFAULT_OUTPUT.relative_to(ROOT).parts


def test_active_acquisition_helpers_default_to_untracked_derived_outputs() -> None:
    dem = load_module(ROOT / "scripts" / "acquire" / "download_dem_3dep.py", "dem_for_test")
    ndvi = load_module(ROOT / "scripts" / "acquire" / "download_ndvi.py", "ndvi_for_test")
    osm = load_module(ROOT / "scripts" / "acquire" / "download_osm.py", "osm_for_test")
    irwin = load_module(
        ROOT / "scripts" / "acquire" / "fetch_irwin_campfire.py",
        "irwin_for_test",
    )
    road = load_module(
        ROOT / "scripts" / "acquire" / "road_accessibility.py",
        "road_for_test",
    )

    checks = [
        dem.build_parser().parse_args([]).output,
        ndvi.build_parser().parse_args([]).output,
        osm.build_parser().parse_args([]).osm_output,
        osm.build_parser().parse_args([]).graphml_output,
        irwin.build_parser().parse_args([]).out_dir,
        road.build_parser().parse_args([]).osm,
        road.build_parser().parse_args([]).graphml,
        road.build_parser().parse_args([]).output,
    ]

    for path in checks:
        rel_parts = Path(path).relative_to(ROOT).parts
        assert rel_parts[0] == "derived"


def test_la_acquisition_requires_explicit_output_dir() -> None:
    module = load_module(ROOT / "scripts" / "acquire" / "la_fires.py", "la_fires_for_test")

    with pytest.raises(SystemExit):
        module.build_parser().parse_args([])


def test_la_acquisition_rejects_outputs_outside_la2025() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "la_fires.py"),
            "--out-dir",
            "derived/la2025",
            "--skip-rasters",
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "LA output must be under data/external/la2025" in combined
    assert "Traceback" not in combined


def test_road_accessibility_refuses_manifest_locked_output() -> None:
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "acquire" / "road_accessibility.py"),
            "--output",
            LOCKED_OUTPUT,
        ],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    assert result.returncode != 0
    combined = result.stdout + result.stderr
    assert REFUSAL in combined
    assert "Traceback" not in combined


def test_guard_refuses_manifest_locked_output_with_symlinked_data(tmp_path: Path) -> None:
    review_root = tmp_path / "review-checkout"
    review_root.mkdir()
    (review_root / "data").symlink_to(ROOT / "data", target_is_directory=True)

    code = (
        "from pathlib import Path\n"
        "import sys\n"
        "from scripts.acquire._guard import guard_manifest_locked_output\n"
        "root = Path(sys.argv[1])\n"
        "guard_manifest_locked_output(root / 'data' / 'building_accessibility.json', "
        "update_manifest=False, repo_root=root)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(review_root)],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert REFUSAL in combined
    assert LOCKED_OUTPUT in combined
    assert "Traceback" not in combined


def test_guard_refuses_locked_outputs_in_both_manifest_layouts(tmp_path: Path) -> None:
    """A locked file is refused at BOTH dual-layout locations, in either layout.

    Regression: after the ADR-001 M2 migration relocated the manifests to
    data/events/<event>/, a legacy-only guard found no manifest, and the
    refusal tests below launched REAL downloads instead of failing fast.
    """
    module = load_module(ROOT / "scripts" / "acquire" / "_guard.py", "guard_layouts_test")
    layouts = {
        "legacy": ("data/MANIFEST.sha256", "data/example.bin"),
        "events": ("data/events/camp2018/MANIFEST.sha256", "data/events/camp2018/example.bin"),
    }
    for layout, (manifest_rel, entry) in layouts.items():
        root = tmp_path / layout
        manifest = root / manifest_rel
        manifest.parent.mkdir(parents=True)
        manifest.write_text("0" * 64 + f"  {entry}\n", encoding="utf-8")
        for target in ("data/example.bin", "data/events/camp2018/example.bin"):
            with pytest.raises(SystemExit, match="manifest-locked"):
                module.guard_manifest_locked_output(
                    root / target, update_manifest=False, repo_root=root
                )
        module.guard_manifest_locked_output(
            root / "data/unlocked.bin", update_manifest=False, repo_root=root
        )


@pytest.mark.parametrize(
    ("script", "args"),
    [
        ("download_dem_3dep.py", ["--output", "data/external/dem/camp_fire_dem_10m.tif"]),
        ("download_ndvi.py", ["--output", "data/external/ndvi/camp_fire_ndvi_pre.tif"]),
        ("download_osm.py", ["--osm-output", LOCKED_OUTPUT]),
        ("fetch_irwin_campfire.py", ["--out-dir", "data/external/irwin"]),
        ("road_accessibility.py", ["--output", LOCKED_OUTPUT]),
    ],
)
def test_acquisition_helpers_refuse_manifest_locked_outputs(script: str, args: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "acquire" / script), *args],
        check=False,
        capture_output=True,
        text=True,
        cwd=ROOT,
    )

    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert REFUSAL in combined
    assert "Traceback" not in combined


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
