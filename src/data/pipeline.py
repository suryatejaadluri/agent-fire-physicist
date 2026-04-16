"""
Data pipeline orchestrator: fetches all required data for a fire event.
"""

from pathlib import Path

from src.config import CAMP_FIRE, RAW_DIR, PROCESSED_DIR, EXTERNAL_DIR
from src.data.fetch_fire_perimeter import fetch_fire_by_name, save_geojson
from src.data.fetch_buildings import fetch_osm_buildings, fetch_microsoft_buildings


def run_camp_fire_pipeline(skip_existing: bool = True):
    """
    Fetch all data needed for Camp Fire 2018 analysis.

    Steps:
    1. Fire perimeter from NIFC
    2. Building footprints (OSM + Microsoft)
    3. Weather data
    """
    print("=" * 60)
    print("DATA PIPELINE: Camp Fire 2018")
    print("=" * 60)

    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    osm_path = PROCESSED_DIR / "camp_fire_area_buildings.geojson"
    ms_path = EXTERNAL_DIR / "microsoft_buildings" / "camp_fire_buildings.geojson"

    # 1. Fire perimeter
    if skip_existing and perimeter_path.exists():
        print(f"\nSkipping fire perimeter (exists: {perimeter_path})")
    else:
        print("\n--- Fetching fire perimeter ---")
        data = fetch_fire_by_name("Camp", year=2018)
        if data.get("features"):
            save_geojson(data, "camp_fire_final.geojson")

    # 2. OSM buildings
    if skip_existing and osm_path.exists():
        print(f"\nSkipping OSM buildings (exists: {osm_path})")
    else:
        print("\n--- Fetching OSM buildings ---")
        bbox = CAMP_FIRE["bbox"]
        buildings = fetch_osm_buildings(
            bbox["min_lat"], bbox["min_lon"],
            bbox["max_lat"], bbox["max_lon"],
        )
        from src.data.fetch_buildings import save_geojson as save_buildings
        save_buildings(buildings, "camp_fire_area_buildings.geojson")

    # 3. Microsoft buildings
    if skip_existing and ms_path.exists():
        print(f"\nSkipping Microsoft buildings (exists: {ms_path})")
    else:
        print("\n--- Fetching Microsoft Building Footprints ---")
        fetch_microsoft_buildings(CAMP_FIRE["bbox"], ms_path)

    print("\n" + "=" * 60)
    print("Pipeline complete!")
    print("=" * 60)


if __name__ == "__main__":
    run_camp_fire_pipeline()
