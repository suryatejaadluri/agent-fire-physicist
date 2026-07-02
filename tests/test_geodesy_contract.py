from __future__ import annotations

import importlib
import math

import pytest


@pytest.mark.xfail(reason="R3 has not yet ported the geodesic distance helper", strict=False)
def test_geodesic_distance_helper_measures_east_and_north_offsets_symmetrically() -> None:
    """Guard against the known old ~29.5% east-west inflation from degree-distance math."""

    module = importlib.import_module("src.tools.gis_tools")
    distance_m = module._haversine_m
    origin_lat = 39.75
    origin_lon = -121.60
    north_lat = origin_lat + (100 / 111_320)
    east_lon = origin_lon + (100 / (111_320 * math.cos(math.radians(origin_lat))))

    north = distance_m(origin_lat, origin_lon, north_lat, origin_lon)
    east = distance_m(origin_lat, origin_lon, origin_lat, east_lon)

    assert north == pytest.approx(100, rel=0.03)
    assert east == pytest.approx(100, rel=0.03)
