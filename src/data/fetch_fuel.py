"""LANDFIRE fuel model raster loading."""

import numpy as np
import rasterio
from rasterio.transform import rowcol
from pyproj import Transformer

_transformers = {}


def _reproject_point(lat, lon, target_crs):
    crs_key = str(target_crs)
    if crs_key not in _transformers:
        _transformers[crs_key] = Transformer.from_crs(
            "EPSG:4326", target_crs, always_xy=True
        )
    return _transformers[crs_key].transform(lon, lat)


def load_fuel_raster(path):
    """Load LANDFIRE FBFM40 fuel model raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs


def get_fuel_model_at(lat, lon, data, transform, crs=None):
    """Get fuel model code at a lat/lon point."""
    try:
        if crs and str(crs) != "EPSG:4326":
            x, y = _reproject_point(lat, lon, crs)
        else:
            x, y = lon, lat
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            val = int(data[row, col])
            return val if val > 0 else 9
        return 9
    except Exception:
        return 9
