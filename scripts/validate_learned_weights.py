#!/usr/bin/env python3
"""
Validate learned weights vs hardcoded physics weights.

Compares on TEST SET:
  a) Current hardcoded physics_score
  b) Distance-only (distance_to_edge_m)
  c) Logistic regression (learned)
  d) Random forest (learned)
  e) Best single feature

Reports for:
  1. ALL parcels inside perimeter
  2. EDGE ZONE only (distance_to_edge between -1000m and +500m)
"""

import sys
from pathlib import Path

# Ensure project root is on path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

import numpy as np

from src.engine.pattern_learner import (
    prepare_parcel_dataset,
    extract_features,
    learn_weights,
    evaluate_models,
    FEATURE_COLS,
)


def main():
    print("=" * 70)
    print("  PATTERN LEARNING LAYER — Weight Validation")
    print("=" * 70)

    # ---- 1. Prepare dataset ----
    print("\n[1/4] Preparing parcel dataset...")
    dataset = prepare_parcel_dataset()
    print(f"  Dataset shape: {dataset.shape}")

    # ---- 2. Extract features ----
    print("\n[2/4] Extracting physics features...")
    features = extract_features(dataset)
    labels = dataset["is_destroyed"].values

    # Sanity check
    print(f"\n  Feature matrix: {features.shape}")
    print(f"  Labels: {len(labels)} (destroyed={labels.sum()}, "
          f"survived={(labels == 0).sum()}, base rate={labels.mean():.1%})")

    # ---- 3. Learn weights ----
    print("\n[3/4] Training models...")
    result = learn_weights(features, labels)

    X_train, X_test, y_train, y_test = result["split"]
    cols = result["feature_cols"]
    lr_model = result["logistic"]["model"]
    lr_scaler = result["logistic"]["scaler"]
    rf_model = result["rf"]["model"]
    correlations = result["correlations"]

    # ---- 4. Evaluate on TEST SET ----
    print("\n[4/4] Evaluating on TEST SET...")

    # Build test features DataFrame for convenience
    import pandas as pd
    test_features = pd.DataFrame(X_test, columns=cols)

    # Find best single feature by absolute correlation
    best_feat = max(correlations, key=lambda k: abs(correlations[k]))
    best_feat_idx = cols.index(best_feat)
    print(f"\n  Best single feature by |correlation|: {best_feat} "
          f"(r={correlations[best_feat]:+.4f})")

    # Build score arrays for each model
    dist_edge_idx = cols.index("distance_to_edge_m")
    physics_idx = cols.index("physics_score")

    models_test = {
        "Hardcoded physics_score": X_test[:, physics_idx],
        "Distance-only (dist_to_edge)": -X_test[:, dist_edge_idx],  # negate: more negative = inside = higher risk
        f"Best single: {best_feat}": (
            -X_test[:, best_feat_idx]
            if correlations[best_feat] < 0
            else X_test[:, best_feat_idx]
        ),
        "Logistic Regression": lr_model.predict_proba(lr_scaler.transform(X_test))[:, 1],
        "Random Forest": rf_model.predict_proba(X_test)[:, 1],
    }

    # ---- Evaluate: ALL PARCELS inside perimeter ----
    all_results = evaluate_models(
        test_features, y_test, models_test,
        dataset_label="ALL PARCELS (inside perimeter)"
    )

    # ---- Evaluate: EDGE ZONE ----
    edge_mask = (X_test[:, dist_edge_idx] >= -1000) & (X_test[:, dist_edge_idx] <= 500)
    if edge_mask.sum() > 0:
        edge_test = test_features[edge_mask]
        edge_y = y_test[edge_mask]
        edge_models = {k: v[edge_mask] for k, v in models_test.items()}
        edge_results = evaluate_models(
            edge_test, edge_y, edge_models,
            dataset_label="EDGE ZONE (-1000m to +500m)"
        )
    else:
        print("\n  WARNING: No parcels in edge zone!")
        edge_results = {}

    # ---- Summary table ----
    print("\n")
    print("=" * 70)
    print("  SUMMARY TABLE — TEST SET")
    print("=" * 70)
    print(f"\n{'Model':<35s} {'AUC':>7s} {'Spearman':>9s} {'P@10%':>7s} {'P@20%':>7s} {'P@30%':>7s}")
    print("-" * 70)
    for name, m in all_results.items():
        pak = m["precision_at_k"]
        print(f"  {name:<33s} {m['auc_roc']:7.4f} {m['spearman']:+8.4f} "
              f"{pak[10]['precision']:6.1%} {pak[20]['precision']:6.1%} {pak[30]['precision']:6.1%}")

    if edge_results:
        print(f"\n{'Model':<35s} {'AUC':>7s} {'Spearman':>9s} {'P@10%':>7s} {'P@20%':>7s} {'P@30%':>7s}")
        print(f"  (EDGE ZONE: dist_to_edge in [-1000, +500])")
        print("-" * 70)
        for name, m in edge_results.items():
            pak = m["precision_at_k"]
            print(f"  {name:<33s} {m['auc_roc']:7.4f} {m['spearman']:+8.4f} "
                  f"{pak[10]['precision']:6.1%} {pak[20]['precision']:6.1%} {pak[30]['precision']:6.1%}")

    # ---- Feature importance summary ----
    print("\n")
    print("=" * 70)
    print("  FEATURE IMPORTANCE COMPARISON")
    print("=" * 70)
    print(f"\n{'Feature':<30s} {'LR Coef':>9s} {'RF Import':>10s} {'Spearman':>9s}")
    print("-" * 60)
    lr_coefs = result["logistic"]["coefficients"]
    rf_imps = result["rf"]["importances"]
    for feat in sorted(cols, key=lambda f: abs(lr_coefs[f]), reverse=True):
        print(f"  {feat:<28s} {lr_coefs[feat]:+9.4f} {rf_imps[feat]:10.4f} {correlations[feat]:+9.4f}")

    print("\n" + "=" * 70)
    print("  CONCLUSION")
    print("=" * 70)

    # Find best model
    best_model = max(all_results, key=lambda k: all_results[k]["auc_roc"])
    best_auc = all_results[best_model]["auc_roc"]
    hardcoded_auc = all_results["Hardcoded physics_score"]["auc_roc"]
    dist_auc = all_results["Distance-only (dist_to_edge)"]["auc_roc"]

    print(f"\n  Hardcoded physics AUC:   {hardcoded_auc:.4f}")
    print(f"  Distance-only AUC:       {dist_auc:.4f}")
    print(f"  Best learned model AUC:  {best_auc:.4f} ({best_model})")
    print(f"  Improvement over hardcoded: {(best_auc - hardcoded_auc):.4f} "
          f"({(best_auc - hardcoded_auc) / max(hardcoded_auc, 0.001) * 100:+.1f}%)")
    print(f"  Improvement over distance:  {(best_auc - dist_auc):.4f} "
          f"({(best_auc - dist_auc) / max(dist_auc, 0.001) * 100:+.1f}%)")


if __name__ == "__main__":
    main()
