"""
Ground truth loading and matching for validation.
"""

import csv
from pathlib import Path

import pandas as pd

from src.config import MATCH_RADIUS_M
from src.data_paths import resolve_data_path
from src.spatial.distance import haversine_distance

CAMP_FIRE_BOUNDS_WGS84 = {
    "min_lon": -121.95,
    "min_lat": 39.45,
    "max_lon": -121.15,
    "max_lat": 40.05,
}
CAMP_FIRE_FILTER_DESCRIPTION = (
    "incident name is Camp, county is Butte, CAL FIRE unit is BTU, "
    "and Latitude/Longitude fall within the documented Camp Fire bounds"
)


def _within_camp_fire_bounds(lat: float, lon: float) -> bool:
    return (
        CAMP_FIRE_BOUNDS_WGS84["min_lon"] <= lon <= CAMP_FIRE_BOUNDS_WGS84["max_lon"]
        and CAMP_FIRE_BOUNDS_WGS84["min_lat"] <= lat <= CAMP_FIRE_BOUNDS_WGS84["max_lat"]
    )


def _is_camp_fire_record(row: dict, lat: float, lon: float) -> bool:
    return (
        row.get("* Incident Name", "").strip() == "Camp"
        and row.get("County", "").strip() == "Butte"
        and row.get("* CAL FIRE Unit", "").strip() == "BTU"
        and _within_camp_fire_bounds(lat, lon)
    )


def load_ground_truth(filepath: Path = None) -> pd.DataFrame:
    """
    Load ground truth damage data from cleaned CSV.

    Returns DataFrame with lat, lon, damage, is_destroyed columns.
    """
    if filepath is None:
        filepath = resolve_data_path("raw/camp_fire_full_with_addresses.csv")

    records = []
    excluded_records = []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row_index, row in enumerate(reader):
            try:
                lat = float(row.get("Latitude", 0))
                lon = float(row.get("Longitude", 0))
                damage = row.get("* Damage", "Unknown")
                if lat and lon and damage != "Unknown":
                    if not _is_camp_fire_record(row, lat, lon):
                        excluded_records.append(
                            {
                                "row_index": row_index,
                                "incident_name": row.get("* Incident Name", ""),
                                "county": row.get("County", ""),
                                "cal_fire_unit": row.get("* CAL FIRE Unit", ""),
                                "latitude": lat,
                                "longitude": lon,
                            }
                        )
                        continue
                    records.append({
                        "lat": lat,
                        "lon": lon,
                        "damage": damage,
                        "is_destroyed": "Destroyed" in damage,
                        "has_any_damage": "No Damage" not in damage,
                        "address": f"{row.get('* Street Number', '')} {row.get('* Street Name', '')}".strip(),
                        "structure_type": row.get("* Structure Type", ""),
                        "assessed_value": row.get("Assessed Improved Value (parcel)", ""),
                    })
            except (ValueError, TypeError):
                continue

    df = pd.DataFrame(records)
    df.attrs["excluded_records"] = excluded_records
    df.attrs["excluded_count"] = len(excluded_records)
    df.attrs["exclusion_rule"] = CAMP_FIRE_FILTER_DESCRIPTION
    print(f"Loaded ground truth: {len(df)} records")
    print(
        f"  Excluded non-Camp Fire records: {len(excluded_records)} "
        f"({CAMP_FIRE_FILTER_DESCRIPTION})"
    )
    print(f"  Destroyed: {df['is_destroyed'].sum()} ({df['is_destroyed'].mean()*100:.1f}%)")
    return df


def match_predictions_to_ground_truth(
    predictions_df: pd.DataFrame,
    ground_truth_df: pd.DataFrame,
    max_distance_m: float = MATCH_RADIUS_M,
) -> pd.DataFrame:
    """
    Match predicted buildings to ground truth records using nearest neighbor.

    Args:
        predictions_df: DataFrame with lat, lon columns
        ground_truth_df: DataFrame with lat, lon, damage columns
        max_distance_m: Maximum matching distance in meters

    Returns:
        predictions_df with matched ground truth columns added.
    """
    gt_lats = ground_truth_df["lat"].values
    gt_lons = ground_truth_df["lon"].values

    matches = []
    total = len(predictions_df)

    for i, (_, pred) in enumerate(predictions_df.iterrows()):
        if (i + 1) % 500 == 0:
            print(f"  Matching {i + 1}/{total}...")

        best_dist = float("inf")
        best_idx = -1

        for j in range(len(ground_truth_df)):
            dist = haversine_distance(pred["lat"], pred["lon"], gt_lats[j], gt_lons[j])
            if dist < best_dist:
                best_dist = dist
                best_idx = j

        if best_dist <= max_distance_m:
            gt_row = ground_truth_df.iloc[best_idx]
            matches.append({
                "gt_matched": True,
                "gt_distance_m": best_dist,
                "gt_damage": gt_row["damage"],
                "gt_is_destroyed": gt_row["is_destroyed"],
            })
        else:
            matches.append({
                "gt_matched": False,
                "gt_distance_m": None,
                "gt_damage": None,
                "gt_is_destroyed": None,
            })

    matches_df = pd.DataFrame(matches)
    result = pd.concat([predictions_df.reset_index(drop=True), matches_df], axis=1)

    matched_count = result["gt_matched"].sum()
    print(f"\nMatched {matched_count}/{total} predictions ({matched_count/total*100:.1f}%)")

    return result
