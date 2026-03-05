"""Shared test fixtures."""

import os

import numpy as np
import pytest
import geopandas as gpd
from shapely.geometry import Point, Polygon


@pytest.fixture
def camp_fire_origin():
    return (-121.4377, 39.8103)


@pytest.fixture
def sample_perimeter():
    """A simple rectangular perimeter for testing."""
    return Polygon([
        (-121.65, 39.70),
        (-121.55, 39.70),
        (-121.55, 39.80),
        (-121.65, 39.80),
        (-121.65, 39.70),
    ])


@pytest.fixture
def building_inside():
    """A building inside the sample perimeter."""
    return {"lat": 39.75, "lon": -121.60}


@pytest.fixture
def building_outside():
    """A building outside the sample perimeter."""
    return {"lat": 39.85, "lon": -121.60}


@pytest.fixture
def building_on_edge():
    """A building on the perimeter edge."""
    return {"lat": 39.70, "lon": -121.60}


@pytest.fixture
def synthetic_parcels_gdf():
    """5x5 grid of parcels at known coordinates for neighborhood/cascade tests."""
    points = []
    for i in range(5):
        for j in range(5):
            lat = 39.75 + i * 0.001  # ~111m spacing
            lon = -121.60 + j * 0.001
            points.append({"geometry": Point(lon, lat), "id": i * 5 + j})
    return gpd.GeoDataFrame(points, crs="EPSG:4326")


@pytest.fixture
def synthetic_dem():
    """Small DEM array with known slope/valley/ridge for terrain tests.
    10x10 grid: valley in center (row 5), ridges at edges."""
    dem = np.zeros((10, 10))
    for i in range(10):
        for j in range(10):
            # Valley at center (row 5), ridges at edges
            dem[i, j] = 500 + 100 * abs(i - 5) / 5.0
    # Simple transform: 30m resolution, origin at (-121.65, 39.80)
    from rasterio.transform import from_bounds
    transform = from_bounds(-121.65, 39.70, -121.55, 39.80, 10, 10)
    return dem, transform


@pytest.fixture
def camp_fire_perimeter():
    """Load actual Camp Fire perimeter for integration tests, or create synthetic."""
    perimeter_path = os.path.join("data", "processed", "camp_fire_final.geojson")
    if os.path.exists(perimeter_path):
        from src.spatial.analysis import load_fire_perimeter
        return load_fire_perimeter(perimeter_path)
    # Fallback: synthetic perimeter around Paradise
    return Polygon([
        (-121.65, 39.70), (-121.50, 39.70),
        (-121.50, 39.85), (-121.65, 39.85),
        (-121.65, 39.70),
    ])


@pytest.fixture
def fuel_model_raster_mock():
    """Small FBFM40-like array with fuel models 1, 4, 9 for testing."""
    data = np.array([
        [1, 1, 4, 4, 9],
        [1, 1, 4, 4, 9],
        [4, 4, 4, 9, 9],
        [9, 9, 9, 9, 9],
        [9, 9, 9, 9, 9],
    ], dtype=np.int32)
    from rasterio.transform import from_bounds
    transform = from_bounds(-121.65, 39.70, -121.55, 39.80, 5, 5)
    return data, transform
