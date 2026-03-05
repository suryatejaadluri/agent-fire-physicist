"""
Pattern Learning Layer for GeoAI Triage Engine.

Learns optimal feature weights from ground-truth damage data instead of
relying on hardcoded physics weights. Uses parcel-level APN matching to
join GT damage records to parcel centroids, extracts physics features
via the existing scorer, then trains logistic regression and random forest
models to discover what actually predicts destruction.

Key insight: the current hardcoded weights (Spearman 0.083) perform WORSE
than distance alone (0.277). This module finds the performance ceiling
with optimal weights.
"""

import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from src.config import (
    RAW_DIR, EXTERNAL_DIR, PROCESSED_DIR, CAMP_FIRE, DAMAGE_LABELS,
)
from src.engine.scorer import score_buildings
from src.spatial.analysis import load_fire_perimeter
from src.validation.parcel_matching import normalize_apn
from src.validation.metrics import precision_at_k


# ------------------------------------------------------------------ #
#  Feature columns produced by the physics engine
# ------------------------------------------------------------------ #
FEATURE_COLS = [
    "distance_to_edge_m",
    "distance_from_origin_m",
    "distance_score",
    "wind_exposure",
    "radiant_heat_kw",
    "heat_score",
    "ember_probability",
    "spread_rate_m_min",
    "slope_score",
    "physics_score",
]


# ------------------------------------------------------------------ #
#  1. Prepare parcel dataset
# ------------------------------------------------------------------ #
def prepare_parcel_dataset(
    gt_path: Path = None,
    parcels_path: Path = None,
    perimeter_path: Path = None,
) -> pd.DataFrame:
    """
    Load ground-truth CSV + parcel geometries, join by APN, and return
    one row per parcel with centroid lat/lon and binary is_destroyed label.

    Returns DataFrame with columns: apn, lat, lon, is_destroyed
    """
    gt_path = gt_path or RAW_DIR / "camp_fire_full_with_addresses.csv"
    parcels_path = parcels_path or EXTERNAL_DIR / "butte_county_parcels.geojson"
    perimeter_path = perimeter_path or PROCESSED_DIR / "camp_fire_final.geojson"

    # --- Ground truth ---
    print("Loading ground truth...")
    gt = pd.read_csv(gt_path)
    gt["apn_norm"] = gt["APN (parcel)"].apply(normalize_apn)
    gt["is_destroyed"] = (gt["* Damage"] == "Destroyed (>50%)").astype(int)

    # Deduplicate: one row per APN, keep worst damage
    damage_rank = gt["* Damage"].map(DAMAGE_LABELS).fillna(0)
    gt["damage_rank"] = damage_rank
    gt_dedup = (
        gt.sort_values("damage_rank", ascending=False)
        .drop_duplicates(subset="apn_norm", keep="first")
    )
    print(f"  GT records: {len(gt)}, unique APNs: {len(gt_dedup)}")

    # --- Parcels ---
    print("Loading parcels...")
    parcels = gpd.read_file(parcels_path)
    print(f"  Parcels loaded: {len(parcels)}")

    # Compute centroids in EPSG:4326
    # Parcels may already be in 4326 from the service; reproject if needed
    if parcels.crs and parcels.crs.to_epsg() != 4326:
        parcels = parcels.to_crs(epsg=4326)

    parcels["centroid"] = parcels.geometry.centroid
    parcels["lon"] = parcels["centroid"].x
    parcels["lat"] = parcels["centroid"].y

    # --- Join ---
    print("Joining GT to parcels by APN...")
    merged = gt_dedup.merge(
        parcels[["PARCEL_APN", "lat", "lon"]],
        left_on="apn_norm",
        right_on="PARCEL_APN",
        how="inner",
    )
    print(f"  Matched parcels: {len(merged)}")
    print(f"  Destroyed: {merged['is_destroyed'].sum()}, "
          f"Survived: {(~merged['is_destroyed'].astype(bool)).sum()}")

    # Filter to parcels inside or near perimeter
    perimeter = load_fire_perimeter(perimeter_path)
    from shapely.geometry import Point
    inside_mask = merged.apply(
        lambda r: perimeter.contains(Point(r["lon"], r["lat"])), axis=1
    )
    # Keep parcels inside perimeter (the vast majority)
    inside = merged[inside_mask].copy()
    print(f"  Inside perimeter: {len(inside)}")
    print(f"  Destroyed inside: {inside['is_destroyed'].sum()}, "
          f"Survived inside: {(~inside['is_destroyed'].astype(bool)).sum()}")

    dataset = inside[["apn_norm", "lat", "lon", "is_destroyed"]].rename(
        columns={"apn_norm": "apn"}
    ).reset_index(drop=True)
    return dataset


# ------------------------------------------------------------------ #
#  2. Extract features using existing physics engine
# ------------------------------------------------------------------ #
def extract_features(
    dataset_df: pd.DataFrame,
    perimeter_path: Path = None,
    dem_path: Path = None,
) -> pd.DataFrame:
    """
    For each parcel centroid, call score_buildings to get all physics features.

    Returns a DataFrame aligned with dataset_df containing FEATURE_COLS.
    """
    perimeter_path = perimeter_path or PROCESSED_DIR / "camp_fire_final.geojson"
    dem_path = dem_path or EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
    perimeter = load_fire_perimeter(perimeter_path)

    buildings_df = dataset_df[["lat", "lon"]].copy()

    print(f"\nExtracting features for {len(buildings_df)} parcels...")
    print("  (This uses the full physics engine and may take 5-10 minutes)")
    t0 = time.time()

    scored = score_buildings(
        buildings_df,
        fire_perimeter=perimeter,
        dem_path=Path(dem_path),
    )

    elapsed = time.time() - t0
    print(f"  Feature extraction complete in {elapsed:.0f}s")

    return scored[FEATURE_COLS].copy()


# ------------------------------------------------------------------ #
#  3. Learn weights
# ------------------------------------------------------------------ #
def learn_weights(
    features_df: pd.DataFrame,
    labels: np.ndarray,
    test_size: float = 0.30,
    random_state: int = 42,
) -> dict:
    """
    Train models to learn optimal weights from data.

    Returns dict with:
      - logistic: (model, scaler, coefficients dict)
      - rf: (model, feature importances dict)
      - correlations: per-feature Spearman correlation with label
      - split: (X_train, X_test, y_train, y_test) for downstream eval
    """
    X = features_df.values
    y = np.asarray(labels).ravel()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y
    )
    print(f"\nTrain/test split: {len(X_train)} / {len(X_test)}  "
          f"(destroyed: {y_train.sum()}/{y_test.sum()})")

    cols = list(features_df.columns)

    # --- (a) Logistic Regression ---
    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    lr = LogisticRegression(max_iter=1000, C=1.0, random_state=random_state)
    lr.fit(X_train_s, y_train)

    lr_coefs = dict(zip(cols, lr.coef_[0]))
    print("\nLogistic Regression coefficients (standardized):")
    for feat, coef in sorted(lr_coefs.items(), key=lambda x: abs(x[1]), reverse=True):
        print(f"  {feat:30s}: {coef:+.4f}")

    # --- (b) Random Forest ---
    rf = RandomForestClassifier(
        n_estimators=200, max_depth=8, min_samples_leaf=20,
        random_state=random_state, n_jobs=-1,
    )
    rf.fit(X_train, y_train)

    rf_importances = dict(zip(cols, rf.feature_importances_))
    print("\nRandom Forest feature importances:")
    for feat, imp in sorted(rf_importances.items(), key=lambda x: x[1], reverse=True):
        print(f"  {feat:30s}: {imp:.4f}")

    # --- (c) Correlations ---
    print("\nSpearman correlations with is_destroyed:")
    correlations = {}
    for i, col in enumerate(cols):
        r, p = stats.spearmanr(X_train[:, i], y_train)
        correlations[col] = float(r)
        print(f"  {col:30s}: {r:+.4f}  (p={p:.2e})")

    return {
        "logistic": {"model": lr, "scaler": scaler, "coefficients": lr_coefs},
        "rf": {"model": rf, "importances": rf_importances},
        "correlations": correlations,
        "split": (X_train, X_test, y_train, y_test),
        "feature_cols": cols,
    }


# ------------------------------------------------------------------ #
#  4. Evaluate models
# ------------------------------------------------------------------ #
def evaluate_models(
    features_df: pd.DataFrame,
    labels: np.ndarray,
    models_dict: dict,
    dataset_label: str = "Full dataset",
) -> dict:
    """
    Evaluate multiple scoring approaches on a given dataset.

    models_dict maps model_name -> score_array (one score per sample).

    Returns dict of model_name -> metrics.
    """
    y = np.asarray(labels).ravel()
    results = {}

    print(f"\n{'='*70}")
    print(f"  EVALUATION: {dataset_label}")
    print(f"  N={len(y)}, Destroyed={y.sum()}, Base rate={y.mean():.1%}")
    print(f"{'='*70}")

    for name, scores in models_dict.items():
        scores = np.asarray(scores).ravel()
        assert len(scores) == len(y), f"{name}: len mismatch {len(scores)} vs {len(y)}"

        # AUC-ROC
        try:
            auc = roc_auc_score(y, scores)
        except ValueError:
            auc = float("nan")

        # Spearman
        sp, sp_p = stats.spearmanr(scores, y)
        sp = float(np.ravel(sp)[0]) if hasattr(sp, '__len__') else float(sp)

        # Precision@K
        pak = precision_at_k(scores, y, k_percentages=[10, 20, 30, 50])

        print(f"\n  --- {name} ---")
        print(f"  AUC-ROC:  {auc:.4f}")
        print(f"  Spearman: {sp:+.4f}")
        for k, v in pak.items():
            print(f"  P@{k:2d}%:    {v['precision']:.1%}  ({v['destroyed']}/{v['count']})")

        results[name] = {
            "auc_roc": auc,
            "spearman": sp,
            "precision_at_k": pak,
        }

    return results
