from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.analyze_feature_attribution import (
    FEATURE_SPECS,
    analyze_feature_rows,
    average_rank,
    rank_average_blend,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "analyze_feature_attribution.py"


def test_average_rank_uses_average_ties_and_unit_normalization() -> None:
    ranks = average_rank(np.array([10.0, 10.0, 30.0, 20.0]))

    assert ranks.tolist() == [1.0 / 6.0, 1.0 / 6.0, 1.0, 2.0 / 3.0]


def test_rank_average_blend_is_fixed_half_distance_half_feature() -> None:
    distance = np.array([0.0, 1.0, 2.0])
    feature = np.array([2.0, 1.0, 0.0])

    blend = rank_average_blend(distance, feature)

    assert blend.tolist() == [0.5, 0.5, 0.5]


def test_feature_mapping_has_required_families_and_unavailable_rows() -> None:
    # AUC comes from the eval-only sklearn.metrics exemption; sklearn is a
    # dev dependency and is deliberately absent from CI, so skip there like the
    # other dependency-gated tests rather than weakening the guardrail.
    pytest.importorskip("sklearn.metrics")

    required = {
        "ndvi / canopy / vegetation",
        "slope / terrain",
        "spacing / cascade",
        "ember",
        "wind exposure",
        "fuel",
    }
    assert required <= {spec.family for spec in FEATURE_SPECS}

    result_df = pd.DataFrame(
        {
            "distance_to_edge_m": [-10.0, 10.0, 20.0, 30.0],
            "canopy_cover_pct": [10.0, 20.0, 30.0, 40.0],
            "wind_exposure": [0.0, 0.2, 0.4, 0.8],
        }
    )
    labels = np.array([1.0, 1.0, 0.0, 0.0])
    analysis = analyze_feature_rows(
        fire_key="synthetic",
        result_df=result_df,
        labels=labels,
        raster_availability={"dem": False, "fuel": False, "canopy": True, "ndvi": False},
    )

    by_column = {row["source_columns"][0]: row for row in analysis["feature_rows"]}
    assert by_column["slope_deg"]["n"] == 0
    assert "not emitted" in by_column["slope_deg"]["missing_data_notes"]
    assert by_column["ndvi"]["n"] == 0
    assert "NDVI raster unavailable" in by_column["ndvi"]["missing_data_notes"]
    assert by_column["canopy_cover_pct"]["incremental_auc"] is not None


def test_script_has_no_fitting_or_training_calls() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    forbidden = [
        ".fit(",
        "LogisticRegression",
        "RandomForest",
        "GradientBoosting",
        "XGB",
        "LGBM",
        "train_test_split",
        "GridSearch",
        "RandomizedSearch",
    ]

    offenders = [token for token in forbidden if token in text]

    assert offenders == []


def test_script_does_not_use_post_fire_fields_as_features() -> None:
    feature_columns = {spec.column.lower() for spec in FEATURE_SPECS}
    forbidden_tokens = {
        "damage",
        "destroy",
        "inspect",
        "condition",
        "construction",
        "roof",
        "deck",
        "siding",
        "window",
        "contain",
        "severity",
        "burn",
    }

    offenders = [
        column
        for column in feature_columns
        if any(token in column for token in forbidden_tokens)
    ]

    assert offenders == []
