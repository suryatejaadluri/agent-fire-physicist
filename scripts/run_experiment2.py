#!/usr/bin/env python3
"""
Experiment 2 — Calibrated Weight Validation

Tests multiple weight configurations from Phase 0 insights on the full
DINS dataset (23,624 buildings). Compares AUC and precision against the
0.739 baseline. Breaks down by fire zone.

Weight configs to test:
  A (baseline): Original weights
  B (ember boost): Boost ember, reduce distance
  C (ember + wind): Add wind inside perimeter
  D (aggressive): Maximum reweight based on Phase 0 findings
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import json
import math
import logging
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import rowcol
from scipy import stats

from src.config import CAMP_FIRE, PROCESSED_DIR, EXTERNAL_DIR
from src.spatial.analysis import load_fire_perimeter
from src.spatial.distance import signed_distance_to_perimeter
from src.validation.ground_truth import load_ground_truth
from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones
from src.engine.reconstructor import classify_fire_zone, compute_cascade_potential
from src.engine.neighborhood import compute_neighborhood_features
from src.data.fetch_vegetation import load_canopy_raster, get_canopy_at

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------
# Weight configurations
# -----------------------------------------------------------------------

WEIGHT_CONFIGS = {
    "A_baseline": {
        "description": "Original fixed formula (AUC 0.739 baseline)",
        "inside": {
            "distance": 0.35, "canopy": 0.20, "cascade": 0.15,
            "fireline": 0.15, "heat": 0.10, "ember": 0.05,
        },
        "outside": {
            "distance": 0.40, "canopy": 0.20, "ember": 0.15,
            "heat": 0.10, "wind": 0.10, "cascade": 0.05,
        },
        "wind_inside": False,
    },
    "B_ember_boost": {
        "description": "Boost ember from 5%→25% inside, reduce distance 35%→20%",
        "inside": {
            "distance": 0.20, "canopy": 0.15, "cascade": 0.15,
            "fireline": 0.10, "heat": 0.10, "ember": 0.25,
            "wind": 0.05,
        },
        "outside": {
            "distance": 0.20, "canopy": 0.15, "ember": 0.30,
            "heat": 0.05, "wind": 0.15, "cascade": 0.15,
        },
        "wind_inside": True,
    },
    "C_ember_wind": {
        "description": "Ember boost + wind directionality inside + reduced distance",
        "inside": {
            "distance": 0.15, "canopy": 0.15, "cascade": 0.15,
            "fireline": 0.10, "heat": 0.05, "ember": 0.25,
            "wind": 0.15,
        },
        "outside": {
            "distance": 0.15, "canopy": 0.10, "ember": 0.30,
            "heat": 0.05, "wind": 0.20, "cascade": 0.20,
        },
        "wind_inside": True,
    },
    "D_aggressive": {
        "description": "Maximum reweight: ember 30%, wind 15% inside, distance 15%",
        "inside": {
            "distance": 0.15, "canopy": 0.10, "cascade": 0.10,
            "fireline": 0.05, "heat": 0.05, "ember": 0.30,
            "wind": 0.15, "spacing": 0.10,
        },
        "outside": {
            "distance": 0.10, "canopy": 0.10, "ember": 0.30,
            "heat": 0.05, "wind": 0.20, "cascade": 0.15,
            "spacing": 0.10,
        },
        "wind_inside": True,
    },
}


def compute_score(features: dict, config: dict) -> float:
    """Compute intensity score using given weight config."""
    inside = features["distance_to_edge_m"] < 0
    weights = config["inside"] if inside else config["outside"]
    use_wind_inside = config.get("wind_inside", False)

    dist = features["distance_to_edge_m"]

    # Distance score (same as original)
    if dist < 0:
        depth = abs(dist)
        distance_score = 0.5 + 0.5 * min(1.0, math.log1p(depth) / math.log1p(10000))
    else:
        distance_score = 0.5 * math.exp(-dist / 100.0)

    canopy_score = features["canopy_cover_pct"] / 100.0
    ember_adj = min(1.0, features["ember_probability"] * (1.0 + features["canopy_cover_pct"] / 200.0))
    cascade = features["cascade_potential"]
    wind = features["wind_exposure"]
    spacing = features["building_spacing_score"]

    # Fireline (simplified)
    spread_rate = 1.2 * (1 + 0.02 * (CAMP_FIRE["wind_speed_kmh"] * 1000 / 60) ** 0.5)
    fireline_int = 18000 * 0.16 * (spread_rate / 60.0)
    norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))

    # Heat
    heat_dist = max(abs(dist), 1.0) if dist > 0 else 10.0
    view_factor = min(1.0, (10.0 / heat_dist) ** 2)
    heat_flux = (5.67e-8 * 1000 ** 4 * view_factor) / 1000
    norm_heat = min(1.0, heat_flux / 40.0)

    # Map feature names to values
    feature_map = {
        "distance": distance_score,
        "canopy": canopy_score,
        "cascade": cascade,
        "fireline": norm_fireline,
        "heat": norm_heat,
        "ember": ember_adj,
        "wind": wind if (not inside or use_wind_inside) else 0.0,
        "spacing": spacing,
    }

    score = sum(weights.get(k, 0) * feature_map.get(k, 0) for k in weights)
    return float(min(1.0, max(0.0, score)))


def compute_auc(scores, labels):
    """Compute AUC using the trapezoidal method (no sklearn dependency)."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)

    # Sort by score descending
    desc_order = np.argsort(-scores)
    labels_sorted = labels[desc_order]

    n_pos = labels.sum()
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5

    tpr_prev, fpr_prev = 0.0, 0.0
    tp, fp = 0, 0
    auc = 0.0

    for i in range(len(labels_sorted)):
        if labels_sorted[i] == 1:
            tp += 1
        else:
            fp += 1
        tpr = tp / n_pos
        fpr = fp / n_neg
        auc += (fpr - fpr_prev) * (tpr + tpr_prev) / 2
        tpr_prev, fpr_prev = tpr, fpr

    return float(auc)


def precision_at_k(scores, labels, k_pcts=(10, 20, 30, 50)):
    """Compute precision at top K%."""
    scores = np.asarray(scores)
    labels = np.asarray(labels)
    results = {}
    for k in k_pcts:
        threshold_idx = int(len(scores) * (1 - k / 100))
        threshold = np.sort(scores)[threshold_idx]
        mask = scores >= threshold
        if mask.sum() == 0:
            results[k] = 0.0
        else:
            results[k] = float(labels[mask].sum() / mask.sum())
    return results


def main():
    # Load data
    gt_df = load_ground_truth()
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)

    # Load canopy raster
    canopy_path = EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif"
    canopy_data, canopy_tf, canopy_crs = None, None, None
    try:
        canopy_data, canopy_tf, canopy_crs = load_canopy_raster(canopy_path)
        logger.info("Canopy raster loaded")
    except Exception as e:
        logger.warning(f"No canopy raster: {e}")

    # Build GeoDataFrame
    gt_gdf = gpd.GeoDataFrame(
        gt_df,
        geometry=gpd.points_from_xy(gt_df.lon, gt_df.lat),
        crs="EPSG:4326",
    )

    # Compute neighborhoods
    logger.info("Computing neighborhoods...")
    neighborhood_df = compute_neighborhood_features(gt_gdf, fire_perimeter_geom=perimeter)

    wind_dir = CAMP_FIRE["wind_direction_deg"]
    wind_speed = CAMP_FIRE["wind_speed_kmh"]

    # Compute features for all buildings
    logger.info("Computing features for all buildings...")
    all_features = []
    total = len(gt_df)

    for i, (idx, row) in enumerate(gt_df.iterrows()):
        if (i + 1) % 5000 == 0:
            logger.info(f"  {i+1}/{total}...")

        lat, lon = row["lat"], row["lon"]
        dist = signed_distance_to_perimeter(lon, lat, perimeter)
        wind_exp = compute_wind_exposure_perimeter(lon, lat, perimeter, wind_dir)
        is_downwind = wind_exp > 0.3
        ember_prob = ember_probability_zones(dist, wind_speed, is_downwind)

        canopy_pct = 30.0
        if canopy_data is not None:
            canopy_pct = get_canopy_at(lat, lon, canopy_data, canopy_tf, canopy_crs)
            if canopy_pct < 0:
                canopy_pct = 30.0

        n_10m = neighborhood_df.loc[idx, "n_within_10m"] if idx in neighborhood_df.index else 0
        n_30m = neighborhood_df.loc[idx, "n_within_30m"] if idx in neighborhood_df.index else 0
        bss = neighborhood_df.loc[idx, "building_spacing_score"] if idx in neighborhood_df.index else 0.0

        n_10m = 0 if (isinstance(n_10m, float) and np.isnan(n_10m)) else float(n_10m)
        n_30m = 0 if (isinstance(n_30m, float) and np.isnan(n_30m)) else float(n_30m)
        bss = 0.0 if (isinstance(bss, float) and np.isnan(bss)) else float(bss)

        cascade = compute_cascade_potential(n_10m, n_30m, bss)
        fire_zone = classify_fire_zone(dist, wind_exp)

        all_features.append({
            "lat": lat,
            "lon": lon,
            "is_destroyed": row["is_destroyed"],
            "distance_to_edge_m": dist,
            "wind_exposure": wind_exp,
            "ember_probability": ember_prob,
            "canopy_cover_pct": canopy_pct,
            "cascade_potential": cascade,
            "building_spacing_score": bss,
            "fire_zone": fire_zone,
        })

    features_df = pd.DataFrame(all_features)

    # Filter geocoding errors
    features_df = features_df[features_df["distance_to_edge_m"].abs() < 20000].copy()
    logger.info(f"After filtering: {len(features_df)} buildings")

    labels = features_df["is_destroyed"].astype(int).values

    # Run each weight config
    results = {}
    for config_name, config in WEIGHT_CONFIGS.items():
        logger.info(f"\nRunning config: {config_name} — {config['description']}")

        scores = np.array([
            compute_score(row.to_dict(), config)
            for _, row in features_df.iterrows()
        ])

        auc = compute_auc(scores, labels)
        pak = precision_at_k(scores, labels)

        # Score separation
        destroyed_scores = scores[labels == 1]
        survived_scores = scores[labels == 0]
        separation = destroyed_scores.mean() - survived_scores.mean()

        # Spearman correlation
        corr, corr_p = stats.spearmanr(scores, labels)

        # Per-zone AUC
        zone_aucs = {}
        for zone in sorted(features_df["fire_zone"].unique()):
            zone_mask = features_df["fire_zone"].values == zone
            if zone_mask.sum() > 10:
                zone_labels = labels[zone_mask]
                zone_scores = scores[zone_mask]
                if zone_labels.sum() > 0 and (zone_labels == 0).sum() > 0:
                    zone_aucs[int(zone)] = compute_auc(zone_scores, zone_labels)

        # Edge zone (zones 2-4)
        edge_mask = features_df["fire_zone"].isin([2, 3, 4]).values
        if edge_mask.sum() > 10:
            edge_auc = compute_auc(scores[edge_mask], labels[edge_mask])
        else:
            edge_auc = None

        results[config_name] = {
            "description": config["description"],
            "auc": round(auc, 4),
            "edge_auc": round(edge_auc, 4) if edge_auc else None,
            "precision_at_10": round(pak[10], 4),
            "precision_at_20": round(pak[20], 4),
            "precision_at_30": round(pak[30], 4),
            "score_separation": round(float(separation), 4),
            "spearman_corr": round(float(corr), 4),
            "zone_aucs": {str(k): round(v, 4) for k, v in zone_aucs.items()},
            "score_stats": {
                "destroyed_mean": round(float(destroyed_scores.mean()), 4),
                "survived_mean": round(float(survived_scores.mean()), 4),
                "destroyed_std": round(float(destroyed_scores.std()), 4),
                "survived_std": round(float(survived_scores.std()), 4),
            },
        }

        print(f"\n{'='*60}")
        print(f"CONFIG: {config_name}")
        print(f"  {config['description']}")
        print(f"{'='*60}")
        print(f"  AUC:          {auc:.4f}")
        print(f"  Edge AUC:     {edge_auc:.4f}" if edge_auc else "  Edge AUC:     N/A")
        print(f"  P@10%:        {pak[10]:.1%}")
        print(f"  P@20%:        {pak[20]:.1%}")
        print(f"  P@30%:        {pak[30]:.1%}")
        print(f"  Separation:   {separation:.4f}")
        print(f"  Spearman r:   {corr:.4f}")
        print(f"  Zone AUCs:    {zone_aucs}")

    # Comparison summary
    print(f"\n{'='*70}")
    print(f"COMPARISON SUMMARY")
    print(f"{'='*70}")
    print(f"{'Config':<20} {'AUC':>8} {'Edge':>8} {'P@10%':>8} {'P@20%':>8} {'Sep':>8}")
    print(f"{'-'*20} {'-'*8} {'-'*8} {'-'*8} {'-'*8} {'-'*8}")
    for name, r in results.items():
        print(
            f"{name:<20} {r['auc']:>8.4f} "
            f"{r['edge_auc']:>8.4f} " if r['edge_auc'] else f"{'N/A':>8} ",
            end=""
        )
        print(f"{r['precision_at_10']:>8.1%} {r['precision_at_20']:>8.1%} {r['score_separation']:>8.4f}")

    # Find best config
    best = max(results.items(), key=lambda x: x[1]["auc"])
    baseline_auc = results["A_baseline"]["auc"]
    best_auc = best[1]["auc"]
    improvement = best_auc - baseline_auc

    print(f"\nBest config: {best[0]} (AUC {best_auc:.4f}, +{improvement:.4f} over baseline)")
    if best_auc > baseline_auc:
        print("*** AUC IMPROVED OVER BASELINE ***")
    else:
        print("*** NO AUC IMPROVEMENT — investigate ***")

    # Save results
    output = {
        "experiment": "Experiment 2 — Calibrated Weight Validation",
        "date": datetime.now(timezone.utc).isoformat(),
        "n_buildings": len(features_df),
        "baseline_auc": baseline_auc,
        "best_config": best[0],
        "best_auc": best_auc,
        "improvement": round(improvement, 4),
        "configs": results,
    }

    output_path = Path("results/experiment2_results.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    logger.info(f"Saved to {output_path}")

    return output


if __name__ == "__main__":
    main()
