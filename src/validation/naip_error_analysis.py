"""Error analysis helpers for the 150-building NAIP fusion run."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Iterable

import pandas as pd


CUE_COLUMNS = [
    "vision_defensible_space_risk",
    "vision_vegetation_proximity_risk",
    "vision_overhanging_canopy_risk",
    "vision_structure_separation_risk",
    "vision_access_difficulty_risk",
    "vision_roof_complexity_risk",
]


def load_predictions(path: str | Path) -> pd.DataFrame:
    """Load Step 7 predictions and add common analysis columns."""
    df = pd.read_csv(path)
    for column in [
        "ground_truth",
        "baseline_predicted_destroyed",
        "fused_predicted_destroyed",
    ]:
        df[column] = df[column].astype(bool)
    df["score_shift"] = df["fused_risk_score"] - df["physics_score"]
    df["baseline_error_type"] = _error_type(
        df["ground_truth"], df["baseline_predicted_destroyed"]
    )
    df["fused_error_type"] = _error_type(
        df["ground_truth"], df["fused_predicted_destroyed"]
    )
    df["baseline_rank"] = df["physics_score"].rank(
        method="average", ascending=False
    )
    df["fused_rank"] = df["fused_risk_score"].rank(
        method="average", ascending=False
    )
    df["rank_change"] = df["baseline_rank"] - df["fused_rank"]
    return df


def confusion_counts(df: pd.DataFrame, pred_col: str) -> dict[str, int]:
    """Return TP/FP/TN/FN counts for a boolean prediction column."""
    truth = df["ground_truth"].astype(bool)
    pred = df[pred_col].astype(bool)
    return {
        "tp": int((truth & pred).sum()),
        "fp": int((~truth & pred).sum()),
        "tn": int((~truth & ~pred).sum()),
        "fn": int((truth & ~pred).sum()),
    }


def threshold_movement(df: pd.DataFrame) -> dict[str, object]:
    """Describe buildings whose 0.50 threshold class changed after fusion."""
    base = df["baseline_predicted_destroyed"].astype(bool)
    fused = df["fused_predicted_destroyed"].astype(bool)
    truth = df["ground_truth"].astype(bool)
    crossed_up = df.loc[~base & fused, "building_id"].tolist()
    crossed_down = df.loc[base & ~fused, "building_id"].tolist()
    return {
        "crossed_up": crossed_up,
        "crossed_down": crossed_down,
        "destroyed_crossed_up": df.loc[~base & fused & truth, "building_id"].tolist(),
        "survived_crossed_up": df.loc[~base & fused & ~truth, "building_id"].tolist(),
        "destroyed_crossed_down": df.loc[base & ~fused & truth, "building_id"].tolist(),
        "survived_crossed_down": df.loc[base & ~fused & ~truth, "building_id"].tolist(),
    }


def pairwise_ranking_stats(df: pd.DataFrame, score_col: str) -> dict[str, int | float]:
    """Compute destroyed-vs-survived pairwise ranking counts behind AUC."""
    destroyed = df.loc[df["ground_truth"], [score_col]]
    survived = df.loc[~df["ground_truth"], [score_col]]
    wins = ties = losses = 0
    for d_score in destroyed[score_col]:
        wins += int((d_score > survived[score_col]).sum())
        ties += int((d_score == survived[score_col]).sum())
        losses += int((d_score < survived[score_col]).sum())
    total = len(destroyed) * len(survived)
    auc_equivalent = (wins + 0.5 * ties) / total if total else float("nan")
    return {
        "wins": wins,
        "ties": ties,
        "losses": losses,
        "total_pairs": total,
        "auc_equivalent": auc_equivalent,
    }


def cue_means_by_group(df: pd.DataFrame, group_col: str) -> pd.DataFrame:
    """Average numeric cue components by a grouping column."""
    columns = CUE_COLUMNS + ["vision_risk_adjustment", "score_shift"]
    return df.groupby(group_col)[columns].mean().round(3)


def top_examples(
    df: pd.DataFrame,
    *,
    truth: bool,
    sort_col: str,
    ascending: bool = False,
    n: int = 5,
) -> pd.DataFrame:
    """Return a compact example table for the findings document."""
    columns = [
        "building_id",
        "physics_score",
        "fused_risk_score",
        "score_shift",
        "baseline_rank",
        "fused_rank",
        "rank_change",
        "vision_feature_notes",
    ]
    return (
        df.loc[df["ground_truth"].astype(bool) == truth, columns]
        .sort_values(sort_col, ascending=ascending)
        .head(n)
        .copy()
    )


def load_vision_records(path: str | Path) -> list[dict]:
    records = []
    for line_no, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSONL at line {line_no}: {exc}") from exc
    return records


def vision_limitations(records: Iterable[dict]) -> dict[str, object]:
    """Summarize reliability and limitation fields from saved vision records."""
    confidence = Counter()
    quality = Counter()
    roof_not_inferable = 0
    limitation_mentions = Counter()
    for record in records:
        extraction = record.get("extraction") or {}
        confidence[extraction.get("confidence", "unknown")] += 1
        image_quality = extraction.get("image_quality") or {}
        quality[image_quality.get("rating", "unknown")] += 1
        roof = extraction.get("roof") or {}
        if roof.get("material") == "not_inferable" or roof.get("roof_inferable") is False:
            roof_not_inferable += 1
        for limitation in extraction.get("limitations") or []:
            lowered = str(limitation).lower()
            for token in [
                "roof material",
                "roof geometry",
                "defensible space",
                "nearest",
                "access",
                "fine-scale",
                "resolution",
                "canopy",
            ]:
                if token in lowered:
                    limitation_mentions[token] += 1
    return {
        "confidence": dict(sorted(confidence.items())),
        "image_quality": dict(sorted(quality.items())),
        "roof_not_inferable": roof_not_inferable,
        "limitation_mentions": dict(limitation_mentions.most_common()),
    }


def _error_type(truth: pd.Series, pred: pd.Series) -> pd.Series:
    truth = truth.astype(bool)
    pred = pred.astype(bool)
    return pd.Series(
        [
            "true_positive" if t and p else
            "false_negative" if t and not p else
            "false_positive" if not t and p else
            "true_negative"
            for t, p in zip(truth, pred)
        ],
        index=truth.index,
    )
