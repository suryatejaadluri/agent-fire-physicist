"""
Data quality tests for GeoAI Triage input layers.

Tests CRS, bbox coverage, DEM coverage, APN normalization,
coordinate validity, damage labels, and raster nodata handling.
"""

import numpy as np
import pandas as pd
import pytest
import geopandas as gpd
from shapely.geometry import Point, box

from src.config import CAMP_FIRE, DAMAGE_LABELS, EXTERNAL_DIR, PROCESSED_DIR, RAW_DIR
from src.validation.parcel_matching import normalize_apn


# ---------------------------------------------------------------------------
# CRS tests
# ---------------------------------------------------------------------------

class TestCRSConsistency:
    """All input GeoJSON layers should be EPSG:4326."""

    GEOJSON_LAYERS = {
        "fire_perimeter": PROCESSED_DIR / "camp_fire_final.geojson",
        "osm_buildings": PROCESSED_DIR / "camp_fire_area_buildings.geojson",
        "microsoft_buildings": EXTERNAL_DIR / "microsoft_buildings" / "camp_fire_buildings.geojson",
        "parcels": EXTERNAL_DIR / "butte_county_parcels.geojson",
    }

    @pytest.mark.parametrize("name,path", list(GEOJSON_LAYERS.items()), ids=list(GEOJSON_LAYERS.keys()))
    def test_crs_all_layers_4326(self, name, path):
        if not path.exists():
            pytest.skip(f"{name} not found at {path}")
        gdf = gpd.read_file(path)
        assert gdf.crs is not None, f"{name} has no CRS"
        assert gdf.crs.to_epsg() == 4326, f"{name} CRS is {gdf.crs}, expected EPSG:4326"


# ---------------------------------------------------------------------------
# Spatial extent tests
# ---------------------------------------------------------------------------

class TestSpatialExtent:

    def test_bbox_covers_perimeter(self):
        """Config bbox must fully contain the fire perimeter extent."""
        perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
        if not perimeter_path.exists():
            pytest.skip("Fire perimeter file not found")

        gdf = gpd.read_file(perimeter_path)
        bounds = gdf.total_bounds  # [min_lon, min_lat, max_lon, max_lat]

        bbox = CAMP_FIRE["bbox"]
        assert bbox["min_lat"] <= bounds[1], (
            f"Config min_lat {bbox['min_lat']} > perimeter min_lat {bounds[1]}"
        )
        assert bbox["max_lat"] >= bounds[3], (
            f"Config max_lat {bbox['max_lat']} < perimeter max_lat {bounds[3]}"
        )
        assert bbox["min_lon"] <= bounds[0], (
            f"Config min_lon {bbox['min_lon']} > perimeter min_lon {bounds[0]}"
        )
        assert bbox["max_lon"] >= bounds[2], (
            f"Config max_lon {bbox['max_lon']} < perimeter max_lon {bounds[2]}"
        )

    def test_dem_covers_parcels(self):
        """DEM bounds should contain all ground truth parcel locations."""
        dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
        gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"

        if not dem_path.exists():
            pytest.skip("DEM file not found")
        if not gt_path.exists():
            pytest.skip("Ground truth CSV not found")

        import rasterio

        gt_df = pd.read_csv(gt_path)
        gt_df = gt_df[gt_df["Latitude"].notna() & gt_df["Longitude"].notna()]

        with rasterio.open(dem_path) as src:
            bounds = src.bounds

        outside = gt_df[
            (gt_df["Longitude"] < bounds.left)
            | (gt_df["Longitude"] > bounds.right)
            | (gt_df["Latitude"] < bounds.bottom)
            | (gt_df["Latitude"] > bounds.top)
        ]
        pct_outside = len(outside) / len(gt_df) * 100
        # Allow up to 5% outside (edge parcels)
        assert pct_outside < 5, (
            f"{len(outside)} parcels ({pct_outside:.1f}%) fall outside DEM bounds"
        )


# ---------------------------------------------------------------------------
# APN normalization tests
# ---------------------------------------------------------------------------

class TestAPNNormalization:

    def test_null_apn(self):
        assert normalize_apn(None) is None
        assert normalize_apn(float("nan")) is None

    def test_standard_4part_000_suffix(self):
        assert normalize_apn("063-220-005-000") == "063-220-005"

    def test_non_000_suffix_preserved(self):
        """APNs with non-000 suffix should be returned as-is."""
        result = normalize_apn("063-220-005-001")
        assert result == "063-220-005-001"

    def test_3part_apn_unchanged(self):
        result = normalize_apn("063-220-005")
        assert result == "063-220-005"

    def test_whitespace_stripped(self):
        result = normalize_apn("  063-220-005-000  ")
        assert result == "063-220-005"

    def test_edge_case_fewer_parts(self):
        result = normalize_apn("063-220")
        assert result == "063-220"


# ---------------------------------------------------------------------------
# Coordinate validity tests
# ---------------------------------------------------------------------------

class TestCoordinateValidity:

    def test_no_nan_coordinates(self):
        """No null lat/lon in ground truth after filtering."""
        gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
        if not gt_path.exists():
            pytest.skip("Ground truth CSV not found")

        gt_df = pd.read_csv(gt_path)
        # The loading pipeline filters out null coords, verify the raw data
        valid = gt_df[gt_df["Latitude"].notna() & gt_df["Longitude"].notna()]
        # Check no zero coordinates sneak through
        zero_lat = (valid["Latitude"] == 0).sum()
        zero_lon = (valid["Longitude"] == 0).sum()
        assert zero_lat == 0, f"{zero_lat} records with lat=0"
        assert zero_lon == 0, f"{zero_lon} records with lon=0"


# ---------------------------------------------------------------------------
# Damage label tests
# ---------------------------------------------------------------------------

class TestDamageLabels:

    def test_damage_labels_valid(self):
        """All damage values should be in the expected set."""
        gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
        if not gt_path.exists():
            pytest.skip("Ground truth CSV not found")

        gt_df = pd.read_csv(gt_path)
        if "* Damage" not in gt_df.columns:
            pytest.skip("Damage column not in CSV")

        expected = set(DAMAGE_LABELS.keys())
        actual = set(gt_df["* Damage"].dropna().unique())
        unexpected = actual - expected
        assert not unexpected, f"Unexpected damage labels: {unexpected}"


# ---------------------------------------------------------------------------
# Raster nodata handling tests
# ---------------------------------------------------------------------------

class TestRasterNodata:

    def test_raster_nodata_handling(self):
        """NoData pixels should return fallback values, not crash."""
        dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
        if not dem_path.exists():
            pytest.skip("DEM file not found")

        from src.data.fetch_terrain import get_elevation_at, load_dem

        data, transform, crs = load_dem(dem_path)

        # Query a point far outside the raster (should return nan, not crash)
        result = get_elevation_at(0.0, 0.0, data, transform)
        assert np.isnan(result), "Out-of-bounds query should return NaN"

    def test_fuel_model_nodata_handling(self):
        """Fuel model query outside bounds should return 0 (default), not crash."""
        fuel_path = EXTERNAL_DIR / "landfire" / "fbfm40.tif"
        if not fuel_path.exists():
            pytest.skip("Fuel raster not found")

        from src.data.fetch_fuel import get_fuel_model_at, load_fuel_raster

        data, transform, crs = load_fuel_raster(fuel_path)

        result = get_fuel_model_at(0.0, 0.0, data, transform)
        assert result == 0, "Out-of-bounds fuel query should return 0"
