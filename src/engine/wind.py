"""
Wind exposure model relative to fire PERIMETER (not origin).

The old model computed wind exposure as the bearing from fire ORIGIN to building,
which produces near-zero signal at the perimeter edges where it matters most.

This module computes exposure relative to the NEAREST point on the fire perimeter,
capturing the directional push of wind-driven fire/embers toward specific buildings.
"""

import math

from shapely.geometry import Point
from shapely.ops import nearest_points

from src.config import DEGREES_TO_METERS


def compute_wind_exposure_perimeter(
    building_lon: float,
    building_lat: float,
    fire_perimeter,
    wind_dir_deg: float,
) -> float:
    """
    Wind exposure score relative to the nearest fire perimeter edge.

    Logic:
      1. Find the nearest point on the perimeter boundary to the building.
      2. Compute the bearing FROM that perimeter point TO the building.
      3. Compare that bearing with the wind direction.
         wind_dir_deg=45 means wind blows FROM NE TO SW, so the
         "push direction" (where embers/heat go) is 45 + 180 = 225 (SW).
      4. If the building lies in the direction the wind is pushing
         (bearing aligns with push direction), it gets high exposure.

    Args:
        building_lon: Building longitude (EPSG:4326).
        building_lat: Building latitude (EPSG:4326).
        fire_perimeter: Shapely geometry of the fire perimeter (Polygon/MultiPolygon).
        wind_dir_deg: Wind origin direction in degrees (0=N, 45=NE, 90=E, etc.).
                      Wind blows FROM this direction.

    Returns:
        Score 0.0 to 1.0. 1.0 = directly downwind of nearest perimeter point.
    """
    building_pt = Point(building_lon, building_lat)
    boundary = fire_perimeter.boundary

    # Nearest point on perimeter boundary
    _, nearest_on_boundary = nearest_points(building_pt, boundary)

    perim_lon = nearest_on_boundary.x
    perim_lat = nearest_on_boundary.y

    # Vector from perimeter point to building (in approximate meters)
    dx = (building_lon - perim_lon) * DEGREES_TO_METERS * math.cos(math.radians(building_lat))
    dy = (building_lat - perim_lat) * DEGREES_TO_METERS

    dist = math.sqrt(dx ** 2 + dy ** 2)
    if dist < 1.0:
        # Building is essentially on the perimeter edge — full exposure
        return 1.0

    # Bearing from perimeter point to building (0=N, 90=E, clockwise)
    bearing_to_building = math.degrees(math.atan2(dx, dy)) % 360

    # Wind push direction: wind blows FROM wind_dir_deg, so it pushes
    # embers/heat in the opposite direction
    wind_push_dir = (wind_dir_deg + 180) % 360

    # Angular difference between push direction and bearing to building
    angle_diff = abs(bearing_to_building - wind_push_dir)
    if angle_diff > 180:
        angle_diff = 360 - angle_diff

    # Score: 1.0 when perfectly aligned (angle_diff=0), 0.0 when perpendicular or upwind
    # Use 90-degree half-cone: buildings within 90 degrees of push direction get >0
    exposure = max(0.0, 1.0 - (angle_diff / 90.0))

    return exposure
