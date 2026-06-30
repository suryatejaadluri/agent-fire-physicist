"""
Layer 2: Feature extraction and pattern learning.

Extracts features from multiple data sources and calibrates weights
using ground truth data.
"""

import numpy as np
import pandas as pd
from scipy import stats


FEATURE_DESCRIPTIONS = {
    "distance_to_edge_m": "signed distance to fire perimeter edge",
    "distance_from_origin_m": "distance from fire ignition point",
    "wind_exposure": "downwind alignment score (0-1)",
    "ember_probability": "ember transport probability at location",
    "radiant_heat_kw": "estimated radiant heat flux",
    "spread_rate_m_min": "estimated fire spread rate",
    "elevation_m": "elevation above sea level",
    "slope_degrees": "terrain slope",
    "aspect_degrees": "terrain aspect (compass direction)",
    "vulnerability_score": "building feature vulnerability (0-6)",
}


def extract_features(buildings_df: pd.DataFrame, physics_results: list[dict]) -> pd.DataFrame:
    """
    Combine building data with physics results into a feature DataFrame.

    Args:
        buildings_df: DataFrame with building info (lat, lon, vulnerability_score, etc.)
        physics_results: List of dicts from physics.calculate_exposure()

    Returns:
        DataFrame with all features.
    """
    physics_df = pd.DataFrame(physics_results)
    features = pd.concat([buildings_df.reset_index(drop=True), physics_df], axis=1)
    return features


def normalize_features(features_df: pd.DataFrame, feature_cols: list[str]) -> pd.DataFrame:
    """Normalize feature columns to 0-1 range."""
    normalized = features_df.copy()
    for col in feature_cols:
        if col in normalized.columns:
            col_min = normalized[col].min()
            col_max = normalized[col].max()
            if col_max > col_min:
                normalized[f"{col}_norm"] = (normalized[col] - col_min) / (col_max - col_min)
            else:
                normalized[f"{col}_norm"] = 0.0
    return normalized


def calibrate_weights(features_df: pd.DataFrame, label_col: str = "is_destroyed") -> dict:
    """
    Use logistic regression to find optimal feature weights.

    Args:
        features_df: DataFrame with features and labels
        label_col: Column name for binary outcome

    Returns:
        Dict of feature_name -> calibrated weight.
    """
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler

    feature_cols = [
        "distance_score", "ember_probability", "wind_exposure",
        "slope_score", "heat_score", "vulnerability_score",
    ]

    available = [c for c in feature_cols if c in features_df.columns]
    X = features_df[available].fillna(0).values
    y = features_df[label_col].values

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = LogisticRegression(max_iter=1000)
    model.fit(X_scaled, y)

    # Convert coefficients to weights (normalized)
    coefs = np.abs(model.coef_[0])
    weights = coefs / coefs.sum()

    result = dict(zip(available, weights))
    print("Calibrated weights:")
    for name, weight in sorted(result.items(), key=lambda x: -x[1]):
        print(f"  {name}: {weight:.3f}")

    return result


def evaluate_feature_importance(features_df: pd.DataFrame, label_col: str = "is_destroyed"):
    """Print feature importance analysis using correlation and t-tests."""
    feature_cols = [c for c in features_df.columns if c.endswith("_score") or c in [
        "distance_to_edge_m", "wind_exposure", "ember_probability",
        "radiant_heat_kw", "spread_rate_m_min", "vulnerability_score",
    ]]

    destroyed = features_df[features_df[label_col].eq(True)]
    survived = features_df[features_df[label_col].eq(False)]

    print(f"\nFeature importance ({len(destroyed)} destroyed, {len(survived)} survived):")
    print("-" * 70)

    for col in feature_cols:
        if col not in features_df.columns:
            continue
        d_vals = destroyed[col].dropna()
        s_vals = survived[col].dropna()
        if len(d_vals) == 0 or len(s_vals) == 0:
            continue

        t_stat, p_val = stats.ttest_ind(d_vals, s_vals)
        corr, _ = stats.spearmanr(features_df[col].fillna(0), features_df[label_col])

        sig = "***" if p_val < 0.001 else "**" if p_val < 0.01 else "*" if p_val < 0.05 else ""
        print(f"  {col:30s} corr={corr:+.3f}  sep={d_vals.mean() - s_vals.mean():+.3f}  p={p_val:.2e} {sig}")
