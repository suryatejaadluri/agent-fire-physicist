#!/usr/bin/env python3
"""
Run triage on a fire event.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import geopandas as gpd

from src.config import CAMP_FIRE, PROCESSED_DIR, EXTERNAL_DIR
from src.spatial.analysis import load_fire_perimeter, analyze_buildings_in_fire
from src.engine.scorer import score_buildings
from src.output.triage_report import generate_triage_report


def main():
    print("=" * 70)
    print("TRIAGE: Camp Fire 2018")
    print("=" * 70)

    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    buildings_path = EXTERNAL_DIR / "microsoft_buildings" / "camp_fire_buildings.geojson"

    # Fall back to OSM if Microsoft not available
    if not buildings_path.exists():
        buildings_path = PROCESSED_DIR / "camp_fire_area_buildings.geojson"
        print(f"Using OSM buildings: {buildings_path}")
    else:
        print(f"Using Microsoft buildings: {buildings_path}")

    # Load perimeter
    perimeter = load_fire_perimeter(perimeter_path)

    # Spatial analysis
    analysis = analyze_buildings_in_fire(perimeter_path, buildings_path)

    # Score affected buildings
    affected_gdf = analysis["affected_gdf"]
    affected_gdf["lat"] = affected_gdf.geometry.centroid.y
    affected_gdf["lon"] = affected_gdf.geometry.centroid.x

    print(f"\nScoring {len(affected_gdf)} affected buildings...")
    scored_df = score_buildings(affected_gdf[["lat", "lon"]], perimeter)

    # Generate report
    generate_triage_report(scored_df, fire_name="Camp Fire 2018")

    print("\nDone!")


if __name__ == "__main__":
    main()
