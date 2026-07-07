"""Tests for neighborhood topology module (src/engine/neighborhood.py).

Adopted from the pre-rebuild orphan lineage
(tag archive/campfire-experiment-base-20260623-20260702, tests/test_neighborhood.py).
Self-contained: the one fixture these tests depend on (synthetic_parcels_gdf) is
inlined below rather than pulled from a shared tests/conftest.py — the current
suite deliberately has no conftest.
"""

import pytest
import geopandas as gpd
from shapely.geometry import Point
from shapely.strtree import STRtree

from src.engine.neighborhood import compute_neighborhood_features


@pytest.fixture
def synthetic_parcels_gdf():
    """5x5 grid of parcels at known coordinates for neighborhood/cascade tests.

    Inlined from the orphan-lineage tests/conftest.py.
    """
    points = []
    for i in range(5):
        for j in range(5):
            lat = 39.75 + i * 0.001  # ~111m spacing
            lon = -121.60 + j * 0.001
            points.append({"geometry": Point(lon, lat), "id": i * 5 + j})
    return gpd.GeoDataFrame(points, crs="EPSG:4326")


class TestNeighborhoodFeatures:

    def _make_gdf(self, points_lonlat):
        """Helper: list of (lon, lat) tuples -> GeoDataFrame."""
        return gpd.GeoDataFrame(
            {"id": range(len(points_lonlat))},
            geometry=[Point(lon, lat) for lon, lat in points_lonlat],
            crs="EPSG:4326",
        )

    def test_known_cluster(self):
        """5 parcels within ~10m of each other -> n_within_10m >= 1 for each.

        Using very tight spacing in degrees (~0.00001 deg lon ~ 0.9m at lat 39.75).
        """
        # 5 points within ~5m of each other
        base_lon, base_lat = -121.60, 39.75
        step = 0.00004  # ~4m
        points = [
            (base_lon + i * step, base_lat) for i in range(5)
        ]
        gdf = self._make_gdf(points)
        result = compute_neighborhood_features(gdf)

        # Each parcel should have at least some neighbors within 10m
        for idx in range(5):
            assert result.iloc[idx]["n_within_10m"] >= 1, (
                f"Parcel {idx} should have neighbors within 10m"
            )

    def test_isolated_parcel(self):
        """Single parcel far away from others -> all neighbor counts 0."""
        points = [
            (-121.60, 39.75),   # cluster
            (-121.60, 39.751),  # cluster
            (-120.00, 38.00),   # isolated (far away)
        ]
        gdf = self._make_gdf(points)
        result = compute_neighborhood_features(gdf)

        # Isolated parcel (index 2) should have 0 neighbors
        assert result.iloc[2]["n_within_10m"] == 0
        assert result.iloc[2]["n_within_30m"] == 0
        assert result.iloc[2]["n_within_100m"] == 0

    def test_spacing_score_monotonic(self):
        """Closer spacing yields higher building_spacing_score.

        spacing_score = 1 / (1 + mean_dist_5nn / 10)
        Closer neighbors -> smaller mean_dist -> higher score.
        """
        # Tight cluster (~5m spacing)
        tight = [(-121.60 + i * 0.00005, 39.75) for i in range(6)]
        gdf_tight = self._make_gdf(tight)
        result_tight = compute_neighborhood_features(gdf_tight)

        # Loose cluster (~50m spacing)
        loose = [(-121.60 + i * 0.0005, 39.75) for i in range(6)]
        gdf_loose = self._make_gdf(loose)
        result_loose = compute_neighborhood_features(gdf_loose)

        avg_tight = result_tight["building_spacing_score"].mean()
        avg_loose = result_loose["building_spacing_score"].mean()
        assert avg_tight > avg_loose, (
            f"Tight spacing score ({avg_tight}) should exceed loose ({avg_loose})"
        )

    def test_neighborhood_returns_expected_cols(self, synthetic_parcels_gdf):
        """DataFrame has all expected columns."""
        result = compute_neighborhood_features(synthetic_parcels_gdf)
        expected_cols = {
            "n_within_10m", "n_within_30m", "n_within_100m",
            "mean_dist_5nn", "cluster_density", "building_spacing_score",
            "centroid_x", "centroid_y",
        }
        assert expected_cols.issubset(set(result.columns)), (
            f"Missing columns: {expected_cols - set(result.columns)}"
        )

    def test_neighborhood_no_negative_counts(self, synthetic_parcels_gdf):
        """All neighbor counts are non-negative."""
        result = compute_neighborhood_features(synthetic_parcels_gdf)
        for col in ["n_within_10m", "n_within_30m", "n_within_100m"]:
            vals = result[col].dropna()
            assert (vals >= 0).all(), f"{col} has negative values"

    def test_strtree_correctness(self):
        """STRtree queries match brute-force for a small set."""
        points = [Point(i, 0) for i in range(10)]
        tree = STRtree(points)

        query_pt = Point(3, 0)
        buffer_dist = 2.5

        # STRtree query
        tree_results = set(tree.query(query_pt.buffer(buffer_dist)))

        # Brute force
        brute_results = set()
        for i, pt in enumerate(points):
            if query_pt.distance(pt) <= buffer_dist:
                brute_results.add(i)

        assert tree_results == brute_results, (
            f"STRtree results {tree_results} != brute force {brute_results}"
        )

    def test_cluster_density_calculation(self):
        """Known parcels produce expected density.

        10 parcels within 50m of each other.
        cluster_density = n_within_100m / (pi * 100^2 / 10000) ~ n / 3.14
        """
        # 10 parcels tightly clustered
        base_lon, base_lat = -121.60, 39.75
        points = [
            (base_lon + i * 0.0001, base_lat + j * 0.0001)
            for i in range(3) for j in range(3)
        ] + [(base_lon, base_lat + 0.0003)]  # 10th point still close
        gdf = self._make_gdf(points)
        result = compute_neighborhood_features(gdf)

        # All should have positive cluster density
        densities = result["cluster_density"].dropna()
        assert (densities > 0).all(), "Clustered parcels should have positive density"

    def test_mean_dist_5nn(self):
        """Known evenly spaced points produce expected mean 5NN distance.

        6 points evenly spaced at ~10m apart in a line.
        For the 2nd point (index 1): 5 nearest at distances ~10,10,20,20,30 -> mean ~18m
        """
        # 6 points spaced ~11m apart (0.0001 deg ~ 8.5m in lon at lat 39.75)
        step = 0.00012  # ~10.3m at this latitude
        points = [(-121.60 + i * step, 39.75) for i in range(6)]
        gdf = self._make_gdf(points)
        result = compute_neighborhood_features(gdf)

        # Middle points should have reasonable mean_dist_5nn
        mid_dist = result.iloc[3]["mean_dist_5nn"]
        assert 5 < mid_dist < 50, f"Expected mean 5NN ~10-30m, got {mid_dist}"
