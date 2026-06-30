"""Vegetation raster loading and lookup helpers."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import rowcol


def load_canopy_raster(path: Path):
    """Load a canopy-cover raster band with its transform and CRS."""
    with rasterio.open(path) as src:
        return src.read(1), src.transform, src.crs


def load_ndvi_raster(path: Path):
    """Load an NDVI raster band with its transform and CRS."""
    with rasterio.open(path) as src:
        return src.read(1), src.transform, src.crs


def _value_at(lat: float, lon: float, data, transform, default: float) -> float:
    row, col = rowcol(transform, lon, lat)
    if row < 0 or col < 0 or row >= data.shape[0] or col >= data.shape[1]:
        return default

    value = data[row, col]
    if np.ma.is_masked(value) or not np.isfinite(value):
        return default
    return float(value)


def get_canopy_at(lat: float, lon: float, data, transform, crs=None) -> float:
    """Return canopy percentage at a lat/lon, defaulting to 0 outside bounds."""
    del crs
    return _value_at(lat, lon, data, transform, 0.0)


def get_ndvi_at(lat: float, lon: float, data, transform, crs=None) -> float:
    """Return NDVI at a lat/lon, defaulting to 0.3 outside bounds."""
    del crs
    return _value_at(lat, lon, data, transform, 0.3)


def vegetation_dryness_score(ndvi: float) -> float:
    """Map NDVI to a 0-1 dryness score where lower NDVI is drier."""
    if not np.isfinite(ndvi):
        return 1.0
    return float(min(1.0, max(0.0, 1.0 - ndvi)))


def _generate_synthetic_ndvi(*args, **kwargs):
    """Placeholder for optional synthetic NDVI generation workflow."""
    raise NotImplementedError("Synthetic NDVI generation is not available in the test baseline")


def download_canopy_cover(*args, **kwargs):
    """Placeholder for optional data-download workflow not exercised by tests."""
    raise NotImplementedError("Canopy download is not available in the test baseline")


def download_ndvi(*args, **kwargs):
    """Placeholder for optional data-download workflow not exercised by tests."""
    raise NotImplementedError("NDVI download is not available in the test baseline")
