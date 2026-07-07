"""
Parcel-level matching for accurate recall measurement.

Downloads Butte County parcel polygons from CA Statewide Parcels (CAL FIRE),
joins GT records by APN, spatial joins Overture buildings into parcels,
and computes parcel-level recall.

Key findings (Camp Fire):
- Overture/Microsoft buildings cover only 35.5% of parcels inside fire perimeter
- True parcel-level recall: ~30% across all structure types
- SFR-only recall: ~29% — the gap is NOT just mobile homes/sheds
- Root cause: aerial-imagery ML detection misses many structures in Paradise
  (dense tree canopy, small lots, pre-fire imagery limitations)
"""

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests

from src.data_paths import resolve_data_path

PARCEL_SERVICE_URL = (
    "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
    "CA_Statewide_Parcels_Public_view/FeatureServer/0/query"
)

PARCELS_PATH = resolve_data_path("external/butte_county_parcels.geojson")


def download_butte_parcels(output_path: Path = None) -> gpd.GeoDataFrame:
    """Download all Butte County parcels with pagination."""
    output_path = output_path or PARCELS_PATH
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if output_path.exists():
        print(f"Loading cached parcels from {output_path}")
        return gpd.read_file(output_path)

    all_features = []
    offset = 0
    batch_size = 2000

    print("Downloading Butte County parcels from CA Statewide Parcels...")
    while True:
        params = {
            "where": "COUNTYNAME='BUTTE'",
            "outFields": "PARCEL_APN,SITE_ADDR,SITE_CITY,FullStreetAddress",
            "returnGeometry": "true",
            "outSR": "4326",
            "resultOffset": offset,
            "resultRecordCount": batch_size,
            "f": "geojson",
        }
        resp = requests.get(PARCEL_SERVICE_URL, params=params, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        features = data.get("features", [])

        if not features:
            break

        all_features.extend(features)
        print(f"  Downloaded {len(all_features)} parcels...")
        offset += batch_size

        if len(features) < batch_size:
            break

    geojson = {"type": "FeatureCollection", "features": all_features}
    with open(output_path, "w") as f:
        json.dump(geojson, f)

    print(f"Saved {len(all_features)} parcels to {output_path}")
    return gpd.read_file(output_path)


def normalize_apn(apn_str) -> str:
    """Strip trailing -000 from GT APN to match parcel service format."""
    if pd.isna(apn_str):
        return None
    parts = str(apn_str).strip().split("-")
    if len(parts) == 4 and parts[3] == "000":
        return "-".join(parts[:3])
    return str(apn_str).strip()


def run_parcel_matching(
    gt_path: Path = None,
    buildings_path: Path = None,
    parcels_path: Path = None,
) -> dict:
    """
    Run full parcel-level matching pipeline.

    Returns dict with recall metrics.
    """
    gt_path = gt_path or resolve_data_path("raw/camp_fire_full_with_addresses.csv")
    buildings_path = buildings_path or resolve_data_path(
        "external/microsoft_buildings/camp_fire_buildings.geojson"
    )
    parcels_path = parcels_path or PARCELS_PATH

    # 1. Download/load parcels
    parcels_gdf = download_butte_parcels(parcels_path)
    print(f"\nParcels loaded: {len(parcels_gdf)}")

    # 2. Load GT and normalize APNs
    print("Loading ground truth...")
    gt_df = pd.read_csv(gt_path)
    gt_df["apn_normalized"] = gt_df["APN (parcel)"].apply(normalize_apn)
    print(f"  GT records: {len(gt_df)}")
    print(f"  Unique APNs in GT: {gt_df['apn_normalized'].nunique()}")

    # 3. Load Overture buildings
    print("Loading Overture buildings...")
    buildings_gdf = gpd.read_file(buildings_path)
    print(f"  Buildings: {len(buildings_gdf)}")

    # 4. Spatial join: buildings into parcels
    print("\nSpatial joining buildings to parcels...")
    buildings_gdf["centroid_geom"] = buildings_gdf.geometry.centroid
    buildings_centroids = buildings_gdf.set_geometry("centroid_geom")[["centroid_geom", "id"]].copy()
    buildings_centroids = buildings_centroids.rename(columns={"centroid_geom": "geometry"}).set_geometry("geometry")

    buildings_in_parcels = gpd.sjoin(
        buildings_centroids,
        parcels_gdf[["PARCEL_APN", "geometry"]],
        how="left",
        predicate="within",
    )
    matched_to_parcel = buildings_in_parcels["PARCEL_APN"].notna().sum()
    print(f"  Buildings matched to a parcel: {matched_to_parcel}/{len(buildings_gdf)}")

    # APNs that have at least one Overture building
    building_apns = set(buildings_in_parcels["PARCEL_APN"].dropna().unique())
    print(f"  Unique APNs with buildings: {len(building_apns)}")

    # 5. Compute recall at different levels
    print("\n" + "=" * 70)
    print("PARCEL-LEVEL RECALL")
    print("=" * 70)

    results = {}
    for label, mask_col, mask_val in [
        ("All structures", "* Damage", "Destroyed (>50%)"),
    ]:
        destroyed_gt = gt_df[gt_df[mask_col] == mask_val]
        destroyed_apns = set(destroyed_gt["apn_normalized"].dropna().unique())
        matched = destroyed_apns & building_apns
        recall = len(matched) / len(destroyed_apns) if destroyed_apns else 0

        print(f"\n  {label}:")
        print(f"    Destroyed APNs: {len(destroyed_apns)}")
        print(f"    APNs with Overture building: {len(matched)}")
        print(f"    RECALL: {recall:.1%}")
        results[label] = {"apns": len(destroyed_apns), "matched": len(matched), "recall": recall}

    # Breakdown by structure type
    print("\n--- Recall by structure type ---")
    type_results = {}
    for stype in ["Single Family Residence Single Story", "Single Family Residence Multi Story",
                   "Mobile Home Double Wide", "Mobile Home Single Wide",
                   "Utility Misc Structure", "Commercial Building Single Story"]:
        subset = gt_df[(gt_df["* Damage"] == "Destroyed (>50%)") & (gt_df["* Structure Type"] == stype)]
        apns = set(subset["apn_normalized"].dropna().unique())
        matched = apns & building_apns
        recall = len(matched) / len(apns) if apns else 0
        print(f"    {stype}: {recall:.1%} ({len(matched)}/{len(apns)} APNs)")
        type_results[stype] = {"apns": len(apns), "matched": len(matched), "recall": recall}

    # Excluding utility structures
    print("\n--- Excluding utility/misc structures ---")
    non_utility = gt_df[
        (gt_df["* Damage"] == "Destroyed (>50%)") &
        (gt_df["* Structure Type"] != "Utility Misc Structure")
    ]
    non_util_apns = set(non_utility["apn_normalized"].dropna().unique())
    non_util_matched = non_util_apns & building_apns
    non_util_recall = len(non_util_matched) / len(non_util_apns) if non_util_apns else 0
    print(f"    Destroyed APNs (excl utility): {len(non_util_apns)}")
    print(f"    Matched: {len(non_util_matched)}")
    print(f"    RECALL: {non_util_recall:.1%}")

    # Analyze misses
    missed_apns = non_util_apns - building_apns
    missed_gt = gt_df[gt_df["apn_normalized"].isin(missed_apns)]
    print(f"\n--- Missed APNs breakdown ({len(missed_apns)} missed) ---")
    print(missed_gt["* Structure Type"].value_counts().head(10).to_string())

    results["excluding_utility"] = {
        "apns": len(non_util_apns),
        "matched": len(non_util_matched),
        "recall": non_util_recall,
    }
    results["by_type"] = type_results

    # 6. Fire-perimeter-scoped coverage analysis
    perimeter_path = resolve_data_path("processed/camp_fire_final.geojson")
    if perimeter_path.exists():
        print("\n" + "=" * 70)
        print("FIRE PERIMETER COVERAGE ANALYSIS")
        print("=" * 70)

        perimeter_gdf = gpd.read_file(perimeter_path)
        perimeter_geom = perimeter_gdf.geometry.union_all()

        # Buildings inside perimeter
        buildings_in_fire = buildings_gdf[buildings_gdf.geometry.intersects(perimeter_geom)]
        print(f"\n  Overture buildings in bbox: {len(buildings_gdf)}")
        print(f"  Overture buildings inside fire perimeter: {len(buildings_in_fire)}")

        # Parcels inside perimeter
        parcels_in_fire = parcels_gdf[parcels_gdf.geometry.intersects(perimeter_geom)]
        print(f"  Parcels inside fire perimeter: {len(parcels_in_fire)}")

        # Parcels with buildings (inside perimeter only)
        fire_joined = gpd.sjoin(
            buildings_centroids,
            parcels_in_fire[["PARCEL_APN", "geometry"]],
            how="inner",
            predicate="within",
        )
        fire_apns_with_buildings = set(fire_joined["PARCEL_APN"].unique())
        coverage = len(fire_apns_with_buildings) / len(parcels_in_fire) if len(parcels_in_fire) else 0
        print(f"  Parcels with Overture buildings: {len(fire_apns_with_buildings)}")
        print(f"  PARCEL COVERAGE: {coverage:.1%}")

        # Destroyed parcels inside perimeter
        destroyed_apns_all = set(gt_df[gt_df["* Damage"] == "Destroyed (>50%)"]["apn_normalized"].dropna().unique())
        destroyed_parcels_in_fire = parcels_in_fire[parcels_in_fire["PARCEL_APN"].isin(destroyed_apns_all)]
        destroyed_with_buildings = set(destroyed_parcels_in_fire["PARCEL_APN"]) & fire_apns_with_buildings
        fire_recall = len(destroyed_with_buildings) / len(destroyed_parcels_in_fire) if len(destroyed_parcels_in_fire) else 0
        print(f"\n  Destroyed parcels inside perimeter: {len(destroyed_parcels_in_fire)}")
        print(f"  Destroyed parcels WITH buildings: {len(destroyed_with_buildings)}")
        print(f"  RECALL (perimeter-scoped): {fire_recall:.1%}")

        results["fire_perimeter"] = {
            "buildings_in_bbox": len(buildings_gdf),
            "buildings_in_perimeter": len(buildings_in_fire),
            "parcels_in_perimeter": len(parcels_in_fire),
            "parcels_with_buildings": len(fire_apns_with_buildings),
            "parcel_coverage": coverage,
            "destroyed_parcels": len(destroyed_parcels_in_fire),
            "destroyed_with_buildings": len(destroyed_with_buildings),
            "recall_perimeter_scoped": fire_recall,
        }

    return results


if __name__ == "__main__":
    run_parcel_matching()
