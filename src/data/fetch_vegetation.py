"""Vegetation data loading: canopy cover, NDVI."""

import numpy as np
import rasterio
from rasterio.transform import rowcol

from src.data.raster_utils import lonlat_to_raster_xy


def load_canopy_raster(path):
    """Load NLCD tree canopy cover raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs, src.nodata


def get_canopy_at(lat, lon, data, transform, crs=None, nodata=None):
    """Get canopy cover percentage at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            raw_value = data[row, col]
            if np.ma.is_masked(raw_value):
                return 30.0
            val = float(raw_value)
            if nodata is not None and val == float(nodata):
                return 30.0
            if np.isnan(val) or val < 0 or val > 100:
                return 30.0
            return val
        return 30.0
    except Exception:
        return 30.0


def load_ndvi_raster(path):
    """Load NDVI raster (Sentinel-2 derived)."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs, src.nodata


def get_ndvi_at(lat, lon, data, transform, crs=None, nodata=None):
    """Get NDVI value at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            raw_value = data[row, col]
            if np.ma.is_masked(raw_value):
                return 0.3
            val = float(raw_value)
            if nodata is not None and val == float(nodata):
                return 0.3
            if np.isnan(val):
                return 0.3
            return val
        return 0.3
    except Exception:
        return 0.3


def vegetation_dryness_score(ndvi: float) -> float:
    """
    Convert NDVI to a dryness score (0-1, higher = drier).

    NDVI ranges: -1 to 1 (typical vegetation 0.2-0.8)
    Low NDVI = dry/dead vegetation = high dryness
    """
    if ndvi >= 0.6:
        return 0.1  # Green, healthy
    elif ndvi >= 0.4:
        return 0.3  # Moderately green
    elif ndvi >= 0.2:
        return 0.6  # Dry/stressed
    else:
        return 0.9  # Very dry/dead
