"""
Validation metrics: precision, recall, AUC, lift analysis.
"""

import numpy as np
from scipy import stats


def calculate_precision_recall(matched_df, score_col: str = "physics_score") -> dict:
    """
    Calculate precision and recall metrics.

    Args:
        matched_df: DataFrame with gt_matched, gt_is_destroyed, and score columns
        score_col: Column name for the predicted score

    Returns:
        Dict with all metrics.
    """
    matched = matched_df[matched_df["gt_matched"]]

    if len(matched) == 0:
        return {"error": "No matched predictions"}

    n_matched = len(matched)
    n_damaged = matched["gt_is_destroyed"].sum()
    n_any_damage = (matched["gt_damage"] != "No Damage").sum()

    precision_destroyed = n_damaged / n_matched if n_matched else 0
    precision_any = n_any_damage / n_matched if n_matched else 0

    return {
        "n_predictions": len(matched_df),
        "n_matched": n_matched,
        "match_rate": n_matched / len(matched_df),
        "precision_destroyed": precision_destroyed,
        "precision_any_damage": precision_any,
    }


def precision_at_k(scores: np.ndarray, labels: np.ndarray, k_percentages: list = None) -> dict:
    """
    Calculate precision at exactly the top K% of predictions.

    Ties are handled conservatively (pessimistically): when several predictions
    share the boundary score, survivors (label 0) are ranked ahead of destroyed
    (label 1), so a tie fills the top-K with survivors first. This yields the
    LOWEST precision consistent with the scores and never inflates the metric.

    The previous implementation used a ``scores >= threshold`` mask, which
    admitted *every* prediction tied at the boundary -- with this scorer's heavy
    plateaus that let "top 10%" silently contain far more than 10% of parcels
    and overstated precision. Here ``count`` is always exactly round(n * k%).

    Args:
        scores: Predicted scores (higher = more damage expected)
        labels: Binary labels (1 = destroyed)
        k_percentages: List of K values (default: [10, 20, 30, 50])

    Returns:
        Dict of k -> {precision, count, destroyed}.
    """
    if k_percentages is None:
        k_percentages = [10, 20, 30, 50]

    scores = np.asarray(scores, dtype=float).ravel()
    labels = np.asarray(labels, dtype=float).ravel()
    n = len(scores)

    # Rank by descending score; break ties by ascending label so survivors
    # (0) are taken into the top-K before destroyed (1) -- the pessimistic
    # ordering. np.lexsort's last key is primary, so negate scores for descend.
    order = np.lexsort((labels, -scores))

    results = {}
    for k in k_percentages:
        k_count = int(round(n * k / 100.0))
        if k_count <= 0:
            results[k] = {"precision": 0.0, "count": 0, "destroyed": 0}
            continue
        top_k = order[:k_count]
        top_k_destroyed = int(labels[top_k].sum())
        results[k] = {
            "precision": float(top_k_destroyed / k_count),
            "count": int(k_count),
            "destroyed": top_k_destroyed,
        }

    return results


def evaluate_model(scores: np.ndarray, labels: np.ndarray, model_name: str = "Model") -> dict:
    """
    Full model evaluation with statistics.

    Returns dict with all metrics.
    """
    destroyed_scores = scores[labels == 1]
    survived_scores = scores[labels == 0]

    print(f"\n{'='*60}")
    print(f"MODEL: {model_name}")
    print(f"{'='*60}")
    print(f"Total: {len(scores)}, Destroyed: {len(destroyed_scores)}, Survived: {len(survived_scores)}")

    score_sep = np.mean(destroyed_scores) - np.mean(survived_scores)
    print("\nScore distribution:")
    print(f"  Destroyed: mean={np.mean(destroyed_scores):.3f}, std={np.std(destroyed_scores):.3f}")
    print(f"  Survived:  mean={np.mean(survived_scores):.3f}, std={np.std(survived_scores):.3f}")
    print(f"  Separation: {score_sep:.3f}")

    t_result = stats.ttest_ind(destroyed_scores, survived_scores)
    t_stat = float(np.ravel(t_result.statistic)[0])
    p_value = float(np.ravel(t_result.pvalue)[0])
    print(f"  T-test p-value: {p_value:.2e}")

    corr_result = stats.spearmanr(scores, labels)
    corr = float(np.ravel(corr_result.statistic)[0])
    corr_p = float(np.ravel(corr_result.pvalue)[0])
    print(f"  Spearman correlation: {corr:.3f} (p={corr_p:.2e})")

    pak = precision_at_k(scores, labels)
    print("\nPrecision at top K%:")
    for k, v in pak.items():
        print(f"  Top {k}%: {v['precision']:.1%} ({v['destroyed']}/{v['count']})")

    return {
        "model": model_name,
        "score_separation": float(score_sep),
        "t_stat": float(t_stat),
        "p_value": float(p_value),
        "spearman_corr": float(corr),
        "precision_at_k": pak,
    }
