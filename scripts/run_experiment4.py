#!/usr/bin/env python3
"""
Experiment 4 — Fix Edge Zone Regression + Structure Separation

4A: Zone-specific vulnerability weights — vulnerability weight higher
    in interior (low distance variance), lower at edge (distance already works)
4B: Add mean_dist_5nn (structure separation) as a feature — #1 predictor
    per NIST studies

Target: overall AUC ≥ 0.796 AND edge AUC ≥ 0.737 (no regression)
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
from src.data.fetch_vegetation import get_canopy_at

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger(__name__)

# Structure vulnerability (from Experiment 3)
STRUCTURE_VULNERABILITY = {
    "Mobile Home Triple Wide": 0.95, "Mobile Home Double Wide": 0.90,
    "Mobile Home Single Wide": 0.92, "Motor Home": 0.88,
    "Utility Misc Structure": 0.75,
    "Single Family Residence Single Story": 0.60,
    "Single Famliy Residence Single Story": 0.60,
    "Single Family Residence Multi Story": 0.50,
    "Multi Family Residence Single Story": 0.50,
    "Multi Family Residence Multi Story": 0.45,
    "Mixed Commercial/Residential": 0.50,
    "Commercial Building Single Story": 0.40,
    "Commercial Building Multi Story": 0.35,
    "Agriculture": 0.55, "Church": 0.40,
    "School": 0.25, "Hospital": 0.20, "Infrastructure": 0.15,
}


def compute_score(features: dict, config: dict) -> float:
    """Compute score with zone-aware vulnerability and separation."""
    inside = features["distance_to_edge_m"] < 0
    fire_zone = features["fire_zone"]

    # Zone-specific weight selection
    if fire_zone in (2, 3, 4):  # edge zones
        weights = config.get("edge", config["inside"] if inside else config["outside"])
    elif inside:
        weights = config["inside"]
    else:
        weights = config["outside"]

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
    vuln = features.get("structural_vulnerability", 0.65)

    # Structure separation: closer spacing = higher risk
    # mean_dist_5nn: ~5m (very dense) to 999m (isolated)
    # Convert to 0-1 score: closer = higher
    mean_5nn = features.get("mean_dist_5nn", 50.0)
    if np.isnan(mean_5nn) or mean_5nn > 500:
        mean_5nn = 500.0
    separation_score = 1.0 / (1.0 + mean_5nn / 15.0)  # ~0.75 at 5m, ~0.5 at 15m, ~0.23 at 50m

    spread_rate = 1.2 * (1 + 0.02 * (CAMP_FIRE["wind_speed_kmh"] * 1000 / 60) ** 0.5)
    fireline_int = 18000 * 0.16 * (spread_rate / 60.0)
    norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))

    heat_dist = max(abs(dist), 1.0) if dist > 0 else 10.0
    view_factor = min(1.0, (10.0 / heat_dist) ** 2)
    heat_flux = (5.67e-8 * 1000 ** 4 * view_factor) / 1000
    norm_heat = min(1.0, heat_flux / 40.0)

    feature_map = {
        "distance": distance_score, "canopy": canopy_score,
        "cascade": cascade, "fireline": norm_fireline,
        "heat": norm_heat, "ember": ember_adj, "wind": wind,
        "vulnerability": vuln, "separation": separation_score,
    }

    score = sum(weights.get(k, 0) * feature_map.get(k, 0) for k in weights)
    return float(min(1.0, max(0.0, score)))


def compute_auc(scores, labels):
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)
    desc_order = np.argsort(-scores)
    labels_sorted = labels[desc_order]
    n_pos, n_neg = labels.sum(), len(labels) - labels.sum()
    if n_pos == 0 or n_neg == 0:
        return 0.5
    tpr_prev, fpr_prev, tp, fp, auc = 0.0, 0.0, 0, 0, 0.0
    for i in range(len(labels_sorted)):
        if labels_sorted[i] == 1:
            tp += 1
        else:
            fp += 1
        tpr, fpr = tp / n_pos, fp / n_neg
        auc += (fpr - fpr_prev) * (tpr + tpr_prev) / 2
        tpr_prev, fpr_prev = tpr, fpr
    return float(auc)


def precision_at_k(scores, labels, k_pcts=(10, 20, 30)):
    scores, labels = np.asarray(scores), np.asarray(labels)
    results = {}
    for k in k_pcts:
        idx = int(len(scores) * (1 - k / 100))
        threshold = np.sort(scores)[idx]
        mask = scores >= threshold
        results[k] = float(labels[mask].sum() / mask.sum()) if mask.sum() > 0 else 0.0
    return results


CONFIGS = {
    "A_baseline": {
        "description": "Original baseline",
        "inside": {"distance": 0.35, "canopy": 0.20, "cascade": 0.15, "fireline": 0.15, "heat": 0.10, "ember": 0.05},
        "outside": {"distance": 0.40, "canopy": 0.20, "ember": 0.15, "heat": 0.10, "wind": 0.10, "cascade": 0.05},
    },
    "G_vuln_20pct": {
        "description": "Best from Exp3: vulnerability 20%",
        "inside": {"distance": 0.20, "canopy": 0.15, "cascade": 0.10, "fireline": 0.10, "heat": 0.10, "ember": 0.15, "vulnerability": 0.20},
        "outside": {"distance": 0.20, "canopy": 0.15, "ember": 0.15, "heat": 0.05, "wind": 0.10, "cascade": 0.15, "vulnerability": 0.20},
    },
    "I_zone_vuln": {
        "description": "4A: Zone-specific — vuln 20% inside, 10% at edge, keep distance high at edge",
        "inside": {"distance": 0.20, "canopy": 0.15, "cascade": 0.10, "fireline": 0.10, "heat": 0.10, "ember": 0.15, "vulnerability": 0.20},
        "outside": {"distance": 0.20, "canopy": 0.15, "ember": 0.15, "heat": 0.05, "wind": 0.10, "cascade": 0.15, "vulnerability": 0.20},
        "edge": {"distance": 0.30, "canopy": 0.20, "ember": 0.15, "heat": 0.10, "wind": 0.10, "cascade": 0.05, "vulnerability": 0.10},
    },
    "J_zone_vuln_sep": {
        "description": "4A+4B: Zone-specific vuln + separation distance",
        "inside": {"distance": 0.15, "canopy": 0.10, "cascade": 0.10, "fireline": 0.10, "heat": 0.05, "ember": 0.10, "vulnerability": 0.20, "separation": 0.15, "wind": 0.05},
        "outside": {"distance": 0.15, "canopy": 0.10, "ember": 0.15, "heat": 0.05, "wind": 0.10, "cascade": 0.10, "vulnerability": 0.20, "separation": 0.15},
        "edge": {"distance": 0.25, "canopy": 0.15, "ember": 0.15, "heat": 0.10, "wind": 0.10, "cascade": 0.05, "vulnerability": 0.10, "separation": 0.10},
    },
    "K_sep_only": {
        "description": "4B: Baseline + separation 15% (no vulnerability)",
        "inside": {"distance": 0.25, "canopy": 0.15, "cascade": 0.10, "fireline": 0.10, "heat": 0.10, "ember": 0.05, "separation": 0.15, "wind": 0.10},
        "outside": {"distance": 0.25, "canopy": 0.15, "ember": 0.15, "heat": 0.05, "wind": 0.10, "cascade": 0.05, "separation": 0.15},
    },
    "L_vuln15_sep10": {
        "description": "Balanced: vuln 15% + separation 10%, zone-specific edge",
        "inside": {"distance": 0.20, "canopy": 0.15, "cascade": 0.10, "fireline": 0.10, "heat": 0.05, "ember": 0.10, "vulnerability": 0.15, "separation": 0.10, "wind": 0.05},
        "outside": {"distance": 0.20, "canopy": 0.15, "ember": 0.15, "heat": 0.05, "wind": 0.10, "cascade": 0.05, "vulnerability": 0.15, "separation": 0.15},
        "edge": {"distance": 0.30, "canopy": 0.15, "ember": 0.15, "heat": 0.10, "wind": 0.10, "cascade": 0.05, "vulnerability": 0.08, "separation": 0.07},
    },
}


def main():
    gt_df = load_ground_truth()
    perimeter = load_fire_perimeter(PROCESSED_DIR / "camp_fire_final.geojson")

    canopy_data, canopy_tf, canopy_crs = None, None, None
    try:
        from src.data.fetch_vegetation import load_canopy_raster
        canopy_data, canopy_tf, canopy_crs = load_canopy_raster(EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif")
    except Exception:
        pass

    gt_gdf = gpd.GeoDataFrame(gt_df, geometry=gpd.points_from_xy(gt_df.lon, gt_df.lat), crs="EPSG:4326")
    logger.info("Computing neighborhoods...")
    neighborhood_df = compute_neighborhood_features(gt_gdf, fire_perimeter_geom=perimeter)

    wind_dir, wind_speed = CAMP_FIRE["wind_direction_deg"], CAMP_FIRE["wind_speed_kmh"]

    logger.info("Computing features...")
    all_features = []
    for i, (idx, row) in enumerate(gt_df.iterrows()):
        if (i + 1) % 5000 == 0:
            logger.info(f"  {i+1}/{len(gt_df)}...")
        lat, lon = row["lat"], row["lon"]
        dist = signed_distance_to_perimeter(lon, lat, perimeter)
        wind_exp = compute_wind_exposure_perimeter(lon, lat, perimeter, wind_dir)
        ember_prob = ember_probability_zones(dist, wind_speed, wind_exp > 0.3)

        canopy_pct = 30.0
        if canopy_data is not None:
            canopy_pct = get_canopy_at(lat, lon, canopy_data, canopy_tf, canopy_crs)
            if canopy_pct < 0:
                canopy_pct = 30.0

        n_10m = neighborhood_df.loc[idx, "n_within_10m"] if idx in neighborhood_df.index else 0
        n_30m = neighborhood_df.loc[idx, "n_within_30m"] if idx in neighborhood_df.index else 0
        bss = neighborhood_df.loc[idx, "building_spacing_score"] if idx in neighborhood_df.index else 0.0
        mean_5nn = neighborhood_df.loc[idx, "mean_dist_5nn"] if idx in neighborhood_df.index else 999.0

        for v_name in ['n_10m', 'n_30m', 'bss', 'mean_5nn']:
            v = locals()[v_name]
            if isinstance(v, float) and np.isnan(v):
                locals()[v_name] = 0.0 if v_name != 'mean_5nn' else 999.0

        n_10m = 0 if (isinstance(n_10m, float) and np.isnan(n_10m)) else float(n_10m)
        n_30m = 0 if (isinstance(n_30m, float) and np.isnan(n_30m)) else float(n_30m)
        bss = 0.0 if (isinstance(bss, float) and np.isnan(bss)) else float(bss)
        mean_5nn = 999.0 if (isinstance(mean_5nn, float) and np.isnan(mean_5nn)) else float(mean_5nn)

        cascade = compute_cascade_potential(n_10m, n_30m, bss)
        vuln = STRUCTURE_VULNERABILITY.get(row.get("structure_type", ""), 0.65)

        all_features.append({
            "is_destroyed": row["is_destroyed"],
            "distance_to_edge_m": dist, "wind_exposure": wind_exp,
            "ember_probability": ember_prob, "canopy_cover_pct": canopy_pct,
            "cascade_potential": cascade, "building_spacing_score": bss,
            "fire_zone": classify_fire_zone(dist, wind_exp),
            "structural_vulnerability": vuln, "mean_dist_5nn": mean_5nn,
        })

    features_df = pd.DataFrame(all_features)
    features_df = features_df[features_df["distance_to_edge_m"].abs() < 20000].copy()
    labels = features_df["is_destroyed"].astype(int).values
    logger.info(f"Buildings: {len(features_df)}")

    # Check separation discrimination
    sep_vals = 1.0 / (1.0 + features_df["mean_dist_5nn"].clip(upper=500).values / 15.0)
    d_sep, s_sep = sep_vals[labels == 1], sep_vals[labels == 0]
    print("\nSeparation score discrimination:")
    print(f"  Destroyed mean: {d_sep.mean():.3f}, Survived mean: {s_sep.mean():.3f}")
    corr, p = stats.spearmanr(sep_vals, labels)
    print(f"  Spearman r: {corr:.4f} (p={p:.2e})")

    results = {}
    for name, config in CONFIGS.items():
        scores = np.array([compute_score(row.to_dict(), config) for _, row in features_df.iterrows()])
        auc = compute_auc(scores, labels)
        pak = precision_at_k(scores, labels)
        d_scores, s_scores = scores[labels == 1], scores[labels == 0]
        sep = d_scores.mean() - s_scores.mean()
        corr, _ = stats.spearmanr(scores, labels)

        zone_aucs = {}
        for zone in sorted(features_df["fire_zone"].unique()):
            zm = features_df["fire_zone"].values == zone
            zl, zs = labels[zm], scores[zm]
            if zl.sum() > 0 and (zl == 0).sum() > 0:
                zone_aucs[int(zone)] = compute_auc(zs, zl)

        edge_mask = features_df["fire_zone"].isin([2, 3, 4]).values
        edge_auc = compute_auc(scores[edge_mask], labels[edge_mask]) if edge_mask.sum() > 10 else None

        results[name] = {
            "description": config["description"], "auc": round(auc, 4),
            "edge_auc": round(edge_auc, 4) if edge_auc else None,
            "p10": round(pak[10], 4), "p20": round(pak[20], 4),
            "sep": round(float(sep), 4), "corr": round(float(corr), 4),
            "zone_aucs": {str(k): round(v, 4) for k, v in zone_aucs.items()},
        }

    print(f"\n{'='*90}")
    print("EXPERIMENT 4 RESULTS")
    print(f"{'='*90}")
    print(f"{'Config':<20} {'AUC':>7} {'Edge':>7} {'P@10%':>7} {'P@20%':>7} {'Sep':>7} {'Corr':>7} {'Z1':>7} {'Z2':>7} {'Z3':>7}")
    print(f"{'-'*90}")
    for name, r in results.items():
        z = r["zone_aucs"]
        print(f"{name:<20} {r['auc']:>7.4f} {r['edge_auc'] or 0:>7.4f} {r['p10']:>6.1%} {r['p20']:>6.1%} {r['sep']:>7.4f} {r['corr']:>7.4f} {z.get('1',0):>7.4f} {z.get('2',0):>7.4f} {z.get('3',0):>7.4f}")

    baseline = results["A_baseline"]
    best = max(results.items(), key=lambda x: x[1]["auc"])
    best_edge_ok = max(
        ((n, r) for n, r in results.items() if r["edge_auc"] and r["edge_auc"] >= 0.737),
        key=lambda x: x[1]["auc"], default=(None, None)
    )

    print(f"\nBaseline:   AUC={baseline['auc']:.4f}, Edge={baseline['edge_auc']:.4f}")
    print(f"Best AUC:   {best[0]} AUC={best[1]['auc']:.4f} (+{best[1]['auc']-baseline['auc']:.4f}), Edge={best[1]['edge_auc']:.4f}")
    if best_edge_ok[0]:
        print(f"Best (edge≥0.737): {best_edge_ok[0]} AUC={best_edge_ok[1]['auc']:.4f} (+{best_edge_ok[1]['auc']-baseline['auc']:.4f}), Edge={best_edge_ok[1]['edge_auc']:.4f}")
        if best_edge_ok[1]["auc"] > baseline["auc"]:
            print("*** SUCCESS: AUC improved with NO edge regression ***")
    else:
        print("*** No config achieves edge AUC ≥ 0.737 ***")

    output = {
        "experiment": "Experiment 4 — Zone-Specific Vulnerability + Structure Separation",
        "date": datetime.now(timezone.utc).isoformat(),
        "n_buildings": len(features_df), "configs": results,
        "baseline_auc": baseline["auc"], "baseline_edge": baseline["edge_auc"],
        "best_config": best[0], "best_auc": best[1]["auc"],
        "best_with_edge_constraint": best_edge_ok[0] if best_edge_ok[0] else None,
    }
    with open("results/experiment4_results.json", "w") as f:
        json.dump(output, f, indent=2)


if __name__ == "__main__":
    main()
