"""Vegetation data loading: canopy cover, NDVI."""

import numpy as np
import rasterio
from rasterio.transform import rowcol

from src.data.raster_utils import lonlat_to_raster_xy


def load_canopy_raster(path):
    """Load NLCD tree canopy cover raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs


def get_canopy_at(lat, lon, data, transform, crs=None):
    """Get canopy cover percentage at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            val = float(data[row, col])
            if np.isnan(val) or val < 0 or val > 100:
                return 0.0
            return val
        return 0.0
    except Exception:
        return 0.0


def load_ndvi_raster(path):
    """Load NDVI raster (Sentinel-2 derived)."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs


def get_ndvi_at(lat, lon, data, transform, crs=None):
    """Get NDVI value at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            val = float(data[row, col])
            if np.isnan(val):
                return 0.3
            return val
        return 0.3
    except Exception:
        return 0.3


def vegetation_dryness_score(ndvi: float) -> float:
    """Convert NDVI to a 0-1 dryness score where lower NDVI is drier."""
    if not np.isfinite(ndvi):
        return 1.0
    return float(min(1.0, max(0.0, 1.0 - ndvi)))
