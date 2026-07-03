from __future__ import annotations

import numpy as np
from rasterio.transform import from_origin
from rasterio.warp import transform

from src.engine.terrain import get_terrain_features_at_point


def test_terrain_sampler_reprojects_wgs84_point_to_dem_crs() -> None:
    lon = -121.6219
    lat = 39.7596
    x, y = transform("EPSG:4326", "EPSG:5070", [lon], [lat])
    terrain_grids = {
        "slope": np.array([[1.0, 2.0], [3.0, 4.0]]),
        "aspect": np.array([[10.0, 20.0], [30.0, 40.0]]),
        "terrain_class": np.array([[4, 5], [1, 2]]),
        "tpi_fine": np.array([[0.1, 0.2], [0.3, 0.4]]),
        "tpi_coarse": np.array([[1.1, 1.2], [1.3, 1.4]]),
        "tri": np.array([[2.1, 2.2], [2.3, 2.4]]),
        "profile_curvature": np.array([[3.1, 3.2], [3.3, 3.4]]),
    }
    dem_transform = from_origin(x[0] - 15.0, y[0] + 15.0, 30.0, 30.0)

    sampled = get_terrain_features_at_point(
        lat, lon, terrain_grids, dem_transform, "EPSG:5070"
    )

    assert sampled["slope"] == 1.0
    assert sampled["aspect"] == 10.0
    assert sampled["terrain_class"] == 4
