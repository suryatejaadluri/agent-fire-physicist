"""Deterministic fusion of NAIP vision cues with tabular/physics features.

This module deliberately does not learn weights from the 10 edge cases. It
turns pre-fire NAIP extraction fields into small, documented numeric risk
components and adds a capped upward adjustment to an existing tabular score.
Labels may be joined later for reporting, but they are rejected as feature
inputs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import pandas as pd


LABEL_LIKE_COLUMNS = {
    "label",
    "labels",
    "damage",
    "damage_score",
    "is_destroyed",
    "ground_truth",
    "ground_truth_destroyed",
    "gt_damage",
    "gt_is_destroyed",
    "gt_matched",
    "outcome",
    "target",
    "y",
}

REPORTING_ONLY_COLUMNS = LABEL_LIKE_COLUMNS | {
    "error_type",
    "tabular_predicted_destroyed",
}

RATING_RISK = {
    "high": 0.0,
    "moderate": 0.5,
    "low": 1.0,
    "unknown": 0.0,
    "not_inferable": 0.0,
    None: 0.0,
}

VEGETATION_DENSITY_RISK = {
    "none": 0.0,
    "sparse": 0.35,
    "dense": 1.0,
    "unknown": 0.0,
    "not_inferable": 0.0,
    None: 0.0,
}

OVERHANG_RISK = {
    "no": 0.0,
    "unknown": 0.0,
    "yes": 1.0,
    "not_inferable": 0.0,
    None: 0.0,
}

ACCESS_DIFFICULTY_RISK = {
    "high": 0.0,
    "moderate": 0.5,
    "low": 1.0,
    "unknown": 0.0,
    "not_inferable": 0.0,
    None: 0.0,
}

ROOF_COMPLEXITY_RISK = {
    "simple": 0.0,
    "complex": 1.0,
    "unknown": 0.0,
    "not_inferable": 0.0,
    None: 0.0,
}

CONFIDENCE_MULTIPLIER = {
    "high": 1.0,
    "medium": 0.75,
    "low": 0.4,
    None: 0.4,
}

IMAGE_QUALITY_MULTIPLIER = {
    "good": 1.0,
    "fair": 0.85,
    "poor": 0.55,
    "unknown": 0.55,
    "not_inferable": 0.55,
    None: 0.55,
}

COMPONENT_WEIGHTS = {
    "vision_defensible_space_risk": 0.09,
    "vision_vegetation_proximity_risk": 0.08,
    "vision_overhanging_canopy_risk": 0.04,
    "vision_structure_separation_risk": 0.05,
    "vision_access_difficulty_risk": 0.03,
    "vision_roof_complexity_risk": 0.02,
}

MAX_VISION_ADJUSTMENT = 0.20


def load_vision_jsonl(path: str | Path) -> list[dict]:
    """Load Step 5 JSONL records."""
    records = []
    with Path(path).open() as f:
        for line_no, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                records.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"invalid JSONL at line {line_no}: {exc}") from exc
    return records


def assert_no_label_leakage_columns(df: pd.DataFrame, context: str = "features") -> None:
    """Reject outcome-like columns before feature construction."""
    lower_to_original = {str(col).lower(): col for col in df.columns}
    leaked = sorted(
        original
        for lowered, original in lower_to_original.items()
        if lowered in LABEL_LIKE_COLUMNS or lowered.startswith("gt_")
    )
    if leaked:
        raise ValueError(
            f"{context} contains label/outcome columns that cannot be used for "
            f"feature construction: {', '.join(map(str, leaked))}"
        )


def build_vision_features_df(records: Iterable[dict]) -> pd.DataFrame:
    """Convert Step 5 vision records into deterministic numeric features."""
    rows = [vision_record_to_features(record) for record in records]
    return pd.DataFrame(rows)


def vision_record_to_features(record: dict) -> dict:
    """Map one vision extraction to explicit numeric risk components.

    The record may contain an offline ``label`` block from Step 5 reporting.
    This function intentionally ignores it and reads only the extraction block.
    Unknown and not-inferable cues map to neutral risk instead of guessed risk.
    """
    extraction = record.get("extraction") or {}
    defensible = extraction.get("defensible_space") or {}
    roof = extraction.get("roof") or {}
    separation = extraction.get("structure_separation") or {}
    vegetation = extraction.get("vegetation_proximity") or {}
    access = extraction.get("access") or {}
    image_quality = extraction.get("image_quality") or {}

    defensible_space_risk = _rating_risk(defensible.get("rating"))
    vegetation_density_risk = VEGETATION_DENSITY_RISK.get(
        defensible.get("vegetation_within_5m"), 0.0
    )
    vegetation_rating_risk = _rating_risk(vegetation.get("rating"))
    vegetation_proximity_risk = max(vegetation_density_risk, vegetation_rating_risk)
    overhanging_canopy_risk = OVERHANG_RISK.get(
        vegetation.get("overhanging_canopy"), 0.0
    )
    structure_separation_risk = max(
        _rating_risk(separation.get("rating")),
        _nearest_structure_risk(separation.get("nearest_structure_m")),
    )
    access_difficulty_risk = ACCESS_DIFFICULTY_RISK.get(access.get("rating"), 0.0)
    roof_complexity_risk = ROOF_COMPLEXITY_RISK.get(roof.get("complexity"), 0.0)

    confidence_multiplier = CONFIDENCE_MULTIPLIER.get(
        extraction.get("confidence"), CONFIDENCE_MULTIPLIER[None]
    )
    image_quality_multiplier = IMAGE_QUALITY_MULTIPLIER.get(
        image_quality.get("rating"), IMAGE_QUALITY_MULTIPLIER[None]
    )
    reliability_multiplier = confidence_multiplier * image_quality_multiplier

    components = {
        "vision_defensible_space_risk": defensible_space_risk,
        "vision_vegetation_proximity_risk": vegetation_proximity_risk,
        "vision_overhanging_canopy_risk": overhanging_canopy_risk,
        "vision_structure_separation_risk": structure_separation_risk,
        "vision_access_difficulty_risk": access_difficulty_risk,
        "vision_roof_complexity_risk": roof_complexity_risk,
    }
    raw_adjustment = sum(
        components[name] * weight for name, weight in COMPONENT_WEIGHTS.items()
    )
    vision_adjustment = min(
        MAX_VISION_ADJUSTMENT, raw_adjustment * reliability_multiplier
    )

    return {
        "building_id": record.get("building_id"),
        "vision_ok": bool(record.get("ok")),
        "vision_confidence": extraction.get("confidence"),
        "vision_image_quality": image_quality.get("rating"),
        "vision_reliability_multiplier": round(reliability_multiplier, 4),
        **components,
        "vision_raw_adjustment": round(raw_adjustment, 4),
        "vision_risk_adjustment": round(vision_adjustment, 4),
        "vision_feature_notes": _feature_notes(extraction),
    }


def fuse_tabular_vision(
    tabular_features: pd.DataFrame,
    vision_records: Iterable[dict] | pd.DataFrame,
    join_key: str = "building_id",
    tabular_score_col: str = "physics_score",
) -> pd.DataFrame:
    """Merge tabular features with vision features and add a fused risk score."""
    assert_no_label_leakage_columns(tabular_features, context="tabular_features")
    if tabular_score_col not in tabular_features.columns:
        raise ValueError(f"missing tabular score column: {tabular_score_col}")
    if join_key not in tabular_features.columns:
        raise ValueError(f"missing tabular join key: {join_key}")

    if isinstance(vision_records, pd.DataFrame):
        vision_features = vision_records.copy()
    else:
        vision_features = build_vision_features_df(vision_records)
    if join_key not in vision_features.columns:
        raise ValueError(f"missing vision join key: {join_key}")

    if vision_features[join_key].duplicated().any():
        dupes = sorted(vision_features.loc[vision_features[join_key].duplicated(), join_key])
        raise ValueError(f"duplicate vision records for {join_key}: {dupes}")

    merged = tabular_features.merge(
        vision_features,
        on=join_key,
        how="left",
        validate="one_to_one",
    )
    missing = merged["vision_risk_adjustment"].isna()
    if missing.any():
        missing_ids = sorted(merged.loc[missing, join_key].astype(str))
        raise ValueError(f"missing vision records for {join_key}: {missing_ids}")

    merged["fused_risk_score"] = (
        merged[tabular_score_col].astype(float) + merged["vision_risk_adjustment"]
    ).clip(lower=0.0, upper=1.0).round(4)
    merged["fused_score_formula"] = (
        f"min(1.0, {tabular_score_col} + capped deterministic vision adjustment)"
    )
    return merged


def join_labels_for_reporting(
    fused_features: pd.DataFrame,
    labels: pd.DataFrame,
    join_key: str = "building_id",
) -> pd.DataFrame:
    """Join labels after feature construction for offline reporting only."""
    if join_key not in labels.columns:
        raise ValueError(f"missing label join key: {join_key}")
    label_cols = [
        col
        for col in labels.columns
        if col == join_key or str(col).lower() in REPORTING_ONLY_COLUMNS
    ]
    return fused_features.merge(
        labels[label_cols],
        on=join_key,
        how="left",
        validate="one_to_one",
    )


def _rating_risk(value) -> float:
    return RATING_RISK.get(value, 0.0)


def _nearest_structure_risk(value) -> float:
    try:
        distance_m = float(value)
    except (TypeError, ValueError):
        return 0.0
    if distance_m < 10:
        return 1.0
    if distance_m < 30:
        return 0.5
    return 0.0


def _feature_notes(extraction: dict) -> str:
    defensible = extraction.get("defensible_space") or {}
    vegetation = extraction.get("vegetation_proximity") or {}
    separation = extraction.get("structure_separation") or {}
    access = extraction.get("access") or {}
    return (
        f"defensible_space={defensible.get('rating', 'unknown')}; "
        f"vegetation={vegetation.get('rating', 'unknown')}; "
        f"overhang={vegetation.get('overhanging_canopy', 'unknown')}; "
        f"structure_separation={separation.get('rating', 'unknown')}; "
        f"access={access.get('rating', 'unknown')}"
    )
