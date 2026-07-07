"""Deterministic scoring math for the frozen benchmarks. Evaluation-only.

Moved verbatim from scripts/validate_reconstruction.py (compute_auc,
compute_metrics, compute_edge_metrics, distance_baseline), the wrc-enrichment
experiment (EDGE_MIN_M/EDGE_MAX_M, fast_auc, bootstrap_zone, percentile_ci)
and the model-validation-receipts audit (_spearman), per ADR-001 decision 4:
anything two experiments need is spine. No function here fits or trains
anything; the benchmark gate's src/** no-fit scan covers this module.
"""

from __future__ import annotations

import logging

import numpy as np

from src.validation.metrics import evaluate_model, precision_at_k

logger = logging.getLogger(__name__)

# Frozen edge zone shared by every receipt: -1000 m (inside the perimeter) to
# +500 m (outside). Must stay in lockstep with compute_edge_metrics below.
EDGE_MIN_M = -1000.0
EDGE_MAX_M = 500.0


def compute_auc(scores, labels):
    """Compute AUC-ROC. Returns None if sklearn unavailable."""
    try:
        from sklearn.metrics import roc_auc_score
        return float(roc_auc_score(labels, scores))
    except ImportError:
        logger.warning("sklearn not installed -- skipping AUC computation")
        return None
    except ValueError as e:
        logger.warning(f"AUC computation failed: {e}")
        return None


def compute_metrics(scores, labels, name="Model"):
    """Compute full metrics suite for a score array."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)

    # Filter NaN
    mask = ~(np.isnan(scores) | np.isnan(labels))
    scores = scores[mask]
    labels = labels[mask]

    if len(scores) == 0:
        return {"name": name, "auc": None, "spearman": None, "p10": None}

    auc = compute_auc(scores, labels)

    eval_result = evaluate_model(scores, labels, model_name=name)
    spearman = eval_result["spearman_corr"]

    pak = precision_at_k(scores, labels, k_percentages=[10])
    p10 = pak[10]["precision"] if 10 in pak else None

    return {
        "name": name,
        "auc": auc,
        "spearman": spearman,
        "p_value": eval_result["p_value"],
        "p10": p10,
        "eval_detail": eval_result,
    }


def compute_edge_metrics(df, score_col, label_col="is_destroyed"):
    """Compute metrics for edge zone parcels (-1000m to +500m from perimeter)."""
    edge = df[
        (df["distance_to_edge_m"] >= -1000) & (df["distance_to_edge_m"] <= 500)
    ]
    if len(edge) == 0:
        return {"auc": None, "spearman": None, "p10": None, "n": 0}

    scores = edge[score_col].values
    labels = edge[label_col].values.astype(float)

    mask = ~(np.isnan(scores) | np.isnan(labels))
    scores = scores[mask]
    labels = labels[mask]

    if len(scores) == 0 or labels.sum() == 0 or labels.sum() == len(labels):
        return {"auc": None, "spearman": None, "p10": None, "n": len(scores)}

    auc = compute_auc(scores, labels)

    from scipy import stats
    corr_result = stats.spearmanr(scores, labels)
    spearman = float(np.ravel(corr_result.statistic)[0])

    pak = precision_at_k(scores, labels, k_percentages=[10])
    p10 = pak[10]["precision"] if 10 in pak else None

    return {"auc": auc, "spearman": spearman, "p10": p10, "n": len(scores)}


def distance_baseline(result_df):
    """Distance-only baseline: closer to edge = higher risk."""
    # Invert distance: parcels inside (negative distance) get highest score
    # Normalize to [0, 1]
    dist = result_df["distance_to_edge_m"].values
    # Inside perimeter: negative distance -> high risk
    # Further outside -> lower risk
    max_dist = np.abs(dist).max()
    if max_dist == 0:
        return np.zeros(len(dist))
    scores = 1.0 - (dist / max_dist + 1.0) / 2.0
    return np.clip(scores, 0, 1)


def fast_auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Tie-aware Mann-Whitney AUC. Must agree with compute_auc (tested)."""
    from scipy.stats import rankdata

    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=float)
    n_pos = int(labels.sum())
    n_neg = int(len(labels) - n_pos)
    if n_pos == 0 or n_neg == 0:
        raise ValueError("fast_auc needs both classes present")
    ranks = rankdata(scores)
    pos_rank_sum = float(ranks[labels == 1].sum())
    return (pos_rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def bootstrap_zone(
    labels: np.ndarray,
    scorer_values: dict[str, np.ndarray],
    *,
    draws: int,
    seed: int,
) -> dict[str, np.ndarray]:
    """Paired bootstrap: one resample per draw, shared across all scorers."""
    rng = np.random.default_rng(seed)
    n = len(labels)
    names = list(scorer_values)
    out = {name: np.full(draws, np.nan) for name in names}
    for b in range(draws):
        idx = rng.integers(0, n, size=n)
        drawn_labels = labels[idx]
        if drawn_labels.sum() == 0 or drawn_labels.sum() == len(drawn_labels):
            continue
        for name in names:
            out[name][b] = fast_auc(scorer_values[name][idx], drawn_labels)
    return out


def percentile_ci(samples: np.ndarray) -> list[float] | None:
    valid = samples[~np.isnan(samples)]
    if len(valid) == 0:
        return None
    return [float(np.percentile(valid, 2.5)), float(np.percentile(valid, 97.5))]


def _spearman(a: np.ndarray, b: np.ndarray) -> float | None:
    from scipy import stats

    if len(a) < 3:
        return None
    result = stats.spearmanr(a, b)
    value = float(np.ravel(result.statistic)[0])
    return None if np.isnan(value) else value
