"""Fuel-model raster loading and lookup helpers."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import rowcol

from src.config import FUEL_MODELS, SB40_TO_SPREAD_RATE


def load_fuel_raster(path: Path):
    """Load a fuel model raster band with its transform and CRS."""
    with rasterio.open(path) as src:
        return src.read(1), src.transform, src.crs


def get_fuel_model_at(lat: float, lon: float, data, transform, crs=None) -> int:
    """Return the fuel model at a lat/lon, or 0 for out-of-bounds/nodata."""
    del crs
    row, col = rowcol(transform, lon, lat)
    if row < 0 or col < 0 or row >= data.shape[0] or col >= data.shape[1]:
        return 0

    value = data[row, col]
    if np.ma.is_masked(value) or not np.isfinite(value):
        return 0
    return int(value)


def get_base_spread_rate(fuel_model: int) -> float:
    """Return the configured base spread rate for Anderson 13 or SB40 fuel models."""
    if fuel_model in FUEL_MODELS:
        return float(FUEL_MODELS[fuel_model][0])
    return float(SB40_TO_SPREAD_RATE.get(fuel_model, 0.0))


def download_landfire_fbfm40(*args, **kwargs):
    """Placeholder for optional data-download workflow not exercised by tests."""
    raise NotImplementedError("LANDFIRE download is not available in the test baseline")
