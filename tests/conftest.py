"""Shared test fixtures."""

import pytest
from shapely.geometry import Polygon


@pytest.fixture
def camp_fire_origin():
    return (-121.4377, 39.8103)


@pytest.fixture
def sample_perimeter():
    """A simple rectangular perimeter for testing."""
    return Polygon([
        (-121.65, 39.70),
        (-121.55, 39.70),
        (-121.55, 39.80),
        (-121.65, 39.80),
        (-121.65, 39.70),
    ])


@pytest.fixture
def building_inside():
    """A building inside the sample perimeter."""
    return {"lat": 39.75, "lon": -121.60}


@pytest.fixture
def building_outside():
    """A building outside the sample perimeter."""
    return {"lat": 39.85, "lon": -121.60}


@pytest.fixture
def building_on_edge():
    """A building on the perimeter edge."""
    return {"lat": 39.70, "lon": -121.60}
