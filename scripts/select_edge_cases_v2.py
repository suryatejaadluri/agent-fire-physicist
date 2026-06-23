#!/usr/bin/env python3
"""
Select 10 Camp Fire buildings where the fixed formula gets it wrong.

Standalone version that computes key features directly without
the missing src.data module. Uses available engine functions.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import logging
import math

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import rowcol

from src.config import CAMP_FIRE, PROCESSED_DIR, EXTERNAL_DIR, RAW_DIR
from src.spatial.analysis import load_fire_perimeter
from src.spatial.distance import signed_distance_to_perimeter
from src.validation.ground_truth import load_ground_truth
from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones
from src.engine.reconstructor import classify_fire_zone, FIRE_ZONES, compute_cascade_potential

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)


def load_raster_safe(path):
    """Load a raster file, return (data, transform) or (None, None)."""
    try:
        with rasterio.open(path) as src:
            data = src.read(1)
            return data, src.transform, src.crs
    except Exception as e:
        logger.warning(f"Could not load {path}: {e}")
        return None, None, None


def sample_raster(lat, lon, data, transform, crs):
    """Sample a raster value at lat/lon with CRS reprojection. Returns float or NaN."""
    if data is None:
        return float("nan")
    try:
        from pyproj import Transformer
        if crs and str(crs) != "EPSG:4326":
            transformer = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
            x, y = transformer.transform(lon, lat)
        else:
            x, y = lon, lat
        row, col = rowcol(transform, x, y)
        if 0 <= row < data.shape[0] and 0 <= col < data.shape[1]:
            val = float(data[row, col])
            return val if not np.isnan(val) else float("nan")
        return float("nan")
    except Exception:
        return float("nan")


def compute_fixed_score(dist_to_edge, wind_exp, ember_prob, canopy_pct,
                        cascade_pot, slope_deg=0):
    """Replicate the fixed formula scoring from reconstructor.py."""
    # Distance score
    if dist_to_edge < 0:
        depth = abs(dist_to_edge)
        distance_score = 0.5 + 0.5 * min(1.0, math.log1p(depth) / math.log1p(10000))
    else:
        distance_score = 0.5 * math.exp(-dist_to_edge / 100.0)

    canopy_score = canopy_pct / 100.0

    # Ember adjusted
    ember_adjusted = ember_prob * (1.0 + canopy_pct / 200.0)
    ember_adjusted = min(1.0, ember_adjusted)

    # Fireline intensity (simplified — use default fuel model 9)
    spread_rate = 1.2 * (1 + 0.02 * (CAMP_FIRE["wind_speed_kmh"] * 1000 / 60) ** 0.5)
    fireline_int = 18000 * 0.16 * (spread_rate / 60.0)
    norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))

    # Heat (simplified)
    heat_dist = max(abs(dist_to_edge), 1.0) if dist_to_edge > 0 else 10.0
    view_factor = min(1.0, (10.0 / heat_dist) ** 2)
    heat_flux = (5.67e-8 * 1000 ** 4 * view_factor) / 1000
    norm_heat = min(1.0, heat_flux / 40.0)

    if dist_to_edge < 0:
        intensity_score = (
            0.35 * distance_score
            + 0.20 * canopy_score
            + 0.15 * cascade_pot
            + 0.15 * norm_fireline
            + 0.10 * norm_heat
            + 0.05 * ember_adjusted
        )
    else:
        intensity_score = (
            0.40 * distance_score
            + 0.20 * canopy_score
            + 0.15 * ember_adjusted
            + 0.10 * norm_heat
            + 0.10 * wind_exp
            + 0.05 * cascade_pot
        )

    return float(min(1.0, max(0.0, intensity_score)))


def main():
    # Load ground truth
    gt_df = load_ground_truth()

    # Load fire perimeter
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)

    # Load rasters
    canopy_data, canopy_tf, canopy_crs = load_raster_safe(
        EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif"
    )
    dem_data, dem_tf, dem_crs = load_raster_safe(
        EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
    )

    wind_dir = CAMP_FIRE["wind_direction_deg"]
    wind_speed = CAMP_FIRE["wind_speed_kmh"]

    # Build GeoDataFrame for neighborhood computation
    gt_gdf = gpd.GeoDataFrame(
        gt_df,
        geometry=gpd.points_from_xy(gt_df.lon, gt_df.lat),
        crs="EPSG:4326",
    )

    # Compute neighborhood features
    logger.info("Computing neighborhood features...")
    from src.engine.neighborhood import compute_neighborhood_features
    neighborhood_df = compute_neighborhood_features(gt_gdf, fire_perimeter_geom=perimeter)

    # Compute per-building features
    logger.info("Computing features for all buildings...")
    records = []
    total = len(gt_df)

    for i, (idx, row) in enumerate(gt_df.iterrows()):
        if (i + 1) % 5000 == 0:
            logger.info(f"  {i+1}/{total}...")

        lat, lon = row["lat"], row["lon"]

        # Distance
        dist = signed_distance_to_perimeter(lon, lat, perimeter)

        # Wind
        wind_exp = compute_wind_exposure_perimeter(lon, lat, perimeter, wind_dir)

        # Ember
        is_downwind = wind_exp > 0.3
        ember_prob = ember_probability_zones(dist, wind_speed, is_downwind)

        # Canopy
        canopy_pct = sample_raster(lat, lon, canopy_data, canopy_tf, canopy_crs)
        if np.isnan(canopy_pct) or canopy_pct < 0:
            canopy_pct = 30.0

        # Neighborhood
        n_10m = neighborhood_df.loc[idx, "n_within_10m"] if idx in neighborhood_df.index else 0
        n_30m = neighborhood_df.loc[idx, "n_within_30m"] if idx in neighborhood_df.index else 0
        bss = neighborhood_df.loc[idx, "building_spacing_score"] if idx in neighborhood_df.index else 0.0
        n_100m = neighborhood_df.loc[idx, "n_within_100m"] if idx in neighborhood_df.index else 0
        mean_5nn = neighborhood_df.loc[idx, "mean_dist_5nn"] if idx in neighborhood_df.index else 999.0

        for v in [n_10m, n_30m, bss]:
            if isinstance(v, float) and np.isnan(v):
                v = 0

        n_10m = 0 if (isinstance(n_10m, float) and np.isnan(n_10m)) else n_10m
        n_30m = 0 if (isinstance(n_30m, float) and np.isnan(n_30m)) else n_30m
        bss = 0.0 if (isinstance(bss, float) and np.isnan(bss)) else bss

        cascade = compute_cascade_potential(float(n_10m), float(n_30m), float(bss))

        # Fire zone
        fire_zone = classify_fire_zone(dist, wind_exp)

        # Fixed formula score
        score = compute_fixed_score(dist, wind_exp, ember_prob, canopy_pct, cascade)

        records.append({
            "idx": idx,
            "lat": lat,
            "lon": lon,
            "address": row.get("address", ""),
            "structure_type": row.get("structure_type", ""),
            "damage": row["damage"],
            "is_destroyed": row["is_destroyed"],
            "distance_to_edge_m": dist,
            "wind_exposure": wind_exp,
            "ember_probability": ember_prob,
            "canopy_cover_pct": canopy_pct,
            "n_within_10m": float(n_10m),
            "n_within_30m": float(n_30m),
            "n_within_100m": float(n_100m) if not (isinstance(n_100m, float) and np.isnan(n_100m)) else 0,
            "mean_dist_5nn": float(mean_5nn) if not (isinstance(mean_5nn, float) and np.isnan(mean_5nn)) else 999.0,
            "building_spacing_score": float(bss),
            "cascade_potential": cascade,
            "fire_zone": fire_zone,
            "fixed_formula_score": score,
        })

    combined = pd.DataFrame(records)
    logger.info(f"Computed features for {len(combined)} buildings")

    # Rank by score
    combined["score_rank_pct"] = combined["fixed_formula_score"].rank(pct=True)

    # Filter out geocoding errors (buildings >20km from perimeter)
    combined = combined[combined["distance_to_edge_m"].abs() < 20000].copy()
    combined["score_rank_pct"] = combined["fixed_formula_score"].rank(pct=True)
    logger.info(f"After distance filter: {len(combined)} buildings")

    # False negatives: destroyed but low score
    fn_mask = (combined["score_rank_pct"] < 0.30) & (combined["is_destroyed"] == True)
    fn = combined[fn_mask].copy()
    fn["error_type"] = "false_negative"
    fn["error_magnitude"] = 0.30 - fn["score_rank_pct"]

    # False positives: survived but high score
    fp_mask = (combined["score_rank_pct"] > 0.70) & (combined["is_destroyed"] == False)
    fp = combined[fp_mask].copy()
    fp["error_type"] = "false_positive"
    fp["error_magnitude"] = fp["score_rank_pct"] - 0.70

    logger.info(f"False negatives: {len(fn)} | False positives: {len(fp)}")

    # Select diverse set: 5 FN + 5 FP, sorted by error magnitude
    fn_sorted = fn.sort_values("error_magnitude", ascending=False)
    fp_sorted = fp.sort_values("error_magnitude", ascending=False)

    # Pick from different fire zones
    def select_diverse(df, n):
        selected = []
        remaining = df.copy()
        if "fire_zone" in df.columns:
            for zone in sorted(df["fire_zone"].unique()):
                zone_rows = remaining[remaining["fire_zone"] == zone]
                if len(zone_rows) > 0 and len(selected) < n:
                    selected.append(zone_rows.iloc[0])
                    remaining = remaining.drop(zone_rows.index[0])
        while len(selected) < n and len(remaining) > 0:
            selected.append(remaining.iloc[0])
            remaining = remaining.iloc[1:]
        return pd.DataFrame(selected[:n])

    sel_fn = select_diverse(fn_sorted, 5)
    sel_fp = select_diverse(fp_sorted, 5)
    selected = pd.concat([sel_fn, sel_fp]).reset_index(drop=True)

    # Format output
    edge_cases = []
    for i, (_, row) in enumerate(selected.iterrows()):
        building = {
            "building_id": f"B{i+1:03d}",
            "lat": float(row["lat"]),
            "lon": float(row["lon"]),
            "structure_type": str(row.get("structure_type", "")),
            "address": str(row.get("address", "")),
            "gt_damage": str(row["damage"]),
            "gt_is_destroyed": bool(row["is_destroyed"]),
            "fixed_formula_score": float(row["fixed_formula_score"]),
            "score_rank_pct": float(row["score_rank_pct"]),
            "error_type": str(row["error_type"]),
            "error_magnitude": float(row["error_magnitude"]),
            "fire_zone": int(row["fire_zone"]),
            "distance_to_edge_m": float(row["distance_to_edge_m"]),
            "wind_exposure": float(row["wind_exposure"]),
            "ember_probability": float(row["ember_probability"]),
            "canopy_cover_pct": float(row["canopy_cover_pct"]),
            "n_within_10m": float(row["n_within_10m"]),
            "n_within_30m": float(row["n_within_30m"]),
            "n_within_100m": float(row["n_within_100m"]),
            "mean_dist_5nn": float(row["mean_dist_5nn"]),
            "building_spacing_score": float(row["building_spacing_score"]),
            "cascade_potential": float(row["cascade_potential"]),
        }
        edge_cases.append(building)

    # Print summary
    print(f"\n{'='*90}")
    print(f"SELECTED {len(edge_cases)} EDGE CASES FOR PHASE 0")
    print(f"{'='*90}\n")

    for b in edge_cases:
        gt = "DESTROYED" if b["gt_is_destroyed"] else "SURVIVED"
        print(
            f"  {b['building_id']} | {b['error_type']:15s} | "
            f"Score: {b['fixed_formula_score']:.4f} (rank {b['score_rank_pct']:.0%}) | "
            f"GT: {gt:9s} | Zone: {b['fire_zone']} | "
            f"Dist: {b['distance_to_edge_m']:+8.0f}m | "
            f"Canopy: {b['canopy_cover_pct']:5.1f}% | "
            f"Ember: {b['ember_probability']:.2f} | "
            f"Cascade: {b['cascade_potential']:.2f} | "
            f"N<10m: {b['n_within_10m']:.0f}"
        )

    # Save
    output_path = Path("results/phase0_edge_cases.json")
    output_path.parent.mkdir(exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(edge_cases, f, indent=2)
    print(f"\nSaved to {output_path}")

    return edge_cases


if __name__ == "__main__":
    main()
