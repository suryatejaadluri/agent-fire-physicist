"""DEM terrain data loading."""

import numpy as np
import rasterio
from rasterio.transform import rowcol

from src.data.raster_utils import lonlat_to_raster_xy


def load_dem(path):
    """Load DEM GeoTIFF and return (data, transform, crs)."""
    with rasterio.open(path) as src:
        data = src.read(1).astype(np.float64)
        return data, src.transform, src.crs


def get_elevation_at(lat, lon, dem_data, dem_transform, crs=None):
    """Return DEM elevation at a lat/lon point, or NaN outside bounds/nodata."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(dem_transform, x, y)
        if row < 0 or col < 0 or row >= dem_data.shape[0] or col >= dem_data.shape[1]:
            return float("nan")

        value = dem_data[row, col]
        if np.ma.is_masked(value) or not np.isfinite(value):
            return float("nan")
        return float(value)
    except Exception:
        return float("nan")


def get_slope_aspect(lat, lon, dem_data, dem_transform, cell_size_m=30.0, crs=None):
    """
    Compute slope and aspect at a lat/lon point from DEM.

    Returns (slope_degrees, aspect_degrees).
    """
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(dem_transform, x, y)
        if row < 1 or row >= dem_data.shape[0] - 1:
            return 0.0, 0.0
        if col < 1 or col >= dem_data.shape[1] - 1:
            return 0.0, 0.0

        # 3x3 neighborhood
        z = dem_data[row - 1:row + 2, col - 1:col + 2]
        if z.shape != (3, 3) or np.any(np.isnan(z)):
            return 0.0, 0.0

        # Horn's method for slope/aspect
        dzdx = ((z[0, 2] + 2 * z[1, 2] + z[2, 2]) -
                (z[0, 0] + 2 * z[1, 0] + z[2, 0])) / (8 * cell_size_m)
        dzdy = ((z[2, 0] + 2 * z[2, 1] + z[2, 2]) -
                (z[0, 0] + 2 * z[0, 1] + z[0, 2])) / (8 * cell_size_m)

        slope_rad = np.arctan(np.sqrt(dzdx ** 2 + dzdy ** 2))
        slope_deg = np.degrees(slope_rad)

        aspect_rad = np.arctan2(-dzdy, dzdx)
        aspect_deg = np.degrees(aspect_rad)
        aspect_deg = (90 - aspect_deg) % 360

        return float(slope_deg), float(aspect_deg)
    except Exception:
        return 0.0, 0.0
