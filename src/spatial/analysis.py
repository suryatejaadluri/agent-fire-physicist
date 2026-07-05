"""
Spatial analysis for fire damage assessment.
Identifies buildings within fire perimeters using Shapely.
"""

import json
from pathlib import Path

import geopandas as gpd
from shapely import make_valid
from shapely.geometry import box, shape
from shapely.ops import unary_union


CAMP_FIRE_EXPECTED_BBOX = box(-121.95, 39.45, -121.15, 40.05)


def _geojson_geometries(data: dict):
    if data.get("type") == "FeatureCollection":
        for feature in data.get("features", []):
            geometry = feature.get("geometry")
            if geometry:
                yield shape(geometry)
    elif data.get("type") == "Feature":
        geometry = data.get("geometry")
        if geometry:
            yield shape(geometry)
    else:
        yield shape(data)


def load_fire_perimeter(filepath: Path, expected_bounds=None, expected_name: str = "Camp Fire"):
    """Load fire perimeter and return Shapely geometry."""
    with open(filepath) as f:
        data = json.load(f)

    geometries = [make_valid(geometry) for geometry in _geojson_geometries(data)]
    geometries = [geometry for geometry in geometries if not geometry.is_empty]
    if not geometries:
        raise ValueError(f"{filepath} contains no perimeter geometries")

    perimeter = make_valid(unary_union(geometries))
    if perimeter.is_empty:
        raise ValueError(f"{filepath} produced an empty perimeter geometry")
    expected_bbox = CAMP_FIRE_EXPECTED_BBOX
    if expected_bounds is not None:
        expected_bbox = box(*expected_bounds)

    if not perimeter.intersects(expected_bbox):
        raise ValueError(
            f"{filepath} does not intersect the expected {expected_name} bounds "
            f"{tuple(expected_bbox.bounds)}"
        )
    return perimeter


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
