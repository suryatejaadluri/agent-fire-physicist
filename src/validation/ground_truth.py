"""
Ground truth loading and matching for validation.
"""

import csv
from pathlib import Path

import pandas as pd

from src.config import RAW_DIR, MATCH_RADIUS_M
from src.spatial.distance import haversine_distance


def load_ground_truth(filepath: Path = None) -> pd.DataFrame:
    """
    Load ground truth damage data from cleaned CSV.

    Returns DataFrame with lat, lon, damage, is_destroyed columns.
    """
    if filepath is None:
        filepath = RAW_DIR / "camp_fire_full_with_addresses.csv"

    records = []
    with open(filepath, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                lat = float(row.get("Latitude", 0))
                lon = float(row.get("Longitude", 0))
                damage = row.get("* Damage", "Unknown")
                if lat and lon and damage != "Unknown":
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
    print(f"Loaded ground truth: {len(df)} records")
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
