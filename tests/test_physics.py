"""Tests for the physics engine."""

import pytest
import math

from src.engine.physics import (
    rothermel_rate_of_spread,
    stefan_boltzmann_heat_flux,
    ember_transport_probability,
    calculate_exposure,
)


class TestRothermel:
    def test_no_wind_no_slope(self):
        """Base spread rate with no wind/slope should match fuel model R0."""
        rate = rothermel_rate_of_spread(fuel_model=9, wind_speed_kmh=0, slope_degrees=0)
        assert rate == pytest.approx(1.2, abs=0.01)  # Fuel model 9 R0

    def test_slope_increases_rate(self):
        """Higher slope = higher spread rate."""
        rate_flat = rothermel_rate_of_spread(9, 0, 0)
        rate_10deg = rothermel_rate_of_spread(9, 0, 10)
        rate_20deg = rothermel_rate_of_spread(9, 0, 20)
        assert rate_10deg > rate_flat
        assert rate_20deg > rate_10deg

    def test_slope_roughly_doubles_per_10_degrees(self):
        """Spread rate roughly doubles per 10 degrees of slope."""
        rate_0 = rothermel_rate_of_spread(9, 0, 0)
        rate_10 = rothermel_rate_of_spread(9, 0, 10)
        # R = R0 * (1 + phi_s), phi_s = 2^(10/10) - 1 = 1
        # So rate_10 should be ~2x rate_0
        ratio = rate_10 / rate_0
        assert 1.5 < ratio < 2.5

    def test_wind_increases_rate(self):
        """Higher wind speed = higher spread rate."""
        rate_0 = rothermel_rate_of_spread(9, 0, 0)
        rate_40 = rothermel_rate_of_spread(9, 40, 0)
        rate_80 = rothermel_rate_of_spread(9, 80, 0)
        assert rate_40 > rate_0
        assert rate_80 > rate_40

    def test_different_fuel_models(self):
        """Different fuel models produce different base rates."""
        rate_1 = rothermel_rate_of_spread(1, 0, 0)  # short grass
        rate_13 = rothermel_rate_of_spread(13, 0, 0)  # heavy slash
        assert rate_13 > rate_1

    def test_positive_rate(self):
        """Rate of spread should always be positive."""
        for fuel in range(1, 14):
            for wind in [0, 20, 50, 80]:
                for slope in [0, 5, 15, 30]:
                    rate = rothermel_rate_of_spread(fuel, wind, slope)
                    assert rate > 0


class TestRadiantHeat:
    def test_inverse_distance(self):
        """Heat flux decreases with distance."""
        heat_10 = stefan_boltzmann_heat_flux(1000, 10)
        heat_50 = stefan_boltzmann_heat_flux(1000, 50)
        heat_100 = stefan_boltzmann_heat_flux(1000, 100)
        assert heat_10 > heat_50 > heat_100

    def test_zero_distance(self):
        """Zero distance returns max heat."""
        heat = stefan_boltzmann_heat_flux(1000, 0)
        assert heat == 999.0

    def test_temperature_increases_flux(self):
        """Higher temperature = higher heat flux."""
        heat_800 = stefan_boltzmann_heat_flux(800, 50)
        heat_1200 = stefan_boltzmann_heat_flux(1200, 50)
        assert heat_1200 > heat_800

    def test_ignition_thresholds(self):
        """Heat should exceed ignition threshold at close range."""
        heat = stefan_boltzmann_heat_flux(1000, 5, flame_height_m=10)
        assert heat > 12.5  # piloted ignition threshold


class TestEmberTransport:
    def test_probability_decays(self):
        """Ember probability decreases with distance."""
        p_100 = ember_transport_probability(100, 50)
        p_500 = ember_transport_probability(500, 50)
        p_2000 = ember_transport_probability(2000, 50)
        assert p_100 > p_500 > p_2000

    def test_zero_distance(self):
        """Zero distance = probability 1.0."""
        p = ember_transport_probability(0, 50)
        assert p == 1.0

    def test_max_distance_near_zero(self):
        """Probability near 0 beyond max distance."""
        p = ember_transport_probability(15000, 50)  # well beyond max
        assert p == 0.0

    def test_wind_extends_range(self):
        """Higher wind extends ember transport distance."""
        p_low_wind = ember_transport_probability(3000, 20)
        p_high_wind = ember_transport_probability(3000, 80)
        assert p_high_wind > p_low_wind

    def test_probability_range(self):
        """Probability always 0-1."""
        for d in [0, 10, 100, 500, 1000, 5000, 10000]:
            for w in [0, 20, 50, 80]:
                p = ember_transport_probability(d, w)
                assert 0 <= p <= 1


class TestCombinedExposure:
    def test_score_range(self, sample_perimeter, camp_fire_origin):
        """Combined score should be in [0, 1]."""
        result = calculate_exposure(
            building_lon=-121.60, building_lat=39.75,
            fire_perimeter=sample_perimeter,
            fire_origin=camp_fire_origin,
            wind_speed_kmh=80, wind_dir_deg=45,
        )
        assert 0 <= result["physics_score"] <= 1

    def test_inside_higher_than_outside(self, sample_perimeter, camp_fire_origin):
        """Buildings inside perimeter should score higher than outside."""
        inside = calculate_exposure(-121.60, 39.75, sample_perimeter, camp_fire_origin, 80, 45)
        outside = calculate_exposure(-121.60, 39.85, sample_perimeter, camp_fire_origin, 80, 45)
        assert inside["physics_score"] > outside["physics_score"]

    def test_deeper_inside_higher_score(self, sample_perimeter, camp_fire_origin):
        """Deeper inside = higher score."""
        edge = calculate_exposure(-121.60, 39.71, sample_perimeter, camp_fire_origin, 80, 45)
        deep = calculate_exposure(-121.60, 39.75, sample_perimeter, camp_fire_origin, 80, 45)
        assert deep["physics_score"] >= edge["physics_score"]

    def test_result_has_all_components(self, sample_perimeter, camp_fire_origin):
        """Result should contain all expected keys."""
        result = calculate_exposure(-121.60, 39.75, sample_perimeter, camp_fire_origin, 80, 45)
        expected_keys = [
            "distance_to_edge_m", "distance_from_origin_m", "distance_score",
            "wind_exposure", "radiant_heat_kw", "heat_score",
            "ember_probability", "spread_rate_m_min", "slope_score", "physics_score",
        ]
        for key in expected_keys:
            assert key in result
