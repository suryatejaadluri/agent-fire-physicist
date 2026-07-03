"""Shared raster coordinate helpers."""

from functools import lru_cache

from pyproj import CRS, Transformer


WGS84 = CRS.from_epsg(4326)


@lru_cache(maxsize=16)
def _transformer_for(target_crs_text: str) -> Transformer:
    return Transformer.from_crs(
        WGS84, CRS.from_user_input(target_crs_text), always_xy=True
    )


def lonlat_to_raster_xy(lat: float, lon: float, raster_crs=None) -> tuple[float, float]:
    """Return x/y coordinates suitable for sampling a raster with its own CRS."""
    if raster_crs is None:
        return lon, lat

    crs = CRS.from_user_input(raster_crs)
    if crs == WGS84:
        return lon, lat

    return _transformer_for(crs.to_string()).transform(lon, lat)
