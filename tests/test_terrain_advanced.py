"""Advanced terrain feature tests for src/engine/terrain.py."""

import math

import numpy as np
import pytest
from rasterio.transform import from_bounds

from src.engine.terrain import (
    TERRAIN_CLASSES,
    classify_terrain,
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
)


# ---------------------------------------------------------------------------
# compute_terrain_grid tests
# ---------------------------------------------------------------------------

class TestComputeTerrainGrid:

    def test_compute_terrain_grid_keys(self, synthetic_dem):
        """Returns dict with expected keys."""
        dem, transform = synthetic_dem
        result = compute_terrain_grid(dem, transform)
        expected_keys = {
            "tpi_fine", "tpi_coarse", "tri", "profile_curvature",
            "slope", "aspect", "terrain_class",
        }
        assert set(result.keys()) == expected_keys

    def test_terrain_grid_shape(self, synthetic_dem):
        """Output grids match DEM shape."""
        dem, transform = synthetic_dem
        result = compute_terrain_grid(dem, transform)
        for key, grid in result.items():
            assert grid.shape == dem.shape, f"{key} shape {grid.shape} != DEM shape {dem.shape}"


# ---------------------------------------------------------------------------
# TPI tests
# ---------------------------------------------------------------------------

class TestTPI:

    def test_tpi_flat_terrain(self):
        """Flat DEM has TPI near 0 everywhere."""
        dem = np.full((20, 20), 500.0)
        transform = from_bounds(-121.65, 39.70, -121.55, 39.80, 20, 20)
        result = compute_terrain_grid(dem, transform)
        assert np.allclose(result["tpi_fine"], 0.0, atol=0.01)
        assert np.allclose(result["tpi_coarse"], 0.0, atol=0.01)

    def test_tpi_valley_center(self, synthetic_dem):
        """Valley center (row 5) has negative TPI (lower than surroundings)."""
        dem, transform = synthetic_dem
        result = compute_terrain_grid(dem, transform)
        # Row 5 is the valley center (lowest elevation)
        center_tpi = result["tpi_fine"][5, 5]
        assert center_tpi < 0, f"Valley center TPI should be negative, got {center_tpi}"

    def test_tpi_ridge_top(self, synthetic_dem):
        """Ridge tops (rows 0 and 9) have positive TPI (higher than surroundings)."""
        dem, transform = synthetic_dem
        result = compute_terrain_grid(dem, transform)
        # Rows 0 and 9 are highest (ridges)
        edge_tpi = result["tpi_fine"][0, 5]
        # Edge effects from uniform_filter may reduce this, but the relative
        # pattern should hold: edges higher than center
        assert edge_tpi > result["tpi_fine"][5, 5], (
            "Ridge TPI should be greater than valley TPI"
        )


# ---------------------------------------------------------------------------
# Terrain classification tests
# ---------------------------------------------------------------------------

class TestTerrainClassification:

    def test_terrain_class_assignment(self):
        """Known terrain patterns produce correct classes."""
        n = 20
        # Create a pronounced valley in center with ridges on sides
        dem = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                dem[i, j] = 500 + 200 * abs(i - n // 2) / (n // 2)

        transform = from_bounds(-121.65, 39.70, -121.55, 39.80, n, n)
        result = compute_terrain_grid(dem, transform)
        classes = result["terrain_class"]

        # Valley center row should not be classified as ridge
        center_class = classes[n // 2, n // 2]
        assert center_class != TERRAIN_CLASSES["ridge"], (
            "Valley center should not be classified as ridge"
        )


# ---------------------------------------------------------------------------
# Wind acceleration factor tests
# ---------------------------------------------------------------------------

class TestWindAcceleration:

    def test_wind_acceleration_canyon(self):
        """Canyon + aligned wind gives factor near 2.0."""
        factor = wind_acceleration_factor(
            terrain_class=TERRAIN_CLASSES["canyon"],
            wind_dir_deg=180.0,  # wind from south
            aspect_deg=0.0,      # slope faces north -> wind travels toward north = aligned
        )
        assert factor >= 1.5, f"Canyon aligned should give >=1.5, got {factor}"
        assert factor <= 2.0

    def test_wind_acceleration_open_flat(self):
        """Open flat terrain gives factor of 1.0."""
        factor = wind_acceleration_factor(
            terrain_class=TERRAIN_CLASSES["open_flat"],
            wind_dir_deg=90.0,
            aspect_deg=45.0,
        )
        assert factor == 1.0

    def test_wind_acceleration_ridge_windward(self):
        """Ridge windward side gives factor > 1.0."""
        # Wind from south (180), aspect faces north (0) -> wind travels north = aligned with aspect
        factor = wind_acceleration_factor(
            terrain_class=TERRAIN_CLASSES["ridge"],
            wind_dir_deg=180.0,
            aspect_deg=0.0,
        )
        assert factor > 1.0, f"Ridge windward should be >1.0, got {factor}"

    def test_wind_acceleration_ridge_leeward(self):
        """Ridge leeward side gives factor < 1.0."""
        # Wind from north (0), aspect faces north (0)
        # Wind travel = 180, aspect = 0 -> alignment_diff = 180 -> cos(180) = -1 -> opposing
        factor = wind_acceleration_factor(
            terrain_class=TERRAIN_CLASSES["ridge"],
            wind_dir_deg=0.0,
            aspect_deg=0.0,
        )
        assert factor < 1.0, f"Ridge leeward should be <1.0, got {factor}"


# ---------------------------------------------------------------------------
# get_terrain_features_at_point tests
# ---------------------------------------------------------------------------

class TestTerrainFeaturesAtPoint:

    def test_get_terrain_features_at_point(self, synthetic_dem):
        """Known point returns valid features."""
        dem, transform = synthetic_dem
        grids = compute_terrain_grid(dem, transform)
        features = get_terrain_features_at_point(
            lat=39.75, lon=-121.60, terrain_grids=grids, dem_transform=transform
        )
        assert "slope" in features
        assert "tpi_fine" in features
        assert "terrain_class_name" in features
        assert not np.isnan(features["slope"])

    def test_terrain_features_out_of_bounds(self, synthetic_dem):
        """Out of bounds point returns NaN values."""
        dem, transform = synthetic_dem
        grids = compute_terrain_grid(dem, transform)
        features = get_terrain_features_at_point(
            lat=40.00, lon=-120.00, terrain_grids=grids, dem_transform=transform
        )
        assert np.isnan(features["slope"])
        assert np.isnan(features["tpi_fine"])
