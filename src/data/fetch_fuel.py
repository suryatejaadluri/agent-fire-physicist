"""LANDFIRE fuel model raster loading."""

import numpy as np
import rasterio
from rasterio.transform import rowcol

from src.config import FUEL_MODELS, SB40_TO_SPREAD_RATE
from src.data.raster_utils import lonlat_to_raster_xy


def load_fuel_raster(path):
    """Load LANDFIRE FBFM40 fuel model raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs


def get_fuel_model_at(lat, lon, data, transform, crs=None):
    """Get fuel model code at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            value = data[row, col]
            if np.ma.is_masked(value) or not np.isfinite(value):
                return 0
            return int(value)
        return 0
    except Exception:
        return 0


def get_base_spread_rate(fuel_model: int) -> float:
    """Return the base spread rate for Anderson 13 or SB40 fuel models."""
    if fuel_model in FUEL_MODELS:
        return float(FUEL_MODELS[fuel_model][0])
    return float(SB40_TO_SPREAD_RATE.get(fuel_model, 0.0))
