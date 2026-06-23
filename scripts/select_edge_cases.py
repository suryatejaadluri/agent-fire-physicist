#!/usr/bin/env python3
"""
Select 10 Camp Fire buildings where the fixed formula got it wrong.

Identifies 5 false negatives (formula said safe, actually destroyed)
and 5 false positives (formula said destroyed, actually survived).

Prioritizes edge-zone buildings with diverse characteristics.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import logging

import numpy as np
import pandas as pd
import geopandas as gpd

from src.config import CAMP_FIRE, PROCESSED_DIR, EXTERNAL_DIR, RAW_DIR
from src.spatial.analysis import load_fire_perimeter
from src.validation.ground_truth import load_ground_truth, match_predictions_to_ground_truth
from src.engine.reconstructor import reconstruct_fire_exposure

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def select_edge_cases(n_false_neg: int = 5, n_false_pos: int = 5) -> list[dict]:
    """
    Select buildings where the fixed formula got it wrong.

    Returns list of building dicts with lat, lon, ground truth, and formula score.
    """
    # ---- Load ground truth ----
    gt_df = load_ground_truth()
    logger.info(f"Ground truth: {len(gt_df)} buildings")

    # ---- Load fire perimeter ----
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)

    # ---- Build GeoDataFrame from ground truth ----
    gt_gdf = gpd.GeoDataFrame(
        gt_df,
        geometry=gpd.points_from_xy(gt_df.lon, gt_df.lat),
        crs="EPSG:4326",
    )

    # ---- Run reconstruction engine ----
    logger.info("Running fixed formula on all ground truth buildings...")
    dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
    canopy_path = Path(str(EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif"))
    ndvi_path = Path(str(EXTERNAL_DIR / "ndvi" / "camp_fire_ndvi_pre.tif"))
    fuel_path = Path(str(EXTERNAL_DIR / "landfire" / "fbfm40.tif"))

    result_df = reconstruct_fire_exposure(
        gt_gdf,
        perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=dem_path if dem_path.exists() else None,
        canopy_path=canopy_path if canopy_path.exists() else None,
        ndvi_path=ndvi_path if ndvi_path.exists() else None,
        fuel_path=fuel_path if fuel_path.exists() else None,
    )

    # ---- Merge results with ground truth ----
    combined = pd.concat([gt_df.reset_index(drop=True), result_df], axis=1)

    # ---- Identify misclassifications ----
    # Use intensity_score as the formula's prediction
    scores = combined["intensity_score"].values
    is_destroyed = combined["is_destroyed"].values

    # Rank all buildings by score
    combined["score_rank_pct"] = combined["intensity_score"].rank(pct=True)

    # False negatives: low score but actually destroyed
    # (formula ranked them in bottom 30% but they were destroyed)
    false_neg_mask = (combined["score_rank_pct"] < 0.30) & (combined["is_destroyed"] == True)
    false_negatives = combined[false_neg_mask].copy()
    false_negatives["error_type"] = "false_negative"
    false_negatives["error_magnitude"] = 0.30 - false_negatives["score_rank_pct"]

    # False positives: high score but actually survived
    # (formula ranked them in top 30% but they had no damage)
    false_pos_mask = (combined["score_rank_pct"] > 0.70) & (combined["is_destroyed"] == False)
    false_positives = combined[false_pos_mask].copy()
    false_positives["error_type"] = "false_positive"
    false_positives["error_magnitude"] = false_positives["score_rank_pct"] - 0.70

    logger.info(f"False negatives (missed destruction): {len(false_negatives)}")
    logger.info(f"False positives (predicted destroyed, survived): {len(false_positives)}")

    # ---- Select diverse buildings ----
    # Sort by error magnitude (biggest misses first)
    fn_sorted = false_negatives.sort_values("error_magnitude", ascending=False)
    fp_sorted = false_positives.sort_values("error_magnitude", ascending=False)

    # Select top N with diversity in fire zone and distance
    selected_fn = _select_diverse(fn_sorted, n_false_neg)
    selected_fp = _select_diverse(fp_sorted, n_false_pos)

    # ---- Format output ----
    edge_cases = []
    for i, (_, row) in enumerate(pd.concat([selected_fn, selected_fp]).iterrows()):
        building = {
            "building_id": f"B{i+1:03d}",
            "lat": row["lat"],
            "lon": row["lon"],
            "structure_type": row.get("structure_type", ""),
            "address": row.get("address", ""),
            "gt_damage": row["damage"],
            "gt_is_destroyed": bool(row["is_destroyed"]),
            "fixed_formula_score": float(row["intensity_score"]),
            "score_rank_pct": float(row["score_rank_pct"]),
            "error_type": row["error_type"],
            "error_magnitude": float(row["error_magnitude"]),
            "fire_zone": int(row.get("fire_zone", 0)),
            "distance_to_edge_m": float(row.get("distance_to_edge_m", 0)),
            "canopy_cover_pct": float(row.get("canopy_cover_pct", 0)),
            "cascade_potential": float(row.get("cascade_potential", 0)),
            "ember_exposure": float(row.get("ember_exposure", 0)),
            "wind_exposure": float(row.get("wind_exposure", 0)),
        }
        edge_cases.append(building)

    return edge_cases


def _select_diverse(df: pd.DataFrame, n: int) -> pd.DataFrame:
    """Select n buildings with diversity in fire zone and features."""
    if len(df) <= n:
        return df

    selected_indices = []
    remaining = df.copy()

    # First pass: try to get one from each fire zone
    if "fire_zone" in df.columns:
        for zone in sorted(df["fire_zone"].unique()):
            zone_df = remaining[remaining["fire_zone"] == zone]
            if len(zone_df) > 0 and len(selected_indices) < n:
                selected_indices.append(zone_df.index[0])
                remaining = remaining.drop(zone_df.index[0])

    # Fill remaining slots with highest error magnitude
    while len(selected_indices) < n and len(remaining) > 0:
        selected_indices.append(remaining.index[0])
        remaining = remaining.drop(remaining.index[0])

    return df.loc[selected_indices[:n]]


def main():
    """Run edge case selection and save results."""
    logger.info("Selecting edge cases for Phase 0 experiment...")

    edge_cases = select_edge_cases()

    # Print summary
    print(f"\n{'='*70}")
    print(f"SELECTED {len(edge_cases)} EDGE CASES")
    print(f"{'='*70}\n")

    for b in edge_cases:
        gt_label = "DESTROYED" if b["gt_is_destroyed"] else "SURVIVED"
        print(
            f"  {b['building_id']} | {b['error_type']:15s} | "
            f"Score: {b['fixed_formula_score']:.4f} (rank {b['score_rank_pct']:.0%}) | "
            f"GT: {gt_label:9s} | Zone: {b['fire_zone']} | "
            f"Dist: {b['distance_to_edge_m']:+.0f}m | "
            f"Canopy: {b['canopy_cover_pct']:.0f}% | "
            f"Ember: {b['ember_exposure']:.2f} | "
            f"Cascade: {b['cascade_potential']:.2f}"
        )

    # Save to JSON
    output_path = Path(__file__).parent.parent / "results" / "phase0_edge_cases.json"
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(edge_cases, f, indent=2)
    print(f"\nSaved to {output_path}")

    return edge_cases


if __name__ == "__main__":
    main()
