"""
Validate terrain features against Camp Fire ground truth destruction labels.

Loads the DEM, precomputes terrain grids, extracts features at parcel centroids,
and computes Spearman correlations with destruction outcome.

Also evaluates on the EDGE ZONE (1km inside to 500m outside perimeter) where
terrain effects on fire behavior are most discriminative.
"""

import sys
from pathlib import Path

# Ensure project root is on PYTHONPATH
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy.stats import spearmanr

from src.config import RAW_DIR, PROCESSED_DIR, EXTERNAL_DIR, CAMP_FIRE
from src.data.fetch_terrain import load_dem
from src.engine.terrain import (
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
    TERRAIN_CLASSES,
    TERRAIN_CLASS_NAMES,
)
from src.validation.parcel_matching import normalize_apn
from src.spatial.distance import signed_distance_to_perimeter


def main():
    print("=" * 70)
    print("TERRAIN FEATURE VALIDATION — Camp Fire 2018")
    print("=" * 70)

    # --- Load DEM ---
    dem_data, dem_transform, dem_crs = load_dem()

    # --- Precompute terrain grids ---
    print("\nPrecomputing terrain grids (TPI, TRI, curvature, slope, aspect)...")
    terrain_grids = compute_terrain_grid(dem_data, dem_transform, cell_size_m=30.0)
    print("  Done.")

    # Print terrain class distribution
    tc = terrain_grids["terrain_class"]
    print("\n  Terrain class distribution across DEM:")
    for code in sorted(TERRAIN_CLASS_NAMES.keys()):
        name = TERRAIN_CLASS_NAMES[code]
        count = np.sum(tc == code)
        pct = 100.0 * count / tc.size
        print(f"    {name:12s}: {count:8d} pixels ({pct:5.1f}%)")

    # --- Load ground truth ---
    print("\nLoading ground truth...")
    gt_df = pd.read_csv(RAW_DIR / "camp_fire_full_with_addresses.csv")
    gt_df["apn_normalized"] = gt_df["APN (parcel)"].apply(normalize_apn)
    print(f"  GT records: {len(gt_df)}")

    # Binary destruction label
    gt_df["destroyed"] = (gt_df["* Damage"] == "Destroyed (>50%)").astype(int)

    # --- Load parcels and get centroids ---
    print("Loading parcels...")
    parcels_gdf = gpd.read_file(EXTERNAL_DIR / "butte_county_parcels.geojson")
    print(f"  Parcels: {len(parcels_gdf)}")

    # Project to UTM for centroid, then back to 4326
    parcels_utm = parcels_gdf.to_crs(epsg=32610)
    parcels_utm["centroid"] = parcels_utm.geometry.centroid
    centroids_4326 = gpd.GeoDataFrame(
        parcels_utm[["PARCEL_APN"]],
        geometry=parcels_utm["centroid"],
        crs="EPSG:32610",
    ).to_crs(epsg=4326)
    parcels_gdf["centroid_lat"] = centroids_4326.geometry.y.values
    parcels_gdf["centroid_lon"] = centroids_4326.geometry.x.values

    # --- Join GT to parcels by APN ---
    print("Joining GT to parcels by APN...")
    merged = gt_df.merge(
        parcels_gdf[["PARCEL_APN", "centroid_lat", "centroid_lon"]],
        left_on="apn_normalized",
        right_on="PARCEL_APN",
        how="inner",
    )
    # Drop duplicates (multiple GT records for same APN: take worst damage)
    merged = merged.sort_values("destroyed", ascending=False).drop_duplicates(
        subset="PARCEL_APN", keep="first"
    )
    print(f"  Matched GT-parcel records: {len(merged)}")

    # --- Load fire perimeter ---
    print("Loading fire perimeter...")
    perim_gdf = gpd.read_file(PROCESSED_DIR / "camp_fire_final.geojson")
    perimeter_geom = perim_gdf.geometry.union_all()
    print("  Done.")

    # --- Filter to parcels inside fire perimeter ---
    from shapely.geometry import Point

    print("Filtering to parcels inside fire perimeter...")
    inside_mask = merged.apply(
        lambda r: perimeter_geom.contains(Point(r["centroid_lon"], r["centroid_lat"])),
        axis=1,
    )
    df = merged[inside_mask].copy()
    print(f"  Parcels inside perimeter: {len(df)}")
    print(f"  Destroyed: {df['destroyed'].sum()}")
    print(f"  Not destroyed: {(1 - df['destroyed']).sum()}")

    # --- Extract terrain features ---
    wind_dir = CAMP_FIRE["wind_direction_deg"]
    print(f"\nExtracting terrain features at {len(df)} parcel centroids...")

    feature_records = []
    for _, row in df.iterrows():
        feats = get_terrain_features_at_point(
            row["centroid_lat"], row["centroid_lon"],
            terrain_grids, dem_transform,
        )
        feats["wind_accel"] = wind_acceleration_factor(
            feats["terrain_class"], wind_dir, feats["aspect"]
        )
        feats["destroyed"] = row["destroyed"]
        feats["PARCEL_APN"] = row["PARCEL_APN"]
        feats["lat"] = row["centroid_lat"]
        feats["lon"] = row["centroid_lon"]
        feature_records.append(feats)

    feat_df = pd.DataFrame(feature_records)
    print(f"  Extracted features for {len(feat_df)} parcels.")
    valid = feat_df.dropna(subset=["slope"])
    print(f"  Valid (inside DEM bounds): {len(valid)}")

    # --- Compute signed distance to perimeter edge ---
    print("Computing signed distance to perimeter edge...")
    valid = valid.copy()
    valid["dist_to_edge"] = valid.apply(
        lambda r: signed_distance_to_perimeter(r["lon"], r["lat"], perimeter_geom),
        axis=1,
    )

    # --- Correlations: ALL parcels inside perimeter ---
    print("\n" + "=" * 70)
    print("SPEARMAN CORRELATIONS WITH DESTRUCTION — ALL PARCELS INSIDE PERIMETER")
    print("=" * 70)

    numeric_features = [
        "tpi_fine", "tpi_coarse", "tri", "profile_curvature",
        "slope", "wind_accel", "terrain_class",
    ]
    _print_correlations(valid, numeric_features)

    # --- Terrain class breakdown ---
    print("\n" + "-" * 50)
    print("DESTRUCTION RATE BY TERRAIN CLASS")
    print("-" * 50)
    for code in sorted(TERRAIN_CLASS_NAMES.keys()):
        name = TERRAIN_CLASS_NAMES[code]
        subset = valid[valid["terrain_class"] == code]
        if len(subset) == 0:
            continue
        n = len(subset)
        n_dest = subset["destroyed"].sum()
        rate = n_dest / n
        print(f"  {name:12s}: {rate:6.1%} destroyed  ({n_dest:4d}/{n:5d})")

    overall_rate = valid["destroyed"].mean()
    print(f"  {'OVERALL':12s}: {overall_rate:6.1%} destroyed  ({int(valid['destroyed'].sum()):4d}/{len(valid):5d})")

    # --- EDGE ZONE analysis ---
    print("\n" + "=" * 70)
    print("EDGE ZONE ANALYSIS (1km inside to 500m outside perimeter)")
    print("=" * 70)

    edge_mask = (valid["dist_to_edge"] >= -1000) & (valid["dist_to_edge"] <= 500)
    edge_df = valid[edge_mask].copy()
    print(f"  Edge zone parcels: {len(edge_df)}")
    print(f"  Destroyed: {edge_df['destroyed'].sum()}")
    print(f"  Not destroyed: {(1 - edge_df['destroyed']).sum()}")

    if len(edge_df) > 30:
        print("\n  SPEARMAN CORRELATIONS — EDGE ZONE")
        _print_correlations(edge_df, numeric_features, indent="  ")

        print(f"\n  DESTRUCTION RATE BY TERRAIN CLASS — EDGE ZONE")
        for code in sorted(TERRAIN_CLASS_NAMES.keys()):
            name = TERRAIN_CLASS_NAMES[code]
            subset = edge_df[edge_df["terrain_class"] == code]
            if len(subset) == 0:
                continue
            n = len(subset)
            n_dest = subset["destroyed"].sum()
            rate = n_dest / n
            print(f"    {name:12s}: {rate:6.1%} destroyed  ({n_dest:4d}/{n:5d})")
        edge_rate = edge_df["destroyed"].mean()
        print(f"    {'OVERALL':12s}: {edge_rate:6.1%} destroyed  ({int(edge_df['destroyed'].sum()):4d}/{len(edge_df):5d})")
    else:
        print("  Too few edge zone parcels for reliable analysis.")

    # --- Summary ---
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print("Terrain features extracted from USGS 3DEP DEM (30m resolution).")
    print("TPI at two scales captures canyon/ridge morphology.")
    print("wind_accel combines terrain class with wind-aspect alignment.")
    print("Terrain CLASS (categorical) encodes landform type for ML features.")


def _print_correlations(df, features, indent=""):
    """Print Spearman correlations with destruction label."""
    results = []
    for feat in features:
        valid_mask = df[feat].notna() & df["destroyed"].notna()
        if valid_mask.sum() < 10:
            continue
        rho, pval = spearmanr(df.loc[valid_mask, feat], df.loc[valid_mask, "destroyed"])
        results.append((feat, rho, pval, valid_mask.sum()))

    results.sort(key=lambda x: abs(x[1]), reverse=True)
    print(f"{indent}{'Feature':25s} {'Spearman rho':>12s} {'p-value':>12s} {'N':>6s}")
    print(f"{indent}{'-'*57}")
    for feat, rho, pval, n in results:
        sig = "***" if pval < 0.001 else "**" if pval < 0.01 else "*" if pval < 0.05 else ""
        print(f"{indent}{feat:25s} {rho:12.4f} {pval:12.2e} {n:6d} {sig}")


if __name__ == "__main__":
    main()
