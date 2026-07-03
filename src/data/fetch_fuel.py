"""LANDFIRE fuel model raster loading."""

import rasterio
from rasterio.transform import rowcol

from src.data.raster_utils import lonlat_to_raster_xy


def load_fuel_raster(path):
    """Load LANDFIRE FBFM40 fuel model raster."""
    with rasterio.open(path) as src:
        data = src.read(1)
        return data, src.transform, src.crs, src.nodata


def get_fuel_model_at(lat, lon, data, transform, crs=None, nodata=None):
    """Get fuel model code at a lat/lon point."""
    try:
        x, y = lonlat_to_raster_xy(lat, lon, crs)
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            raw_value = data[row, col]
            if getattr(raw_value, "mask", False):
                return 9
            val = int(raw_value)
            if nodata is not None and float(val) == float(nodata):
                return 9
            return val if val > 0 else 9
        return 9
    except Exception:
        return 9
