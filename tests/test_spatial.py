"""Tests for spatial analysis."""

import pytest

from src.spatial.distance import (
    haversine_distance,
    signed_distance_to_perimeter,
    distance_from_origin,
    calculate_wind_exposure,
)


class TestHaversine:
    def test_same_point(self):
        """Distance to self is 0."""
        d = haversine_distance(39.75, -121.60, 39.75, -121.60)
        assert d == pytest.approx(0, abs=0.1)

    def test_known_distance(self):
        """Known distance between two points."""
        # ~1 degree latitude ≈ 111 km
        d = haversine_distance(39.0, -121.0, 40.0, -121.0)
        assert 110_000 < d < 112_000

    def test_symmetry(self):
        """Distance A->B == B->A."""
        d1 = haversine_distance(39.75, -121.60, 39.80, -121.55)
        d2 = haversine_distance(39.80, -121.55, 39.75, -121.60)
        assert d1 == pytest.approx(d2, rel=1e-10)


class TestSignedDistance:
    def test_inside_is_negative(self, sample_perimeter):
        d = signed_distance_to_perimeter(-121.60, 39.75, sample_perimeter)
        assert d < 0

    def test_outside_is_positive(self, sample_perimeter):
        d = signed_distance_to_perimeter(-121.60, 39.85, sample_perimeter)
        assert d > 0

    def test_deeper_is_more_negative(self, sample_perimeter):
        d_near = signed_distance_to_perimeter(-121.60, 39.71, sample_perimeter)
        d_deep = signed_distance_to_perimeter(-121.60, 39.75, sample_perimeter)
        assert d_deep < d_near  # more negative = deeper


class TestWindExposure:
    def test_downwind_is_high(self):
        """Building directly downwind should score high."""
        # Wind direction 45 = NE, so fire spreads to SW (225 degrees)
        # Building NE of origin (same direction as wind) should score high
        # atan2(dx, dy) where dx>0, dy>0 gives angle ~45 degrees
        score = calculate_wind_exposure(-121.40, 39.85, (-121.44, 39.81), 45)
        assert score > 0.5

    def test_score_range(self):
        """Wind exposure should be 0-1."""
        for lon in [-121.5, -121.6, -121.7]:
            for lat in [39.7, 39.8, 39.9]:
                score = calculate_wind_exposure(lon, lat, (-121.44, 39.81), 45)
                assert 0 <= score <= 1
