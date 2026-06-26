import pandas as pd

from src.validation.naip_error_analysis import (
    confusion_counts,
    pairwise_ranking_stats,
    threshold_movement,
    vision_limitations,
)


def test_confusion_counts_and_threshold_movement():
    df = pd.DataFrame(
        {
            "building_id": ["B001", "B002", "B003", "B004"],
            "ground_truth": [True, True, False, False],
            "baseline_predicted_destroyed": [True, False, True, False],
            "fused_predicted_destroyed": [True, True, True, True],
        }
    )

    assert confusion_counts(df, "baseline_predicted_destroyed") == {
        "tp": 1,
        "fp": 1,
        "tn": 1,
        "fn": 1,
    }
    assert confusion_counts(df, "fused_predicted_destroyed") == {
        "tp": 2,
        "fp": 2,
        "tn": 0,
        "fn": 0,
    }

    movement = threshold_movement(df)
    assert movement["destroyed_crossed_up"] == ["B002"]
    assert movement["survived_crossed_up"] == ["B004"]
    assert movement["crossed_down"] == []


def test_pairwise_ranking_stats_counts_ties_as_half_auc():
    df = pd.DataFrame(
        {
            "ground_truth": [True, True, False, False],
            "risk_score": [0.9, 0.5, 0.5, 0.2],
        }
    )

    stats = pairwise_ranking_stats(df, "risk_score")

    assert stats["wins"] == 3
    assert stats["ties"] == 1
    assert stats["losses"] == 0
    assert stats["total_pairs"] == 4
    assert stats["auc_equivalent"] == 0.875


def test_vision_limitations_summarizes_inferability_and_quality():
    records = [
        {
            "extraction": {
                "confidence": "medium",
                "image_quality": {"rating": "fair"},
                "roof": {"material": "not_inferable", "roof_inferable": False},
                "limitations": [
                    "Roof material cannot be determined from 1 m RGB NAIP imagery.",
                    "Exact defensible space cannot be measured due to canopy.",
                ],
            }
        },
        {
            "extraction": {
                "confidence": "high",
                "image_quality": {"rating": "good"},
                "roof": {"material": "metal", "roof_inferable": True},
                "limitations": ["Access configuration is partially visible."],
            }
        },
    ]

    summary = vision_limitations(records)

    assert summary["confidence"] == {"high": 1, "medium": 1}
    assert summary["image_quality"] == {"fair": 1, "good": 1}
    assert summary["roof_not_inferable"] == 1
    assert summary["limitation_mentions"]["roof material"] == 1
    assert summary["limitation_mentions"]["defensible space"] == 1
    assert summary["limitation_mentions"]["access"] == 1
