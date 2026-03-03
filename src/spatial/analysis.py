"""
Spatial analysis for fire damage assessment.
Identifies buildings within fire perimeters using Shapely.
"""

import json
from pathlib import Path

import geopandas as gpd
from shapely.geometry import Point, shape, mapping

from src.config import PROCESSED_DIR


def load_fire_perimeter(filepath: Path):
    """Load fire perimeter and return Shapely geometry."""
    with open(filepath) as f:
        data = json.load(f)
    feature = data["features"][0]
    return shape(feature["geometry"])


def load_buildings_gdf(filepath: Path) -> gpd.GeoDataFrame:
    """Load building footprints as GeoDataFrame."""
    return gpd.read_file(filepath)


def analyze_buildings_in_fire(fire_path: Path, buildings_path: Path) -> dict:
    """
    Identify which buildings fall within the fire perimeter.

    Uses Shapely for proper spatial containment (replaces custom ray-casting).

    Returns dict with analysis results and affected/safe GeoJSON.
    """
    print("Loading fire perimeter...")
    perimeter = load_fire_perimeter(fire_path)

    print("Loading building footprints...")
    buildings_gdf = gpd.read_file(buildings_path)
    total = len(buildings_gdf)
    print(f"Analyzing {total} buildings...")

    # Calculate centroids
    buildings_gdf["centroid"] = buildings_gdf.geometry.centroid

    # Check containment
    buildings_gdf["in_fire_perimeter"] = buildings_gdf["centroid"].apply(
        lambda pt: perimeter.contains(pt)
    )

    # Store centroid coords as properties
    buildings_gdf["centroid_lon"] = buildings_gdf["centroid"].x
    buildings_gdf["centroid_lat"] = buildings_gdf["centroid"].y

    affected = buildings_gdf[buildings_gdf["in_fire_perimeter"]].copy()
    safe = buildings_gdf[~buildings_gdf["in_fire_perimeter"]].copy()

    # Drop centroid geometry column for clean output
    for df in [affected, safe]:
        if "centroid" in df.columns:
            df.drop(columns=["centroid"], inplace=True)

    print(f"  In fire perimeter: {len(affected)}")
    print(f"  Outside: {len(safe)}")
    print(f"  Exposure rate: {len(affected) / total * 100:.1f}%")

    return {
        "total_buildings": total,
        "buildings_in_fire": len(affected),
        "buildings_outside": len(safe),
        "affected_gdf": affected,
        "safe_gdf": safe,
    }
