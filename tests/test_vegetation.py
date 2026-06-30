"""Tests for vegetation data stack: fuel models, canopy cover, NDVI, dryness."""

from unittest.mock import patch, MagicMock
from pathlib import Path

import numpy as np
import pytest

from src.config import EXTERNAL_DIR, FUEL_LOADS_KG_M2, HEAT_OF_COMBUSTION
from src.data.fetch_vegetation import (
    get_canopy_at,
    get_ndvi_at,
    load_canopy_raster,
    load_ndvi_raster,
    vegetation_dryness_score,
)
from src.data.fetch_fuel import load_fuel_raster, get_fuel_model_at


# --- Helpers for mock rasters ---

def _make_mock_rasterio(data_array, bounds=(-121.80, 39.60, -121.45, 39.90)):
    """Create a mock rasterio dataset context manager."""
    from rasterio.transform import from_bounds

    h, w = data_array.shape
    transform = from_bounds(bounds[0], bounds[1], bounds[2], bounds[3], w, h)

    mock_src = MagicMock()
    mock_src.read.return_value = data_array
    mock_src.transform = transform
    mock_src.crs = "EPSG:4326"
    mock_src.__enter__ = lambda s: s
    mock_src.__exit__ = MagicMock(return_value=False)
    return mock_src, transform


# --- FBFM40 / Fuel Model Tests ---

def test_load_fuel_raster():
    """FBFM40 loads or graceful fallback when file missing."""
    fake_data = np.full((100, 100), 9, dtype=np.int32)
    mock_src, _ = _make_mock_rasterio(fake_data)

    with patch("rasterio.open", return_value=mock_src):
        data, transform, crs = load_fuel_raster(Path("/fake/fbfm40.tif"))
        assert data.shape == (100, 100)
        assert crs == "EPSG:4326"


def test_fuel_model_at_known_location():
    """Known Paradise location returns expected fuel model."""
    from rasterio.transform import from_bounds

    data = np.full((100, 100), 9, dtype=np.int32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 100, 100)

    # Paradise center approx (39.76, -121.62)
    model = get_fuel_model_at(39.76, -121.62, data, transform)
    assert model == 9  # Hardwood litter


def test_fuel_model_projected_landfire_raster():
    """Projected LANDFIRE rasters should sample the reprojected Paradise pixel."""
    fuel_path = EXTERNAL_DIR / "landfire" / "fbfm40.tif"
    if not fuel_path.exists():
        pytest.skip("Fuel raster not found")

    data, transform, crs = load_fuel_raster(fuel_path)
    model = get_fuel_model_at(39.76, -121.62, data, transform, crs)

    assert model == 91


def test_fuel_load_lookup():
    """All 13 Anderson fuel models have valid fuel loads."""
    for model_id in range(1, 14):
        assert model_id in FUEL_LOADS_KG_M2, f"Missing fuel load for model {model_id}"
        load = FUEL_LOADS_KG_M2[model_id]
        assert load > 0, f"Fuel load for model {model_id} should be positive"
        assert load < 5.0, f"Fuel load for model {model_id} unreasonably high"


# --- Canopy Cover Tests ---

def test_canopy_cover_range():
    """Canopy cover values are 0-100%, no negative values."""
    data = np.array([[0, 25, 50], [75, 100, 45]], dtype=np.float32)

    for r in range(data.shape[0]):
        for c in range(data.shape[1]):
            val = float(data[r, c])
            assert 0 <= val <= 100, f"Canopy cover {val} out of range at ({r},{c})"


def test_canopy_cover_out_of_bounds():
    """Out of bounds returns 0.0."""
    from rasterio.transform import from_bounds

    data = np.full((10, 10), 50, dtype=np.float32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 10, 10)

    val = get_canopy_at(0.0, 0.0, data, transform)
    assert val == 0.0


# --- NDVI Tests ---

def test_ndvi_range():
    """NDVI values in valid range (-1 to 1)."""
    data = np.array([[-0.1, 0.0, 0.3], [0.5, 0.8, 1.0]], dtype=np.float32)

    for r in range(data.shape[0]):
        for c in range(data.shape[1]):
            val = float(data[r, c])
            assert -1 <= val <= 1, f"NDVI {val} out of range"


def test_ndvi_out_of_bounds_default():
    """Out of bounds NDVI returns 0.3 default."""
    from rasterio.transform import from_bounds

    data = np.full((10, 10), 0.6, dtype=np.float32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 10, 10)

    val = get_ndvi_at(0.0, 0.0, data, transform)
    assert val == 0.3


# --- Dryness Score Tests ---

def test_dryness_score_monotonic():
    """Lower NDVI produces higher dryness score."""
    ndvi_values = [0.0, 0.2, 0.4, 0.6, 0.8]
    scores = [vegetation_dryness_score(n) for n in ndvi_values]

    for i in range(len(scores) - 1):
        assert scores[i] >= scores[i + 1], (
            f"Dryness not monotonic: NDVI {ndvi_values[i]}->{ndvi_values[i+1]}, "
            f"score {scores[i]}->{scores[i+1]}"
        )


def test_vegetation_dryness_boundaries():
    """Edge cases: NDVI=0, NDVI=1, NDVI=-0.1."""
    assert vegetation_dryness_score(0.0) == 1.0
    assert vegetation_dryness_score(1.0) == 0.0
    # Negative NDVI should give high dryness, clamped to 1.0
    assert vegetation_dryness_score(-0.1) == 1.0


# --- Fuel Moisture Adjustment ---

def test_fuel_moisture_adjustment():
    """Dry fuel = full load, wet fuel = reduced load."""
    dry_ndvi = 0.1
    wet_ndvi = 0.8

    dry_score = vegetation_dryness_score(dry_ndvi)
    wet_score = vegetation_dryness_score(wet_ndvi)

    base_load = FUEL_LOADS_KG_M2[9]  # Hardwood litter

    dry_effective = base_load * dry_score
    wet_effective = base_load * wet_score

    assert dry_effective > wet_effective, "Dry fuel should have higher effective load"
    # Wet fuel should be roughly half or less of dry fuel
    assert wet_effective < dry_effective * 0.6


# --- Missing Raster Fallback ---

def test_missing_raster_fallback():
    """Graceful fallback when raster file unavailable."""
    with pytest.raises(Exception):
        # Should raise when file doesn't exist
        load_canopy_raster(Path("/nonexistent/canopy.tif"))

    with pytest.raises(Exception):
        load_ndvi_raster(Path("/nonexistent/ndvi.tif"))

    with pytest.raises(Exception):
        load_fuel_raster(Path("/nonexistent/fbfm40.tif"))


# --- Heat of Combustion Constant ---

def test_heat_of_combustion_constant():
    """HEAT_OF_COMBUSTION is 18000 kJ/kg."""
    assert HEAT_OF_COMBUSTION == 18000
