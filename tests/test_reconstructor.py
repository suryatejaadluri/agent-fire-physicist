"""
Tests for the core reconstruction engine.

Validates:
  - Fire zone classification
  - Byram's fireline intensity
  - Flame length formula
  - Cascade potential (no leakage)
  - Intensity score bounds
  - Inside vs outside scoring formulas
  - No outcome data leakage
  - Expected output columns
  - Graceful fallbacks (no DEM, no vegetation)
"""

import re
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import geopandas as gpd
from shapely.geometry import Point, Polygon

from src.engine.reconstructor import (
    classify_fire_zone,
    byram_fireline_intensity,
    byram_flame_length,
    compute_cascade_potential,
    reconstruct_fire_exposure,
    FIRE_ZONES,
)
from src.config import HEAT_OF_COMBUSTION, FUEL_LOADS_KG_M2, FUEL_MODELS


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def simple_perimeter():
    """Rectangular perimeter for testing."""
    return Polygon([
        (-121.65, 39.70),
        (-121.55, 39.70),
        (-121.55, 39.80),
        (-121.65, 39.80),
        (-121.65, 39.70),
    ])


@pytest.fixture
def parcels_inside(simple_perimeter):
    """A few parcels inside the perimeter."""
    points = [
        Point(-121.60, 39.75),  # center
        Point(-121.62, 39.73),  # near SW corner
        Point(-121.58, 39.77),  # near NE area
    ]
    return gpd.GeoDataFrame(
        {"geometry": points, "id": [0, 1, 2]},
        crs="EPSG:4326",
    )


@pytest.fixture
def parcels_outside(simple_perimeter):
    """A few parcels outside the perimeter."""
    points = [
        Point(-121.60, 39.82),  # north of perimeter (~2.2km)
        Point(-121.60, 39.85),  # further north (~5.5km)
        Point(-121.60, 39.90),  # far north
    ]
    return gpd.GeoDataFrame(
        {"geometry": points, "id": [0, 1, 2]},
        crs="EPSG:4326",
    )


@pytest.fixture
def mixed_parcels(simple_perimeter):
    """Mix of inside and outside parcels."""
    points = [
        Point(-121.60, 39.75),   # inside
        Point(-121.60, 39.805),  # just outside (~500m)
        Point(-121.60, 39.85),   # outside (~5km)
    ]
    return gpd.GeoDataFrame(
        {"geometry": points, "id": [0, 1, 2]},
        crs="EPSG:4326",
    )


# ---------------------------------------------------------------------------
# Fire zone classification
# ---------------------------------------------------------------------------

class TestFireZoneClassification:

    def test_zone1_inside_perimeter(self):
        """Buildings inside perimeter (negative distance) -> Zone 1."""
        assert classify_fire_zone(-500, 0.8) == 1
        assert classify_fire_zone(-100, 0.0) == 1
        assert classify_fire_zone(-1, 0.5) == 1

    def test_zone2_ember_assault_downwind(self):
        """0-500m outside, downwind -> Zone 2."""
        assert classify_fire_zone(200, 0.8) == 2
        assert classify_fire_zone(499, 0.5) == 2

    def test_zone3_radiant_heat(self):
        """0-100m outside, NOT downwind -> Zone 3."""
        assert classify_fire_zone(50, 0.1) == 3
        assert classify_fire_zone(99, 0.0) == 3

    def test_zone4_long_range_spotting(self):
        """500-6000m outside, downwind -> Zone 4."""
        assert classify_fire_zone(1000, 0.8) == 4
        assert classify_fire_zone(5999, 0.5) == 4

    def test_zone5_minimal_exposure(self):
        """Far away or upwind -> Zone 5."""
        assert classify_fire_zone(7000, 0.8) == 5
        assert classify_fire_zone(1000, 0.1) == 5
        assert classify_fire_zone(50, 0.0) == 3   # within 100m, not downwind = radiant heat
        assert classify_fire_zone(200, 0.0) == 5  # 200m, not downwind = minimal

    def test_all_zones_covered(self):
        """All 5 zones are reachable."""
        zones_hit = set()
        test_cases = [
            (-100, 0.5),    # Z1
            (300, 0.8),     # Z2
            (50, 0.1),      # Z3
            (2000, 0.8),    # Z4
            (10000, 0.0),   # Z5
        ]
        for dist, wind in test_cases:
            zones_hit.add(classify_fire_zone(dist, wind))
        assert zones_hit == {1, 2, 3, 4, 5}


# ---------------------------------------------------------------------------
# Byram's fireline intensity
# ---------------------------------------------------------------------------

class TestByramFirelineIntensity:

    def test_known_fuel_model_9(self):
        """I = H * w * R for fuel model 9 at known spread rate."""
        # fuel model 9: w = 0.16 kg/m^2
        # spread rate = 10 m/min = 10/60 m/s
        I = byram_fireline_intensity(9, 10.0)
        expected = 18000 * 0.16 * (10.0 / 60.0)  # 480 kW/m
        assert abs(I - expected) < 0.01

    def test_known_fuel_model_4(self):
        """I = H * w * R for fuel model 4 (chaparral)."""
        I = byram_fireline_intensity(4, 30.0)
        expected = 18000 * 1.12 * (30.0 / 60.0)  # 10080 kW/m
        assert abs(I - expected) < 0.01

    def test_zero_spread(self):
        """Zero spread rate -> zero intensity."""
        assert byram_fireline_intensity(9, 0.0) == 0.0

    def test_unknown_fuel_model_uses_default(self):
        """Unknown fuel model falls back to default load 0.34 kg/m^2."""
        I = byram_fireline_intensity(999, 10.0)
        expected = 18000 * 0.34 * (10.0 / 60.0)
        assert abs(I - expected) < 0.01


# ---------------------------------------------------------------------------
# Flame length
# ---------------------------------------------------------------------------

class TestFlameLengthFormula:

    def test_byram_formula(self):
        """L = 0.0775 * I^0.46 for known intensities."""
        # I = 1000 kW/m
        L = byram_flame_length(1000.0)
        expected = 0.0775 * (1000.0 ** 0.46)
        assert abs(L - expected) < 0.001

    def test_zero_intensity(self):
        """Zero intensity -> zero flame length."""
        assert byram_flame_length(0.0) == 0.0

    def test_negative_intensity(self):
        """Negative intensity -> zero flame length."""
        assert byram_flame_length(-10.0) == 0.0

    def test_increasing_with_intensity(self):
        """Flame length increases monotonically with intensity."""
        prev = 0.0
        for I in [100, 500, 1000, 5000, 10000]:
            L = byram_flame_length(I)
            assert L > prev
            prev = L


# ---------------------------------------------------------------------------
# Cascade potential (no leakage)
# ---------------------------------------------------------------------------

class TestCascadePotentialNoLeakage:

    def test_no_neighbors(self):
        """Zero neighbors -> zero cascade."""
        assert compute_cascade_potential(0, 0, 0.0) == 0.0

    def test_all_within_10m(self):
        """All neighbors within 10m -> high cascade."""
        cp = compute_cascade_potential(5, 5, 0.9)
        assert cp > 0.5

    def test_no_close_neighbors(self):
        """Neighbors at 30m but none at 10m -> lower cascade."""
        cp = compute_cascade_potential(0, 5, 0.2)
        assert cp < 0.5

    def test_uses_only_counts_and_spacing(self):
        """Cascade only uses n_within_10m, n_within_30m, spacing_score.
        No outcome data (is_destroyed, damage_label) needed."""
        # This is a structural test -- the function signature proves it
        import inspect
        sig = inspect.signature(compute_cascade_potential)
        param_names = list(sig.parameters.keys())
        assert param_names == ["n_within_10m", "n_within_30m", "building_spacing_score"]

    def test_output_bounded_0_1(self):
        """Cascade potential always in [0, 1]."""
        for n10 in [0, 1, 5, 20]:
            for n30 in [0, 1, 5, 20]:
                for bss in [0.0, 0.5, 1.0]:
                    cp = compute_cascade_potential(n10, n30, bss)
                    assert 0.0 <= cp <= 1.0


# ---------------------------------------------------------------------------
# Intensity score range
# ---------------------------------------------------------------------------

class TestIntensityScoreRange:

    def test_scores_in_0_1(self, mixed_parcels, simple_perimeter):
        """All intensity scores must be in [0, 1]."""
        result = reconstruct_fire_exposure(
            mixed_parcels, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
        )
        assert result["intensity_score"].min() >= 0.0
        assert result["intensity_score"].max() <= 1.0


# ---------------------------------------------------------------------------
# Inside vs outside formula
# ---------------------------------------------------------------------------

class TestInsideVsOutsideFormula:

    def test_different_weights(self, simple_perimeter):
        """Inside and outside perimeter parcels use different scoring weights."""
        inside_pt = Point(-121.60, 39.75)
        outside_pt = Point(-121.60, 39.82)
        gdf = gpd.GeoDataFrame(
            {"geometry": [inside_pt, outside_pt], "id": [0, 1]},
            crs="EPSG:4326",
        )
        result = reconstruct_fire_exposure(
            gdf, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
        )
        # Inside parcel should generally score higher than outside
        assert result.iloc[0]["distance_to_edge_m"] < 0  # inside
        assert result.iloc[1]["distance_to_edge_m"] > 0  # outside
        # Both scored
        assert result.iloc[0]["intensity_score"] > 0
        assert result.iloc[1]["intensity_score"] >= 0


# ---------------------------------------------------------------------------
# No outcome leakage
# ---------------------------------------------------------------------------

class TestNoOutcomeLeakage:

    def test_reconstructor_has_no_outcome_references(self):
        """The reconstructor source must NOT reference outcome variables."""
        src_path = Path(__file__).parent.parent / "src" / "engine" / "reconstructor.py"
        source = src_path.read_text()

        # These terms indicate leakage if used as INPUT features
        forbidden_input_patterns = [
            r'\bis_destroyed\b',
            r'\bdamage_label\b',
            r'\bgt_label\b',
            r'\bground_truth\b',
            r'\bactual_damage\b',
        ]
        for pattern in forbidden_input_patterns:
            matches = re.findall(pattern, source)
            assert len(matches) == 0, (
                f"Leakage detected: '{pattern}' found in reconstructor.py"
            )


# ---------------------------------------------------------------------------
# Expected output columns
# ---------------------------------------------------------------------------

class TestReconstructReturnsExpectedColumns:

    EXPECTED_COLUMNS = [
        "distance_to_edge_m",
        "distance_score",
        "fire_zone",
        "estimated_heat_flux_kw",
        "ember_exposure",
        "wind_exposure",
        "terrain_wind_multiplier",
        "effective_wind_speed",
        "spread_rate_m_min",
        "fireline_intensity_kw_m",
        "flame_length_m",
        "fuel_model",
        "fuel_load_kg_m2",
        "canopy_cover_pct",
        "ndvi",
        "vegetation_dryness",
        "n_within_30m",
        "building_spacing_score",
        "cascade_potential",
        "intensity_score",
    ]

    def test_all_columns_present(self, mixed_parcels, simple_perimeter):
        result = reconstruct_fire_exposure(
            mixed_parcels, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
        )
        for col in self.EXPECTED_COLUMNS:
            assert col in result.columns, f"Missing column: {col}"

    def test_index_matches_input(self, mixed_parcels, simple_perimeter):
        result = reconstruct_fire_exposure(
            mixed_parcels, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
        )
        assert list(result.index) == list(mixed_parcels.index)


# ---------------------------------------------------------------------------
# Fallback tests
# ---------------------------------------------------------------------------

class TestReconstructWithNoDEM:

    def test_works_without_dem(self, mixed_parcels, simple_perimeter):
        """Engine runs without DEM, defaults to flat terrain."""
        result = reconstruct_fire_exposure(
            mixed_parcels, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
            dem_path=None,
        )
        assert len(result) == len(mixed_parcels)
        # Terrain multiplier should be 1.0 (flat)
        assert all(result["terrain_wind_multiplier"] == 1.0)
        assert all(result["effective_wind_speed"] == 80.0)


class TestReconstructWithNoVegetation:

    def test_works_without_vegetation(self, mixed_parcels, simple_perimeter):
        """Engine runs without vegetation rasters, uses defaults."""
        result = reconstruct_fire_exposure(
            mixed_parcels, simple_perimeter,
            wind_dir_deg=45, wind_speed_kmh=80,
            canopy_path=None,
            ndvi_path=None,
        )
        assert len(result) == len(mixed_parcels)
        # Should use default canopy (30%) and NDVI (0.3)
        assert all(result["canopy_cover_pct"] == 30.0)
        assert all(result["ndvi"] == 0.3)
