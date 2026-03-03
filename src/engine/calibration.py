"""
Layer 4: Post-event calibration loop.

Compares predictions to actual outcomes and adjusts feature weights.
"""

import numpy as np
import pandas as pd


def calibrate_after_event(predictions_df: pd.DataFrame, score_col: str = "physics_score", label_col: str = "is_destroyed") -> dict:
    """
    Post-event calibration: compare predictions to actual damage.

    Args:
        predictions_df: DataFrame with predictions and actual outcomes
        score_col: Column name for predicted score
        label_col: Column name for actual outcome

    Returns:
        Calibration report dict.
    """
    scores = predictions_df[score_col].values
    labels = predictions_df[label_col].values

    # Score bucket analysis
    buckets = [(0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0)]
    bucket_stats = []

    print("\nCalibration Report:")
    print("-" * 60)
    print(f"{'Score Range':>15} {'Count':>8} {'Destruction %':>15} {'Expected':>10}")
    print("-" * 60)

    for low, high in buckets:
        mask = (scores >= low) & (scores < high)
        count = mask.sum()
        if count > 0:
            actual_rate = labels[mask].mean()
            expected_midpoint = (low + high) / 2
            print(f"{low:.1f} - {high:.1f}      {count:8d} {actual_rate:14.1%} {expected_midpoint:9.1%}")
            bucket_stats.append({
                "range": f"{low:.1f}-{high:.1f}",
                "count": int(count),
                "actual_rate": float(actual_rate),
                "expected": float(expected_midpoint),
            })

    # Overall accuracy
    threshold = 0.5
    predicted_destroyed = scores >= threshold
    accuracy = (predicted_destroyed == labels).mean()

    from sklearn.metrics import precision_score, recall_score, f1_score
    precision = precision_score(labels, predicted_destroyed, zero_division=0)
    recall = recall_score(labels, predicted_destroyed, zero_division=0)
    f1 = f1_score(labels, predicted_destroyed, zero_division=0)

    print(f"\nAt threshold {threshold}:")
    print(f"  Accuracy:  {accuracy:.1%}")
    print(f"  Precision: {precision:.1%}")
    print(f"  Recall:    {recall:.1%}")
    print(f"  F1 Score:  {f1:.1%}")

    return {
        "bucket_stats": bucket_stats,
        "threshold": threshold,
        "accuracy": float(accuracy),
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
    }
