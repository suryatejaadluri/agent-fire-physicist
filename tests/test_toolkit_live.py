from __future__ import annotations

from pathlib import Path

import pytest

from src.agent.tools import BuildingRecord, PhysicsToolkit
from src.config import FUEL_MODELS, PROJECT_ROOT, SB40_TO_SPREAD_RATE
from src.spatial.analysis import load_fire_perimeter


PARADISE_SPOT = {
    "building_id": "paradise_station_1",
    "lat": 39.7596,
    "lon": -121.6219,
}

FLAGSHIP_RASTERS = [
    PROJECT_ROOT / "data/external/dem/paradise_dem_3dep.tif",
    PROJECT_ROOT / "data/external/landfire/fbfm40.tif",
    PROJECT_ROOT / "data/external/nlcd/tree_canopy_cover.tif",
    PROJECT_ROOT / "data/external/ndvi/camp_fire_ndvi_pre.tif",
    PROJECT_ROOT / "data/processed/camp_fire_final.geojson",
]


def _require_local_data() -> None:
    missing = [path for path in FLAGSHIP_RASTERS if not path.exists()]
    if missing:
        skipped = ", ".join(str(path.relative_to(PROJECT_ROOT)) for path in missing)
        pytest.skip(f"local flagship raster data absent in this checkout: {skipped}")


def _live_toolkit() -> PhysicsToolkit:
    _require_local_data()
    perimeter = load_fire_perimeter(PROJECT_ROOT / "data/processed/camp_fire_final.geojson")
    building = BuildingRecord(
        building_id=PARADISE_SPOT["building_id"],
        lat=PARADISE_SPOT["lat"],
        lon=PARADISE_SPOT["lon"],
    )
    toolkit = PhysicsToolkit(perimeter, [building])
    toolkit.load_rasters()
    return toolkit


def test_live_physics_toolkit_loads_all_flagship_rasters() -> None:
    toolkit = _live_toolkit()

    assert toolkit._dem_data is not None
    assert toolkit._dem_transform is not None
    assert toolkit._dem_crs is not None
    assert toolkit._terrain_grids is not None
    assert toolkit._fuel_data is not None
    assert toolkit._fuel_transform is not None
    assert toolkit._fuel_crs is not None
    assert toolkit._fuel_nodata is not None
    assert toolkit._canopy_data is not None
    assert toolkit._canopy_transform is not None
    assert toolkit._canopy_crs is not None
    assert toolkit._canopy_nodata is not None
    assert toolkit._ndvi_data is not None
    assert toolkit._ndvi_transform is not None
    assert toolkit._ndvi_crs is not None


def test_live_physics_toolkit_samples_flagship_rasters_sanely() -> None:
    toolkit = _live_toolkit()
    building_id = PARADISE_SPOT["building_id"]

    terrain = toolkit._get_terrain(building_id)
    canopy = toolkit._get_canopy(building_id)
    fuel = toolkit._get_fuel(building_id)
    vegetation = toolkit._get_vegetation(building_id)

    assert 500.0 <= terrain["elevation_m"] <= 600.0
    assert terrain["data_source"] == "DEM"
    assert 0.0 <= canopy["canopy_cover_pct"] <= 100.0
    assert canopy["data_source"] == "NLCD"
    assert fuel["raw_fuel_model"] in (set(FUEL_MODELS) | set(SB40_TO_SPREAD_RATE))
    assert fuel["data_source"] == "LANDFIRE FBFM40"
    assert -1.0 <= vegetation["ndvi"] <= 1.0
    assert vegetation["data_source"] == "Sentinel-2"


def test_live_physics_toolkit_missing_required_raster_fails(tmp_path: Path) -> None:
    _require_local_data()
    perimeter = load_fire_perimeter(PROJECT_ROOT / "data/processed/camp_fire_final.geojson")
    building = BuildingRecord(
        building_id=PARADISE_SPOT["building_id"],
        lat=PARADISE_SPOT["lat"],
        lon=PARADISE_SPOT["lon"],
    )
    toolkit = PhysicsToolkit(perimeter, [building])

    with pytest.raises(FileNotFoundError, match="Missing required flagship raster"):
        toolkit.load_rasters(canopy_path=tmp_path / "missing_canopy.tif")
