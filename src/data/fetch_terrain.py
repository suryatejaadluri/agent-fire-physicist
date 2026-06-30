"""Terrain raster loading and lookup helpers."""

from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import rowcol


def load_dem(path: Path):
    """Load a DEM raster band with its transform and CRS."""
    with rasterio.open(path) as src:
        return src.read(1), src.transform, src.crs


def get_elevation_at(lat: float, lon: float, data, transform) -> float:
    """Return elevation at a lat/lon, or NaN outside bounds/nodata."""
    row, col = rowcol(transform, lon, lat)
    if row < 0 or col < 0 or row >= data.shape[0] or col >= data.shape[1]:
        return float("nan")

    value = data[row, col]
    if np.ma.is_masked(value) or not np.isfinite(value):
        return float("nan")
    return float(value)


def get_slope_aspect(lat: float, lon: float, data, transform) -> tuple[float, float]:
    """Estimate local slope/aspect at a lat/lon from neighboring DEM cells."""
    row, col = rowcol(transform, lon, lat)
    if row <= 0 or col <= 0 or row >= data.shape[0] - 1 or col >= data.shape[1] - 1:
        return float("nan"), float("nan")

    window = data[row - 1: row + 2, col - 1: col + 2].astype(float)
    if not np.all(np.isfinite(window)):
        return float("nan"), float("nan")

    cell_x = abs(transform.a) or 1.0
    cell_y = abs(transform.e) or 1.0
    dzdx = ((window[0, 2] + 2 * window[1, 2] + window[2, 2])
            - (window[0, 0] + 2 * window[1, 0] + window[2, 0])) / (8 * cell_x)
    dzdy = ((window[2, 0] + 2 * window[2, 1] + window[2, 2])
            - (window[0, 0] + 2 * window[0, 1] + window[0, 2])) / (8 * cell_y)
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    aspect = (np.degrees(np.arctan2(dzdy, -dzdx)) + 360.0) % 360.0
    return float(slope), float(aspect)
