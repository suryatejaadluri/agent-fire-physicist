"""
Distance calculations for spatial analysis.
"""

import math
from functools import lru_cache

from shapely.geometry import Point
from shapely.ops import transform as transform_geometry
from pyproj import Transformer

from src.config import EARTH_RADIUS_M, DEGREES_TO_METERS

METRIC_CRS = "EPSG:3310"


@lru_cache(maxsize=1)
def _wgs84_to_metric_transformer() -> Transformer:
    return Transformer.from_crs("EPSG:4326", METRIC_CRS, always_xy=True)


_METRIC_PERIMETER_CACHE = {}


def _metric_perimeter(perimeter):
    key = id(perimeter)
    cached = _METRIC_PERIMETER_CACHE.get(key)
    if cached is not None and cached[0] is perimeter:
        return cached[1]

    transformer = _wgs84_to_metric_transformer()
    metric = transform_geometry(transformer.transform, perimeter)
    _METRIC_PERIMETER_CACHE[key] = (perimeter, metric)
    return metric


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance between two points in meters using Haversine formula."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return EARTH_RADIUS_M * c


def signed_distance_to_perimeter(lon: float, lat: float, perimeter) -> float:
    """
    Signed distance from point to fire perimeter edge in meters.

    Negative = inside perimeter (deeper = more negative).
    Positive = outside perimeter.
    """
    p = Point(lon, lat)
    transformer = _wgs84_to_metric_transformer()
    x, y = transformer.transform(lon, lat)
    metric_point = Point(x, y)
    metric_perimeter = _metric_perimeter(perimeter)
    distance_m = metric_point.distance(metric_perimeter.boundary)

    if perimeter.contains(p):
        return -distance_m
    return distance_m


def distance_from_origin(lon: float, lat: float, origin: tuple) -> float:
    """Distance from fire origin in meters."""
    dx = (lon - origin[0]) * DEGREES_TO_METERS * math.cos(math.radians(lat))
    dy = (lat - origin[1]) * DEGREES_TO_METERS
    return math.sqrt(dx**2 + dy**2)


def calculate_wind_exposure(lon: float, lat: float, fire_origin: tuple, wind_dir_deg: float) -> float:
    """
    Calculate if building is downwind from fire origin.

    Returns 0-1 score (1 = directly downwind, 0 = perpendicular/upwind).
    """
    dx = lon - fire_origin[0]
    dy = lat - fire_origin[1]

    angle_to_building = math.degrees(math.atan2(dx, dy)) % 360

    angle_diff = abs(angle_to_building - wind_dir_deg)
    if angle_diff > 180:
        angle_diff = 360 - angle_diff

    return max(0, 1 - (angle_diff / 90))
