"""
Validate new wind exposure (perimeter-based) and ember transport (zone-based)
models against Camp Fire ground truth, comparing to the old origin-based models.

Evaluation focus: EDGE ZONE (distance_to_edge between -1000m and +500m)
where the base rate is ~40% destroyed — the zone where model signal matters most.
"""

import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats

# Ensure project root is importable
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    CAMP_FIRE, RAW_DIR, PROCESSED_DIR, EXTERNAL_DIR, DEGREES_TO_METERS,
)
from src.spatial.distance import (
    signed_distance_to_perimeter, calculate_wind_exposure,
)
from src.engine.physics import ember_transport_probability
from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones
from src.validation.parcel_matching import normalize_apn
from src.validation.metrics import evaluate_model, precision_at_k


def load_data():
    """Load fire perimeter, parcels, and ground truth; join GT to parcel centroids."""
    print("Loading fire perimeter...")
    perimeter_gdf = gpd.read_file(PROCESSED_DIR / "camp_fire_final.geojson")
    fire_perimeter = perimeter_gdf.geometry.union_all()
    print(f"  Perimeter loaded: {fire_perimeter.geom_type}")

    print("Loading parcels...")
    parcels_gdf = gpd.read_file(EXTERNAL_DIR / "butte_county_parcels.geojson")
    print(f"  Parcels: {len(parcels_gdf)}")

    print("Loading ground truth...")
    gt_df = pd.read_csv(RAW_DIR / "camp_fire_full_with_addresses.csv")
    gt_df["apn_normalized"] = gt_df["APN (parcel)"].apply(normalize_apn)
    gt_df["is_destroyed"] = (gt_df["* Damage"] == "Destroyed (>50%)").astype(int)
    print(f"  GT records: {len(gt_df)}")
    print(f"  Destroyed: {gt_df['is_destroyed'].sum()}")

    # Compute parcel centroids (project to UTM, centroid, back to 4326)
    print("Computing parcel centroids...")
    parcels_utm = parcels_gdf.to_crs(epsg=32610)
    parcels_gdf["centroid_geom"] = parcels_utm.geometry.centroid.to_crs(epsg=4326)
    parcels_gdf["centroid_lon"] = parcels_gdf["centroid_geom"].x
    parcels_gdf["centroid_lat"] = parcels_gdf["centroid_geom"].y

    # Join GT to parcels by APN
    print("Joining GT to parcels by APN...")
    # Deduplicate GT per APN: take worst damage
    gt_per_apn = gt_df.groupby("apn_normalized").agg(
        is_destroyed=("is_destroyed", "max"),
    ).reset_index()

    merged = parcels_gdf.merge(
        gt_per_apn,
        left_on="PARCEL_APN",
        right_on="apn_normalized",
        how="inner",
    )
    print(f"  Matched parcels with GT: {len(merged)}")
    print(f"  Destroyed in matched: {merged['is_destroyed'].sum()} "
          f"({merged['is_destroyed'].mean():.1%})")

    return fire_perimeter, merged


def compute_scores(merged_df, fire_perimeter):
    """Compute old and new wind/ember scores for each parcel."""
    fire_origin = CAMP_FIRE["origin"]
    wind_dir_deg = CAMP_FIRE["wind_direction_deg"]
    wind_speed_kmh = CAMP_FIRE["wind_speed_kmh"]

    n = len(merged_df)
    results = {
        "distance_to_edge": np.zeros(n),
        "old_wind": np.zeros(n),
        "new_wind": np.zeros(n),
        "old_ember": np.zeros(n),
        "new_ember": np.zeros(n),
        "new_ember_directional": np.zeros(n),
    }

    print(f"\nComputing scores for {n} parcels...")
    for i, (_, row) in enumerate(merged_df.iterrows()):
        if (i + 1) % 1000 == 0:
            print(f"  {i + 1}/{n}...")

        lon = row["centroid_lon"]
        lat = row["centroid_lat"]

        # Signed distance to perimeter
        dist = signed_distance_to_perimeter(lon, lat, fire_perimeter)
        results["distance_to_edge"][i] = dist

        # OLD wind exposure (from origin)
        results["old_wind"][i] = calculate_wind_exposure(
            lon, lat, fire_origin, wind_dir_deg
        )

        # NEW wind exposure (from perimeter)
        results["new_wind"][i] = compute_wind_exposure_perimeter(
            lon, lat, fire_perimeter, wind_dir_deg
        )

        # OLD ember probability (smooth exponential decay)
        ember_dist = abs(dist) if dist > 0 else 0.0
        results["old_ember"][i] = ember_transport_probability(
            ember_dist, wind_speed_kmh
        )

        # NEW ember probability (zone-based, non-directional baseline)
        results["new_ember"][i] = ember_probability_zones(
            dist, wind_speed_kmh, is_downwind=True
        )

        # NEW ember probability (zone-based, directional)
        is_downwind = results["new_wind"][i] > 0.3
        results["new_ember_directional"][i] = ember_probability_zones(
            dist, wind_speed_kmh, is_downwind=is_downwind
        )

    return results


def evaluate_edge_zone(merged_df, scores, edge_min=-1000, edge_max=500):
    """Evaluate models specifically in the edge zone where signal matters."""
    dist = scores["distance_to_edge"]
    edge_mask = (dist >= edge_min) & (dist <= edge_max)
    n_edge = edge_mask.sum()

    labels = merged_df["is_destroyed"].values
    edge_labels = labels[edge_mask]
    base_rate = edge_labels.mean()

    print(f"\n{'='*70}")
    print(f"EDGE ZONE EVALUATION (distance {edge_min}m to {edge_max}m)")
    print(f"{'='*70}")
    print(f"Parcels in edge zone: {n_edge}")
    print(f"Destroyed: {edge_labels.sum()} ({base_rate:.1%} base rate)")

    # Evaluate each model on edge zone
    models = {
        "Old Wind (origin-based)": scores["old_wind"][edge_mask],
        "New Wind (perimeter-based)": scores["new_wind"][edge_mask],
        "Old Ember (exponential decay)": scores["old_ember"][edge_mask],
        "New Ember (zone-based)": scores["new_ember"][edge_mask],
        "New Ember (zone + directional)": scores["new_ember_directional"][edge_mask],
    }

    results = {}
    for name, model_scores in models.items():
        r = evaluate_model(model_scores, edge_labels, name)
        results[name] = r

    return results


def evaluate_full(merged_df, scores):
    """Evaluate models on the full dataset."""
    labels = merged_df["is_destroyed"].values

    print(f"\n{'='*70}")
    print(f"FULL DATASET EVALUATION")
    print(f"{'='*70}")
    print(f"Total parcels: {len(labels)}")
    print(f"Destroyed: {labels.sum()} ({labels.mean():.1%} base rate)")

    models = {
        "Old Wind (origin-based)": scores["old_wind"],
        "New Wind (perimeter-based)": scores["new_wind"],
        "Old Ember (exponential decay)": scores["old_ember"],
        "New Ember (zone-based)": scores["new_ember"],
        "New Ember (zone + directional)": scores["new_ember_directional"],
    }

    results = {}
    for name, model_scores in models.items():
        r = evaluate_model(model_scores, labels, name)
        results[name] = r

    return results


def print_summary(edge_results, full_results):
    """Print a comparison summary table."""
    print(f"\n{'='*70}")
    print("SUMMARY COMPARISON")
    print(f"{'='*70}")

    print(f"\n{'Model':<40} {'Spearman':>10} {'P@10%':>10} {'P@20%':>10} {'P@30%':>10}")
    print("-" * 70)

    for zone_label, results in [("EDGE ZONE", edge_results), ("FULL", full_results)]:
        print(f"\n  --- {zone_label} ---")
        for name, r in results.items():
            corr = r["spearman_corr"]
            p10 = r["precision_at_k"].get(10, {}).get("precision", 0)
            p20 = r["precision_at_k"].get(20, {}).get("precision", 0)
            p30 = r["precision_at_k"].get(30, {}).get("precision", 0)
            print(f"  {name:<38} {corr:>10.3f} {p10:>10.1%} {p20:>10.1%} {p30:>10.1%}")

    # Highlight improvements
    print(f"\n{'='*70}")
    print("KEY IMPROVEMENTS")
    print(f"{'='*70}")

    for zone_label, results in [("Edge Zone", edge_results), ("Full Dataset", full_results)]:
        print(f"\n  {zone_label}:")
        old_wind = results.get("Old Wind (origin-based)", {})
        new_wind = results.get("New Wind (perimeter-based)", {})
        if old_wind and new_wind:
            delta_corr = new_wind["spearman_corr"] - old_wind["spearman_corr"]
            print(f"    Wind Spearman: {old_wind['spearman_corr']:.3f} -> "
                  f"{new_wind['spearman_corr']:.3f} (delta={delta_corr:+.3f})")

        old_ember = results.get("Old Ember (exponential decay)", {})
        new_ember = results.get("New Ember (zone + directional)", {})
        if old_ember and new_ember:
            delta_corr = new_ember["spearman_corr"] - old_ember["spearman_corr"]
            print(f"    Ember Spearman: {old_ember['spearman_corr']:.3f} -> "
                  f"{new_ember['spearman_corr']:.3f} (delta={delta_corr:+.3f})")


def main():
    fire_perimeter, merged_df = load_data()
    scores = compute_scores(merged_df, fire_perimeter)

    # Add scores to dataframe for inspection
    for key, vals in scores.items():
        merged_df[key] = vals

    # Evaluate
    full_results = evaluate_full(merged_df, scores)
    edge_results = evaluate_edge_zone(merged_df, scores)

    print_summary(edge_results, full_results)


if __name__ == "__main__":
    main()
