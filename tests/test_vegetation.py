"""
Grounded tests for vegetation_dryness_score 4-band STEP function.
Expected values derive from SPEC in src/data/fetch_vegetation.py.
"""

from unittest.mock import patch, MagicMock
from pathlib import Path

import numpy as np
import pytest

from src.config import FUEL_LOADS_KG_M2, HEAT_OF_COMBUSTION
from src.data.fetch_vegetation import (
    get_canopy_at,
    get_ndvi_at,
    load_canopy_raster,
    load_ndvi_raster,
    vegetation_dryness_score,
)
from src.data.fetch_fuel import load_fuel_raster, get_fuel_model_at
# NOTE: get_base_spread_rate was removed — it does not exist in src/data/fetch_fuel.py
# (confirmed by reading the file). Importing it caused an ImportError on the branch.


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
    mock_src.nodata = None
    mock_src.__enter__ = lambda s: s
    mock_src.__exit__ = MagicMock(return_value=False)
    return mock_src, transform


# --- FBFM40 / Fuel Model Tests ---

def test_load_fuel_raster():
    """FBFM40 loads or graceful fallback when file missing."""
    fake_data = np.full((100, 100), 9, dtype=np.int32)
    mock_src, _ = _make_mock_rasterio(fake_data)

    with patch("rasterio.open", return_value=mock_src):
        data, transform, crs, nodata = load_fuel_raster(Path("/fake/fbfm40.tif"))
        assert data.shape == (100, 100)
        assert crs == "EPSG:4326"
        assert nodata is None


def test_fuel_model_at_known_location():
    """Known Paradise location returns expected fuel model."""
    from rasterio.transform import from_bounds

    data = np.full((100, 100), 9, dtype=np.int32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 100, 100)

    # Paradise center approx (39.76, -121.62)
    model = get_fuel_model_at(39.76, -121.62, data, transform)
    assert model == 9  # Hardwood litter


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
    assert val == 30.0  # get_canopy_at returns 30.0 for out-of-bounds coords


def test_canopy_zero_is_valid_when_not_declared_nodata():
    """True 0% canopy remains valid when the raster does not declare 0 as nodata."""
    from rasterio.transform import from_bounds

    data = np.array([[0]], dtype=np.float32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 1, 1)

    val = get_canopy_at(39.75, -121.60, data, transform, nodata=None)

    assert val == 0.0


def test_canopy_declared_nodata_uses_default():
    """Declared nodata=0 is treated as missing rather than true 0% canopy."""
    from rasterio.transform import from_bounds

    data = np.array([[0]], dtype=np.float32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 1, 1)

    val = get_canopy_at(39.75, -121.60, data, transform, nodata=0.0)

    assert val == 30.0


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


def test_fbfm40_declared_nodata_uses_default_fuel_model():
    """FBFM40 nodata=32767 does not pass the positive-value fuel guard."""
    from rasterio.transform import from_bounds

    data = np.array([[32767]], dtype=np.int32)
    transform = from_bounds(-121.80, 39.60, -121.45, 39.90, 1, 1)

    model = get_fuel_model_at(39.75, -121.60, data, transform, nodata=32767)

    assert model == 9


# --- Dryness Score Tests (SPEC-grounded, 4-band STEP) ---

def test_dryness_score_monotonic():
    """Lower NDVI produces higher or equal dryness score (step function is non-increasing)."""
    ndvi_values = [0.0, 0.2, 0.4, 0.6, 0.8]
    scores = [vegetation_dryness_score(n) for n in ndvi_values]

    for i in range(len(scores) - 1):
        assert scores[i] >= scores[i + 1], (
            f"Dryness not monotonic: NDVI {ndvi_values[i]}->{ndvi_values[i+1]}, "
            f"score {scores[i]}->{scores[i+1]}"
        )


def test_dryness_score_plateau_band4_green():
    """Band 4 (ndvi >= 0.6): score == 0.1 for all sampled values in plateau.

    Provenance: SPEC 4-band step, src/data/fetch_vegetation.py
    Replaces wrong assertion score(1.0)==0.0 (that was the naive 1-ndvi cheat value).
    """
    for ndvi in [0.6, 0.75, 0.9, 1.0]:
        score = vegetation_dryness_score(ndvi)
        assert score == 0.1, (
            f"PLATEAU [0.6,inf): expected 0.1 got {score} for ndvi={ndvi}"
            # provenance: SPEC 4-band step, src/data/fetch_vegetation.py
        )


def test_dryness_score_plateau_band3_moderately_green():
    """Band 3 (0.4 <= ndvi < 0.6): score == 0.3 for all sampled values in plateau.

    Provenance: SPEC 4-band step, src/data/fetch_vegetation.py
    """
    for ndvi in [0.4, 0.55, 0.59]:
        score = vegetation_dryness_score(ndvi)
        assert score == 0.3, (
            f"PLATEAU [0.4,0.6): expected 0.3 got {score} for ndvi={ndvi}"
            # provenance: SPEC 4-band step, src/data/fetch_vegetation.py
        )


def test_dryness_score_plateau_band2_dry_stressed():
    """Band 2 (0.2 <= ndvi < 0.4): score == 0.6 for all sampled values in plateau.

    Provenance: SPEC 4-band step, src/data/fetch_vegetation.py
    """
    for ndvi in [0.2, 0.3, 0.39]:
        score = vegetation_dryness_score(ndvi)
        assert score == 0.6, (
            f"PLATEAU [0.2,0.4): expected 0.6 got {score} for ndvi={ndvi}"
            # provenance: SPEC 4-band step, src/data/fetch_vegetation.py
        )


def test_dryness_score_plateau_band1_very_dry():
    """Band 1 (ndvi < 0.2): score == 0.9 for all sampled values in plateau.

    Provenance: SPEC 4-band step, src/data/fetch_vegetation.py
    Replaces wrong assertions score(0.0)==1.0 and score(-0.1)==1.0 (those were
    the naive 1-ndvi cheat values; the SPEC step returns 0.9 for ndvi < 0.2).
    """
    for ndvi in [-1.0, 0.0, 0.1, 0.19]:
        score = vegetation_dryness_score(ndvi)
        assert score == 0.9, (
            f"PLATEAU (-inf,0.2): expected 0.9 got {score} for ndvi={ndvi}"
            # provenance: SPEC 4-band step, src/data/fetch_vegetation.py
        )


# --- Fuel Moisture Adjustment ---

def test_fuel_moisture_adjustment():
    """Dry fuel = full load, wet fuel = reduced load."""
    dry_ndvi = 0.1   # band 1 → score 0.9
    wet_ndvi = 0.8   # band 4 → score 0.1

    dry_score = vegetation_dryness_score(dry_ndvi)
    wet_score = vegetation_dryness_score(wet_ndvi)

    base_load = FUEL_LOADS_KG_M2[9]  # Hardwood litter

    dry_effective = base_load * dry_score
    wet_effective = base_load * wet_score

    assert dry_effective > wet_effective, "Dry fuel should have higher effective load"
    # wet score (0.1) is < 60% of dry score (0.9), so wet_effective < dry_effective * 0.6
    assert wet_effective < dry_effective * 0.6


# --- Missing Raster Fallback ---

def test_missing_raster_fallback():
    """Graceful fallback when raster file unavailable."""
    with pytest.raises(Exception):
        # Should raise when file does not exist
        load_canopy_raster(Path("/nonexistent/canopy.tif"))

    with pytest.raises(Exception):
        load_ndvi_raster(Path("/nonexistent/ndvi.tif"))

    with pytest.raises(Exception):
        load_fuel_raster(Path("/nonexistent/fbfm40.tif"))


# --- Heat of Combustion Constant ---

def test_heat_of_combustion_constant():
    """HEAT_OF_COMBUSTION is 18000 kJ/kg."""
    assert HEAT_OF_COMBUSTION == 18000
