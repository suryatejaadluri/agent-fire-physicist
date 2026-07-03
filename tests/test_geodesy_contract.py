from __future__ import annotations

import pytest
from pyproj import Transformer
from shapely.geometry import box
from shapely.ops import transform as transform_geometry

from src.spatial.distance import METRIC_CRS, signed_distance_to_perimeter


def test_signed_distance_uses_true_meters_for_east_and_north_offsets() -> None:
    """A 100 m east offset and a 100 m north offset should both measure 100 m."""

    to_metric = Transformer.from_crs("EPSG:4326", METRIC_CRS, always_xy=True)
    to_wgs84 = Transformer.from_crs(METRIC_CRS, "EPSG:4326", always_xy=True)
    anchor_x, anchor_y = to_metric.transform(-121.60, 39.75)

    metric_perimeter = box(anchor_x, anchor_y, anchor_x + 1000.0, anchor_y + 1000.0)
    perimeter = transform_geometry(to_wgs84.transform, metric_perimeter)

    east_lon, east_lat = to_wgs84.transform(anchor_x + 1100.0, anchor_y + 500.0)
    north_lon, north_lat = to_wgs84.transform(anchor_x + 500.0, anchor_y + 1100.0)

    east = signed_distance_to_perimeter(east_lon, east_lat, perimeter)
    north = signed_distance_to_perimeter(north_lon, north_lat, perimeter)

    assert east == pytest.approx(100.0, rel=0.02)
    assert north == pytest.approx(100.0, rel=0.02)
