"""Vegetation data loading: canopy cover, NDVI."""

import numpy as np
import rasterio
from rasterio.transform import rowcol
from pyproj import Transformer


# Cache transformers per CRS
_transformers = {}


def _reproject_point(lat, lon, target_crs):
    """Reproject (lat, lon) from EPSG:4326 to target CRS."""
    crs_key = str(target_crs)
    if crs_key not in _transformers:
        _transformers[crs_key] = Transformer.from_crs(
            "EPSG:4326", target_crs, always_xy=True
        )
    x, y = _transformers[crs_key].transform(lon, lat)
    return x, y


def load_canopy_raster(path):
    """Load NLCD tree canopy cover raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs


def get_canopy_at(lat, lon, data, transform, crs=None):
    """Get canopy cover percentage at a lat/lon point."""
    try:
        if crs and str(crs) != "EPSG:4326":
            x, y = _reproject_point(lat, lon, crs)
        else:
            x, y = lon, lat
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            val = float(data[row, col])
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
        return data, src.transform, src.crs


def get_ndvi_at(lat, lon, data, transform, crs=None):
    """Get NDVI value at a lat/lon point."""
    try:
        if crs and str(crs) != "EPSG:4326":
            x, y = _reproject_point(lat, lon, crs)
        else:
            x, y = lon, lat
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
