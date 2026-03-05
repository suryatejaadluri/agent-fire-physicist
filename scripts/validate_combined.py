#!/usr/bin/env python3
"""
Combined validation: ALL new features from domain research agents.
Integrates neighborhood, terrain, wind, ember into a single feature matrix
and trains optimal models.
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd
import geopandas as gpd
from scipy import stats

from src.config import EXTERNAL_DIR, RAW_DIR, PROCESSED_DIR, CAMP_FIRE
from src.validation.parcel_matching import normalize_apn
from src.spatial.distance import signed_distance_to_perimeter, distance_from_origin
from src.spatial.analysis import load_fire_perimeter
from src.data.fetch_terrain import load_dem


def prepare_dataset():
    """Load and join GT + parcels, deduplicate to one row per APN."""
    print("Loading data...")
    parcels = gpd.read_file(EXTERNAL_DIR / "butte_county_parcels.geojson")
    gt = pd.read_csv(RAW_DIR / "camp_fire_full_with_addresses.csv")
    gt["apn_normalized"] = gt["APN (parcel)"].apply(normalize_apn)

    # Parcel centroids
    parcels_proj = parcels.to_crs(epsg=32610)
    centroids_4326 = parcels_proj.geometry.centroid.to_crs(epsg=4326)
    parcels["centroid_lon"] = centroids_4326.x
    parcels["centroid_lat"] = centroids_4326.y

    # Join
    merged = gt.merge(
        parcels[["PARCEL_APN", "centroid_lon", "centroid_lat"]],
        left_on="apn_normalized", right_on="PARCEL_APN", how="inner",
    )

    # Deduplicate: worst damage per APN
    damage_rank = {
        "Destroyed (>50%)": 3, "Major (26-50%)": 2,
        "Minor (10-25%)": 1, "Affected (1-9%)": 1, "No Damage": 0,
    }
    merged["damage_rank"] = merged["* Damage"].map(damage_rank).fillna(0)
    apn_level = merged.sort_values("damage_rank", ascending=False).drop_duplicates("PARCEL_APN", keep="first")
    apn_level["is_destroyed"] = (apn_level["* Damage"] == "Destroyed (>50%)").astype(int)

    print(f"  Parcels: {len(apn_level)}, Destroyed: {apn_level['is_destroyed'].sum()} ({apn_level['is_destroyed'].mean()*100:.1f}%)")
    return apn_level, parcels


def extract_all_features(dataset, parcels, perimeter, dem_path):
    """Extract ALL features: distance, terrain, neighborhood, wind, ember."""
    features = pd.DataFrame(index=dataset.index)

    # --- Distance features ---
    print("\nExtracting distance features...")
    distances = []
    origin_distances = []
    for _, row in dataset.iterrows():
        d = signed_distance_to_perimeter(row["centroid_lon"], row["centroid_lat"], perimeter)
        distances.append(d)
        od = distance_from_origin(row["centroid_lon"], row["centroid_lat"], CAMP_FIRE["origin"])
        origin_distances.append(od)
    features["distance_to_edge_m"] = distances
    features["distance_from_origin_m"] = origin_distances
    features["distance_score"] = features["distance_to_edge_m"].apply(
        lambda d: 0.0 if d > 0 else min(1.0, 0.5 + (-d / 2000))
    )

    # --- Terrain features ---
    print("Extracting terrain features...")
    try:
        from src.engine.terrain import compute_terrain_grid, get_terrain_features_at_point
        dem_data, dem_transform, dem_crs = load_dem(dem_path)
        terrain_grids = compute_terrain_grid(dem_data, dem_transform)

        terrain_feats = []
        for _, row in dataset.iterrows():
            tf = get_terrain_features_at_point(
                row["centroid_lat"], row["centroid_lon"], terrain_grids, dem_transform
            )
            terrain_feats.append(tf)

        terrain_df = pd.DataFrame(terrain_feats, index=dataset.index)
        for col in terrain_df.columns:
            if col != "terrain_class":
                features[f"terrain_{col}"] = terrain_df[col]
            else:
                # Encode terrain class as numeric
                class_map = {"canyon": 0, "valley": 1, "saddle": 2, "midslope": 3, "open_flat": 4, "ridge": 5}
                features["terrain_class_num"] = terrain_df[col].map(class_map).fillna(3)
                # Also one-hot encode the most important classes
                features["is_open_flat"] = (terrain_df[col] == "open_flat").astype(int)
                features["is_canyon_valley"] = terrain_df[col].isin(["canyon", "valley"]).astype(int)
        print(f"  Terrain features: {[c for c in features.columns if 'terrain' in c or 'is_' in c]}")
    except Exception as e:
        print(f"  WARNING: Terrain features failed: {e}")

    # --- Wind features (perimeter-based) ---
    print("Extracting wind features...")
    try:
        from src.engine.wind import compute_wind_exposure_perimeter
        wind_scores = []
        for _, row in dataset.iterrows():
            w = compute_wind_exposure_perimeter(
                row["centroid_lon"], row["centroid_lat"],
                perimeter, CAMP_FIRE["wind_direction_deg"],
            )
            wind_scores.append(w)
        features["wind_exposure_new"] = wind_scores
        print(f"  Wind exposure range: {min(wind_scores):.3f} - {max(wind_scores):.3f}")
    except Exception as e:
        print(f"  WARNING: Wind features failed: {e}")

    # --- Ember features (zone-based) ---
    print("Extracting ember features...")
    try:
        from src.engine.ember import ember_probability_zones
        ember_scores = []
        for i, (_, row) in enumerate(dataset.iterrows()):
            d = features.loc[row.name, "distance_to_edge_m"] if row.name in features.index else distances[i]
            is_downwind = features.loc[row.name, "wind_exposure_new"] > 0.5 if "wind_exposure_new" in features.columns else True
            e = ember_probability_zones(d, CAMP_FIRE["wind_speed_kmh"], is_downwind=is_downwind)
            ember_scores.append(e)
        features["ember_zones"] = ember_scores
        print(f"  Ember zone range: {min(ember_scores):.3f} - {max(ember_scores):.3f}")
    except Exception as e:
        print(f"  WARNING: Ember features failed: {e}")

    # --- Neighborhood features ---
    print("Extracting neighborhood features (this takes a minute)...")
    try:
        from src.engine.neighborhood import compute_neighborhood_features
        from src.engine.cascade import cascade_risk_score

        # Need parcels inside/near fire perimeter
        perimeter_gdf = gpd.read_file(PROCESSED_DIR / "camp_fire_final.geojson")
        perimeter_proj = perimeter_gdf.to_crs(epsg=32610)
        buffered = perimeter_proj.geometry.union_all().buffer(2000)
        parcels_proj = parcels.to_crs(epsg=32610)
        near_fire = parcels_proj[parcels_proj.geometry.intersects(buffered)].copy()
        near_fire_4326 = parcels.loc[near_fire.index].copy()

        print(f"  Computing neighborhood for {len(near_fire)} parcels near fire...")
        hood_feats = compute_neighborhood_features(near_fire_4326)

        # Cascade risk - build damage_labels_dict keyed by DataFrame index
        gt_temp = pd.read_csv(RAW_DIR / "camp_fire_full_with_addresses.csv")
        gt_temp["apn_normalized"] = gt_temp["APN (parcel)"].apply(normalize_apn)
        destroyed_apns = set(gt_temp[gt_temp["* Damage"] == "Destroyed (>50%)"]["apn_normalized"].dropna().unique())

        # Map: near_fire index -> is_destroyed based on APN
        damage_labels_dict = {}
        for idx, row in near_fire_4326.iterrows():
            apn = row.get("PARCEL_APN", "")
            damage_labels_dict[idx] = 1 if apn in destroyed_apns else 0

        cascade_feats = cascade_risk_score(hood_feats, damage_labels_dict)

        # hood_feats is indexed same as near_fire_4326. Join via APN from near_fire_4326.
        apn_series = near_fire_4326["PARCEL_APN"]
        for col in hood_feats.columns:
            if col in ("centroid_x", "centroid_y"):
                continue
            mapping = dict(zip(apn_series, hood_feats[col]))
            features[col] = dataset["PARCEL_APN"].map(mapping)

        # cascade_feats is indexed same as hood_feats
        for col in cascade_feats.columns:
            mapping = dict(zip(apn_series, cascade_feats[col]))
            features[col] = dataset["PARCEL_APN"].map(mapping)

        print(f"  Neighborhood features: {[c for c in features.columns if 'within' in c or 'cascade' in c or 'spacing' in c or 'cluster' in c]}")
    except Exception as e:
        print(f"  WARNING: Neighborhood features failed: {e}")
        import traceback
        traceback.print_exc()

    return features


def evaluate_all(features, labels, zone_mask=None, zone_name="ALL"):
    """Evaluate individual features and trained models."""
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import roc_auc_score

    if zone_mask is not None:
        features = features[zone_mask].copy()
        labels = labels[zone_mask].copy()

    print(f"\n{'='*70}")
    print(f"EVALUATION: {zone_name} (N={len(labels)}, destroyed={labels.sum()}, rate={labels.mean()*100:.1f}%)")
    print(f"{'='*70}")

    # Drop non-numeric columns
    features = features.select_dtypes(include=[np.number])

    # Individual feature correlations
    print(f"\n--- Individual Feature Correlations ---")
    correlations = []
    for col in sorted(features.columns):
        vals = pd.to_numeric(features[col], errors="coerce").values
        valid = ~(np.isnan(vals) | np.isinf(vals))
        if valid.sum() < 100:
            continue
        try:
            corr_result = stats.spearmanr(vals[valid], labels.values[valid])
            rho = float(np.ravel(corr_result.statistic)[0])
            p = float(np.ravel(corr_result.pvalue)[0])
            correlations.append((col, rho, p))
        except Exception:
            pass

    correlations.sort(key=lambda x: abs(x[1]), reverse=True)
    for col, rho, p in correlations[:15]:
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {col:35s}: r={rho:+.4f} (p={p:.2e}) {sig}")

    # Prepare feature matrix for ML
    numeric_cols = [c for c in features.columns if features[c].dtype in [np.float64, np.int64, float, int]]
    X = features[numeric_cols].fillna(0).replace([np.inf, -np.inf], 0)
    y = labels.values

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    models = {
        "Logistic Regression": LogisticRegression(max_iter=1000, random_state=42),
        "Random Forest": RandomForestClassifier(n_estimators=100, max_depth=10, random_state=42, n_jobs=-1),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=100, max_depth=5, random_state=42),
    }

    print(f"\n--- Model Comparison (test set, N={len(y_test)}) ---")
    print(f"  {'Model':30s} {'AUC-ROC':>8s} {'Spearman':>9s} {'P@10%':>7s} {'P@20%':>7s} {'P@30%':>7s}")
    print(f"  {'-'*30} {'-'*8} {'-'*9} {'-'*7} {'-'*7} {'-'*7}")

    # Baselines
    for name, col in [("Distance only", "distance_score"), ("Cascade K10 frac", "cascade_k10_destroyed_frac")]:
        if col in X_test.columns:
            scores = X_test[col].values
            valid = ~(np.isnan(scores) | np.isinf(scores))
            if valid.sum() > 0 and len(np.unique(scores[valid])) > 1:
                auc = roc_auc_score(y_test[valid], scores[valid])
                corr = float(np.ravel(stats.spearmanr(scores[valid], y_test[valid]).statistic)[0])
                for k in [10, 20, 30]:
                    thresh_idx = int(len(scores) * (1 - k / 100))
                    thresh = np.sort(scores)[thresh_idx]
                    top_k = scores >= thresh
                    pk = y_test[top_k].mean() if top_k.sum() > 0 else 0
                paks = {}
                for k in [10, 20, 30]:
                    thresh_idx = int(len(scores) * (1 - k / 100))
                    thresh = np.sort(scores)[thresh_idx]
                    top_k = scores >= thresh
                    paks[k] = y_test[top_k].mean() if top_k.sum() > 0 else 0
                print(f"  {name:30s} {auc:8.4f} {corr:+9.4f} {paks[10]:7.1%} {paks[20]:7.1%} {paks[30]:7.1%}")

    # Trained models
    best_model = None
    best_auc = 0
    for name, model in models.items():
        try:
            if "Logistic" in name:
                model.fit(X_train_s, y_train)
                proba = model.predict_proba(X_test_s)[:, 1]
            else:
                model.fit(X_train, y_train)
                proba = model.predict_proba(X_test.values)[:, 1]

            auc = roc_auc_score(y_test, proba)
            corr = float(np.ravel(stats.spearmanr(proba, y_test).statistic)[0])

            paks = {}
            for k in [10, 20, 30]:
                thresh_idx = int(len(proba) * (1 - k / 100))
                thresh = np.sort(proba)[thresh_idx]
                top_k = proba >= thresh
                paks[k] = y_test[top_k].mean() if top_k.sum() > 0 else 0

            print(f"  {name:30s} {auc:8.4f} {corr:+9.4f} {paks[10]:7.1%} {paks[20]:7.1%} {paks[30]:7.1%}")

            if auc > best_auc:
                best_auc = auc
                best_model = (name, model)
        except Exception as e:
            print(f"  {name:30s} FAILED: {e}")

    # Feature importance from best tree model
    if best_model:
        name, model = best_model
        if hasattr(model, "feature_importances_"):
            print(f"\n--- Feature Importance ({name}) ---")
            importances = sorted(
                zip(numeric_cols, model.feature_importances_),
                key=lambda x: x[1], reverse=True,
            )
            for feat, imp in importances[:12]:
                if imp > 0.001:
                    print(f"  {feat:35s}: {imp:.4f}")


def main():
    dataset, parcels = prepare_dataset()

    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)
    dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"

    features = extract_all_features(dataset, parcels, perimeter, dem_path)

    labels = dataset["is_destroyed"].reset_index(drop=True)
    features = features.reset_index(drop=True)

    # Filter to inside perimeter
    inside_mask = features["distance_to_edge_m"] < 0
    evaluate_all(features, labels, inside_mask, "ALL INSIDE PERIMETER")

    # Edge zone
    edge_mask = (features["distance_to_edge_m"] > -1000) & (features["distance_to_edge_m"] < 500)
    evaluate_all(features, labels, edge_mask, "EDGE ZONE (-1km to +500m)")


if __name__ == "__main__":
    main()
