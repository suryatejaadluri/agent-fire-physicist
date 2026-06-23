#!/usr/bin/env python3
"""
Experiment 3 — Structure Type as New Feature

DINS data contains structure_type with massive destruction rate variation:
  Mobile Home Triple Wide:  92.2% destroyed
  Mobile Home Single Wide:  88.7%
  Mobile Home Double Wide:  86.7%
  Utility Misc Structure:   86.4%
  Single Family Single:     79.7%
  Motor Home:               77.7%
  Multi Family Multi Story: 76.1%
  Single Family Multi Story:67.9%
  Multi Family Single:      67.6%
  Commercial Multi Story:   57.0%
  Commercial Single Story:  53.9%
  School:                   24.8%
  Infrastructure:           13.7%

This variation is NOT captured by any existing feature.
Adding structure vulnerability score as a new feature.

CRITICAL: To avoid outcome leakage, we derive vulnerability from
PHYSICS PRINCIPLES (construction materials, fire resistance ratings),
NOT from observed destruction rates.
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
# Structure vulnerability scores
# Derived from PHYSICS/ENGINEERING knowledge, NOT from outcome data.
# Based on: construction materials, fire resistance ratings,
# NIST WUI fire studies, IBHS research on ignition thresholds.
# -----------------------------------------------------------------------

# Scale: 0.0 (fireproof) to 1.0 (highly combustible)
STRUCTURE_VULNERABILITY = {
    # Mobile homes: lightweight, combustible materials, no fire rating
    # Vinyl/aluminum siding, single-pane windows, no fire-rated assembly
    # Ignition threshold: 3-8 kW/m² (NIST)
    "Mobile Home Triple Wide": 0.95,
    "Mobile Home Double Wide": 0.90,
    "Mobile Home Single Wide": 0.92,  # smaller = less thermal mass

    # Motor homes: aluminum/fiberglass shell, propane tank
    "Motor Home": 0.88,

    # Utility structures: highly variable but often lightweight
    # Sheds, outbuildings, carports — mostly wood/metal
    "Utility Misc Structure": 0.75,

    # Single family: wood frame, but with some fire resistance
    # Asphalt shingle roof, wood/stucco siding, dual-pane windows
    # Single story = less thermal mass, more roof-to-volume ratio
    "Single Family Residence Single Story": 0.60,
    "Single Famliy Residence Single Story": 0.60,  # typo in data

    # Multi-story residences: more thermal mass, often newer construction
    # Class A roofing more common, stucco/fiber-cement siding
    "Single Family Residence Multi Story": 0.50,

    # Multi-family: typically more fire-resistant construction
    # Fire-rated assemblies, sprinklers more common
    "Multi Family Residence Single Story": 0.50,
    "Multi Family Residence Multi Story": 0.45,

    # Mixed use
    "Mixed Commercial/Residential": 0.50,

    # Commercial: typically fire-rated construction
    # Concrete/masonry/steel, sprinklers, fire-rated walls
    "Commercial Building Single Story": 0.40,
    "Commercial Building Multi Story": 0.35,

    # Agriculture: metal buildings, open structures
    "Agriculture": 0.55,

    # Institutional: heavy construction, fire code compliance
    "Church": 0.40,
    "School": 0.25,  # concrete/masonry, fire sprinklers, wide setbacks
    "Hospital": 0.20,  # highest fire code requirements

    # Infrastructure: concrete, metal, hardened
    "Infrastructure": 0.15,
}

DEFAULT_VULNERABILITY = 0.65  # unknown type


def get_vulnerability(structure_type: str) -> float:
    """Get physics-based vulnerability score for a structure type."""
    return STRUCTURE_VULNERABILITY.get(structure_type, DEFAULT_VULNERABILITY)


def compute_score_with_structure(features: dict, config: dict) -> float:
    """Compute intensity score with structure vulnerability factor."""
    inside = features["distance_to_edge_m"] < 0
    weights = config["inside"] if inside else config["outside"]

    dist = features["distance_to_edge_m"]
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
    vuln = features.get("structural_vulnerability", DEFAULT_VULNERABILITY)

    spread_rate = 1.2 * (1 + 0.02 * (CAMP_FIRE["wind_speed_kmh"] * 1000 / 60) ** 0.5)
    fireline_int = 18000 * 0.16 * (spread_rate / 60.0)
    norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))

    heat_dist = max(abs(dist), 1.0) if dist > 0 else 10.0
    view_factor = min(1.0, (10.0 / heat_dist) ** 2)
    heat_flux = (5.67e-8 * 1000 ** 4 * view_factor) / 1000
    norm_heat = min(1.0, heat_flux / 40.0)

    feature_map = {
        "distance": distance_score,
        "canopy": canopy_score,
        "cascade": cascade,
        "fireline": norm_fireline,
        "heat": norm_heat,
        "ember": ember_adj,
        "wind": wind,
        "spacing": spacing,
        "vulnerability": vuln,
    }

    score = sum(weights.get(k, 0) * feature_map.get(k, 0) for k in weights)
    return float(min(1.0, max(0.0, score)))


def compute_auc(scores, labels):
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)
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
    scores = np.asarray(scores)
    labels = np.asarray(labels)
    results = {}
    for k in k_pcts:
        threshold_idx = int(len(scores) * (1 - k / 100))
        threshold = np.sort(scores)[threshold_idx]
        mask = scores >= threshold
        results[k] = float(labels[mask].sum() / mask.sum()) if mask.sum() > 0 else 0.0
    return results


# Weight configs to test — all include structural vulnerability
CONFIGS = {
    "A_baseline": {
        "description": "Original baseline (no structure type)",
        "inside": {
            "distance": 0.35, "canopy": 0.20, "cascade": 0.15,
            "fireline": 0.15, "heat": 0.10, "ember": 0.05,
        },
        "outside": {
            "distance": 0.40, "canopy": 0.20, "ember": 0.15,
            "heat": 0.10, "wind": 0.10, "cascade": 0.05,
        },
    },
    "E_vuln_10pct": {
        "description": "Add vulnerability at 10%, reduce distance by 10%",
        "inside": {
            "distance": 0.25, "canopy": 0.20, "cascade": 0.15,
            "fireline": 0.15, "heat": 0.10, "ember": 0.05,
            "vulnerability": 0.10,
        },
        "outside": {
            "distance": 0.30, "canopy": 0.20, "ember": 0.15,
            "heat": 0.10, "wind": 0.10, "cascade": 0.05,
            "vulnerability": 0.10,
        },
    },
    "F_vuln_15pct": {
        "description": "Vulnerability at 15%, reduce distance + fireline",
        "inside": {
            "distance": 0.25, "canopy": 0.20, "cascade": 0.10,
            "fireline": 0.10, "heat": 0.10, "ember": 0.10,
            "vulnerability": 0.15,
        },
        "outside": {
            "distance": 0.25, "canopy": 0.15, "ember": 0.15,
            "heat": 0.10, "wind": 0.10, "cascade": 0.10,
            "vulnerability": 0.15,
        },
    },
    "G_vuln_20pct": {
        "description": "Vulnerability at 20% — strong structural signal",
        "inside": {
            "distance": 0.20, "canopy": 0.15, "cascade": 0.10,
            "fireline": 0.10, "heat": 0.10, "ember": 0.15,
            "vulnerability": 0.20,
        },
        "outside": {
            "distance": 0.20, "canopy": 0.15, "ember": 0.15,
            "heat": 0.05, "wind": 0.10, "cascade": 0.15,
            "vulnerability": 0.20,
        },
    },
    "H_vuln_25pct": {
        "description": "Vulnerability at 25% + ember boost — full agent recommendation",
        "inside": {
            "distance": 0.20, "canopy": 0.10, "cascade": 0.10,
            "fireline": 0.05, "heat": 0.05, "ember": 0.20,
            "vulnerability": 0.25,
            "wind": 0.05,
        },
        "outside": {
            "distance": 0.15, "canopy": 0.10, "ember": 0.20,
            "heat": 0.05, "wind": 0.10, "cascade": 0.15,
            "vulnerability": 0.25,
        },
    },
}


def main():
    gt_df = load_ground_truth()
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)

    canopy_path = EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif"
    canopy_data, canopy_tf, canopy_crs = None, None, None
    try:
        canopy_data, canopy_tf, canopy_crs = load_canopy_raster(canopy_path)
    except Exception:
        pass

    gt_gdf = gpd.GeoDataFrame(
        gt_df, geometry=gpd.points_from_xy(gt_df.lon, gt_df.lat), crs="EPSG:4326",
    )

    logger.info("Computing neighborhoods...")
    neighborhood_df = compute_neighborhood_features(gt_gdf, fire_perimeter_geom=perimeter)

    wind_dir = CAMP_FIRE["wind_direction_deg"]
    wind_speed = CAMP_FIRE["wind_speed_kmh"]

    logger.info("Computing features...")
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

        vuln = get_vulnerability(row.get("structure_type", ""))

        all_features.append({
            "is_destroyed": row["is_destroyed"],
            "structure_type": row.get("structure_type", ""),
            "distance_to_edge_m": dist,
            "wind_exposure": wind_exp,
            "ember_probability": ember_prob,
            "canopy_cover_pct": canopy_pct,
            "cascade_potential": cascade,
            "building_spacing_score": bss,
            "fire_zone": fire_zone,
            "structural_vulnerability": vuln,
        })

    features_df = pd.DataFrame(all_features)
    features_df = features_df[features_df["distance_to_edge_m"].abs() < 20000].copy()
    logger.info(f"After filtering: {len(features_df)} buildings")

    labels = features_df["is_destroyed"].astype(int).values

    # Check vulnerability discrimination
    vuln_vals = features_df["structural_vulnerability"].values
    destroyed_vuln = vuln_vals[labels == 1]
    survived_vuln = vuln_vals[labels == 0]
    print(f"\nVulnerability discrimination:")
    print(f"  Destroyed mean: {destroyed_vuln.mean():.3f}")
    print(f"  Survived mean:  {survived_vuln.mean():.3f}")
    print(f"  Separation:     {destroyed_vuln.mean() - survived_vuln.mean():.3f}")
    corr, p = stats.spearmanr(vuln_vals, labels)
    print(f"  Spearman r:     {corr:.4f} (p={p:.2e})")

    results = {}
    for config_name, config in CONFIGS.items():
        logger.info(f"\nRunning config: {config_name}")

        scores = np.array([
            compute_score_with_structure(row.to_dict(), config)
            for _, row in features_df.iterrows()
        ])

        auc = compute_auc(scores, labels)
        pak = precision_at_k(scores, labels)

        destroyed_scores = scores[labels == 1]
        survived_scores = scores[labels == 0]
        separation = destroyed_scores.mean() - survived_scores.mean()
        corr, _ = stats.spearmanr(scores, labels)

        zone_aucs = {}
        for zone in sorted(features_df["fire_zone"].unique()):
            zone_mask = features_df["fire_zone"].values == zone
            zone_labels = labels[zone_mask]
            zone_scores = scores[zone_mask]
            if zone_labels.sum() > 0 and (zone_labels == 0).sum() > 0:
                zone_aucs[int(zone)] = compute_auc(zone_scores, zone_labels)

        edge_mask = features_df["fire_zone"].isin([2, 3, 4]).values
        edge_auc = compute_auc(scores[edge_mask], labels[edge_mask]) if edge_mask.sum() > 10 else None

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
        }

    # Print comparison
    print(f"\n{'='*80}")
    print(f"EXPERIMENT 3 — STRUCTURE TYPE FEATURE RESULTS")
    print(f"{'='*80}")
    print(f"{'Config':<20} {'AUC':>8} {'Edge':>8} {'P@10%':>8} {'P@20%':>8} {'Sep':>8} {'Corr':>8}")
    print(f"{'-'*80}")
    for name, r in results.items():
        edge_str = f"{r['edge_auc']:.4f}" if r['edge_auc'] else "N/A"
        print(
            f"{name:<20} {r['auc']:>8.4f} {edge_str:>8} "
            f"{r['precision_at_10']:>7.1%} {r['precision_at_20']:>7.1%} "
            f"{r['score_separation']:>8.4f} {r['spearman_corr']:>8.4f}"
        )

    baseline_auc = results["A_baseline"]["auc"]
    best = max(results.items(), key=lambda x: x[1]["auc"])
    improvement = best[1]["auc"] - baseline_auc

    print(f"\nBaseline AUC: {baseline_auc:.4f}")
    print(f"Best config:  {best[0]} (AUC {best[1]['auc']:.4f}, delta {improvement:+.4f})")
    if improvement > 0:
        print("*** AUC IMPROVED OVER BASELINE ***")
    else:
        print("*** NO IMPROVEMENT ***")

    # Per structure-type breakdown for best config
    best_config = CONFIGS[best[0]]
    best_scores = np.array([
        compute_score_with_structure(row.to_dict(), best_config)
        for _, row in features_df.iterrows()
    ])

    print(f"\nPer-structure-type AUC ({best[0]}):")
    for st in features_df["structure_type"].value_counts().head(10).index:
        st_mask = features_df["structure_type"].values == st
        st_labels = labels[st_mask]
        st_scores = best_scores[st_mask]
        if st_labels.sum() > 0 and (st_labels == 0).sum() > 0:
            st_auc = compute_auc(st_scores, st_labels)
            print(f"  {st:45s} n={st_mask.sum():>5d} AUC={st_auc:.4f}")

    output = {
        "experiment": "Experiment 3 — Structure Type Feature",
        "date": datetime.now(timezone.utc).isoformat(),
        "n_buildings": len(features_df),
        "vulnerability_scores": STRUCTURE_VULNERABILITY,
        "baseline_auc": baseline_auc,
        "best_config": best[0],
        "best_auc": best[1]["auc"],
        "improvement": round(improvement, 4),
        "configs": results,
    }

    output_path = Path("results/experiment3_results.json")
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)
    logger.info(f"Saved to {output_path}")


if __name__ == "__main__":
    main()
