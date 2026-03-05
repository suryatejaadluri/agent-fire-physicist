"""Tests for wind exposure and ember transport models."""

import pytest
from shapely.geometry import Polygon

from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones


# ---------------------------------------------------------------------------
# Wind exposure tests (src/engine/wind.py)
# ---------------------------------------------------------------------------

class TestWindExposure:
    """Tests for compute_wind_exposure_perimeter()."""

    @pytest.fixture
    def simple_perimeter(self):
        """Small square perimeter centered at (-121.60, 39.75)."""
        return Polygon([
            (-121.61, 39.74), (-121.59, 39.74),
            (-121.59, 39.76), (-121.61, 39.76),
            (-121.61, 39.74),
        ])

    def test_wind_exposure_perimeter_downwind(self, simple_perimeter):
        """Building directly downwind of nearest perimeter point gets score near 1.0.

        Wind from north (0 deg) pushes south. Building south of perimeter is downwind.
        """
        # Building south of perimeter (downwind when wind is from north)
        score = compute_wind_exposure_perimeter(
            building_lon=-121.60,
            building_lat=39.73,  # south of perimeter
            fire_perimeter=simple_perimeter,
            wind_dir_deg=0.0,  # wind from north, pushes south
        )
        assert score > 0.8, f"Downwind building should score near 1.0, got {score}"

    def test_wind_exposure_perimeter_upwind(self, simple_perimeter):
        """Building directly upwind of nearest perimeter point gets score near 0.0.

        Wind from north (0 deg) pushes south. Building north of perimeter is upwind.
        """
        score = compute_wind_exposure_perimeter(
            building_lon=-121.60,
            building_lat=39.77,  # north of perimeter
            fire_perimeter=simple_perimeter,
            wind_dir_deg=0.0,  # wind from north
        )
        assert score < 0.2, f"Upwind building should score near 0.0, got {score}"

    def test_wind_exposure_crosswind(self, simple_perimeter):
        """Building crosswind scores around 0.5.

        Wind from north pushes south. Building east of perimeter is crosswind.
        """
        score = compute_wind_exposure_perimeter(
            building_lon=-121.58,  # east of perimeter
            building_lat=39.75,   # same latitude as center
            fire_perimeter=simple_perimeter,
            wind_dir_deg=0.0,
        )
        # Crosswind is 90 degrees off push direction -> score should be near 0
        # (exposure formula: max(0, 1 - angle_diff/90), at 90 deg -> 0.0)
        assert score < 0.3, f"Crosswind building should score low, got {score}"

    def test_wind_exposure_returns_float(self, simple_perimeter):
        """Return type is float in [0, 1]."""
        score = compute_wind_exposure_perimeter(
            building_lon=-121.60,
            building_lat=39.73,
            fire_perimeter=simple_perimeter,
            wind_dir_deg=45.0,
        )
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0


# ---------------------------------------------------------------------------
# Ember transport tests (src/engine/ember.py)
# ---------------------------------------------------------------------------

class TestEmberProbability:
    """Tests for ember_probability_zones()."""

    # Reference wind speed for the model is 80 km/h
    REF_WIND = 80.0

    def test_ember_inside_perimeter(self):
        """Distance < 0 (inside perimeter) returns probability 1.0."""
        prob = ember_probability_zones(distance_m=-50.0, wind_speed_kmh=self.REF_WIND)
        assert prob == 1.0

    def test_ember_zone1_close(self):
        """0-100m from perimeter at reference wind, downwind -> ~0.95 base."""
        prob = ember_probability_zones(
            distance_m=50.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        assert prob >= 0.75, f"Zone 1 close should be high, got {prob}"

    def test_ember_zone2_medium(self):
        """100-500m range at reference wind, downwind -> ~0.75 base."""
        prob = ember_probability_zones(
            distance_m=300.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        assert 0.3 <= prob <= 0.95, f"Zone 2 medium should be moderate-high, got {prob}"

    def test_ember_zone3_far(self):
        """500-2000m range at reference wind, downwind -> ~0.40 base."""
        prob = ember_probability_zones(
            distance_m=1000.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        assert 0.1 <= prob <= 0.75, f"Zone 3 far should be moderate, got {prob}"

    def test_ember_zone_boundaries(self):
        """Zone boundaries produce expected transitions (downwind, reference wind).

        With downwind=True and ref wind, boundaries scale by 1.5.
        Scaled boundaries: 0, 150, 750, 3000, 9000
        """
        # Just inside scaled zone 1 boundary
        p_z1 = ember_probability_zones(
            distance_m=10.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        # Just past scaled zone 1 -> zone 2
        p_z2 = ember_probability_zones(
            distance_m=200.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        assert p_z1 >= p_z2, "Probability should decrease or stay same with distance"

    def test_ember_wind_scaling(self):
        """Higher wind speed extends zones, increasing probability at a given distance."""
        prob_low_wind = ember_probability_zones(
            distance_m=400.0, wind_speed_kmh=40.0, is_downwind=True
        )
        prob_high_wind = ember_probability_zones(
            distance_m=400.0, wind_speed_kmh=120.0, is_downwind=True
        )
        assert prob_high_wind >= prob_low_wind, (
            f"Higher wind should give >= probability: low={prob_low_wind}, high={prob_high_wind}"
        )

    def test_ember_downwind_boost(self):
        """is_downwind=True extends zones by 1.5x vs upwind 0.5x.

        At a moderate distance, downwind should yield higher probability.
        """
        prob_down = ember_probability_zones(
            distance_m=500.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        prob_up = ember_probability_zones(
            distance_m=500.0, wind_speed_kmh=self.REF_WIND, is_downwind=False
        )
        assert prob_down >= prob_up, (
            f"Downwind should be >= upwind: down={prob_down}, up={prob_up}"
        )

    def test_ember_upwind_reduction(self):
        """is_downwind=False shrinks zones by 0.5x, reducing probability."""
        prob = ember_probability_zones(
            distance_m=300.0, wind_speed_kmh=self.REF_WIND, is_downwind=False
        )
        # Upwind zones shrink: scaled boundaries are 0, 50, 250, 1000, 3000
        # 300m is past zone 2 boundary (250m) -> zone 3 probability (0.40)
        assert prob <= 0.75, f"Upwind should reduce probability, got {prob}"

    def test_ember_very_far(self):
        """Distance >6000m at reference wind -> very low probability."""
        prob = ember_probability_zones(
            distance_m=10000.0, wind_speed_kmh=self.REF_WIND, is_downwind=True
        )
        assert prob <= 0.10, f"Very far distance should give low probability, got {prob}"
