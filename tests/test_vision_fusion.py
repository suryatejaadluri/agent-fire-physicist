import pandas as pd
import pytest

from scripts.build_edge_vision_fusion import (
    build_feature_rows,
    parse_step4_baseline_table,
)
from src.engine.vision_fusion import (
    assert_no_label_leakage_columns,
    fuse_tabular_vision,
    join_labels_for_reporting,
    vision_record_to_features,
)


def _vision_record(building_id="B001", confidence="medium", image_quality="fair"):
    return {
        "building_id": building_id,
        "ok": True,
        "label": {"is_destroyed": True, "damage": "Destroyed (>50%)"},
        "extraction": {
            "confidence": confidence,
            "defensible_space": {
                "rating": "low",
                "vegetation_within_5m": "dense",
            },
            "roof": {
                "roof_inferable": True,
                "material": "not_inferable",
                "complexity": "complex",
            },
            "structure_separation": {
                "rating": "moderate",
                "nearest_structure_m": 8.0,
            },
            "vegetation_proximity": {
                "rating": "high",
                "overhanging_canopy": "yes",
            },
            "access": {"rating": "low"},
            "image_quality": {"rating": image_quality},
            "limitations": ["roof material is not inferable"],
        },
    }


def test_vision_record_to_features_maps_known_cues_conservatively():
    features = vision_record_to_features(_vision_record())

    assert features["building_id"] == "B001"
    assert features["vision_defensible_space_risk"] == 1.0
    assert features["vision_vegetation_proximity_risk"] == 1.0
    assert features["vision_overhanging_canopy_risk"] == 1.0
    assert features["vision_structure_separation_risk"] == 1.0
    assert features["vision_access_difficulty_risk"] == 1.0
    assert features["vision_roof_complexity_risk"] == 1.0
    assert 0.0 < features["vision_risk_adjustment"] <= 0.20
    assert "defensible_space=low" in features["vision_feature_notes"]


def test_unknown_and_not_inferable_values_are_neutral():
    record = _vision_record()
    record["extraction"]["confidence"] = "low"
    record["extraction"]["defensible_space"] = {
        "rating": "unknown",
        "vegetation_within_5m": "unknown",
    }
    record["extraction"]["roof"] = {
        "roof_inferable": False,
        "material": "not_inferable",
        "complexity": "not_inferable",
    }
    record["extraction"]["structure_separation"] = {
        "rating": "unknown",
        "nearest_structure_m": None,
    }
    record["extraction"]["vegetation_proximity"] = {
        "rating": "unknown",
        "overhanging_canopy": "unknown",
    }
    record["extraction"]["access"] = {"rating": "unknown"}
    record["extraction"]["image_quality"] = {"rating": "poor"}

    features = vision_record_to_features(record)

    risk_cols = [key for key in features if key.endswith("_risk")]
    assert all(features[key] == 0.0 for key in risk_cols)
    assert features["vision_risk_adjustment"] == 0.0


def test_fuse_tabular_vision_merges_one_to_one_and_adds_capped_score():
    tabular = pd.DataFrame(
        {
            "building_id": ["B001"],
            "lat": [39.1],
            "lon": [-121.1],
            "physics_score": [0.9],
        }
    )

    fused = fuse_tabular_vision(tabular, [_vision_record()])

    assert len(fused) == 1
    assert fused.loc[0, "fused_risk_score"] == 1.0
    assert fused.loc[0, "vision_risk_adjustment"] > 0.0
    assert "damage" not in fused.columns
    assert "is_destroyed" not in fused.columns


def test_fuse_tabular_vision_rejects_label_columns_before_merge():
    tabular = pd.DataFrame(
        {
            "building_id": ["B001"],
            "physics_score": [0.4],
            "is_destroyed": [True],
        }
    )

    with pytest.raises(ValueError, match="label/outcome columns"):
        fuse_tabular_vision(tabular, [_vision_record()])


def test_fuse_tabular_vision_fails_on_missing_or_duplicate_vision_records():
    tabular = pd.DataFrame(
        {
            "building_id": ["B001", "B002"],
            "physics_score": [0.4, 0.5],
        }
    )

    with pytest.raises(ValueError, match="missing vision records"):
        fuse_tabular_vision(tabular, [_vision_record("B001")])

    with pytest.raises(ValueError, match="duplicate vision records"):
        fuse_tabular_vision(
            tabular.iloc[:1],
            [_vision_record("B001"), _vision_record("B001")],
        )


def test_join_labels_is_explicitly_reporting_only():
    fused = pd.DataFrame({"building_id": ["B001"], "fused_risk_score": [0.42]})
    labels = pd.DataFrame(
        {
            "building_id": ["B001"],
            "is_destroyed": [True],
            "damage": ["Destroyed (>50%)"],
            "notes": ["not copied"],
        }
    )

    reporting = join_labels_for_reporting(fused, labels)

    assert bool(reporting.loc[0, "is_destroyed"]) is True
    assert reporting.loc[0, "damage"] == "Destroyed (>50%)"
    assert "notes" not in reporting.columns


def test_no_label_leakage_guard_catches_gt_prefix():
    with pytest.raises(ValueError, match="gt_is_destroyed"):
        assert_no_label_leakage_columns(
            pd.DataFrame({"building_id": ["B001"], "gt_is_destroyed": [True]})
        )


def test_parse_step4_baseline_and_build_feature_rows(tmp_path):
    baseline = tmp_path / "baseline.md"
    baseline.write_text(
        "# Report\n\n"
        "| Building | Ground truth | Error type | Lat | Lon | Physics score | "
        "Predicted destroyed | Distance to edge m |\n"
        "|---|---:|---|---:|---:|---:|---:|---:|\n"
        "| B001 | True | false_negative | 39.1 | -121.1 | 0.481 | False | -14.2 |\n"
    )

    parsed = parse_step4_baseline_table(baseline)
    rows = build_feature_rows(parsed, [_vision_record("B001")])

    assert parsed.loc[0, "building_id"] == "B001"
    assert bool(parsed.loc[0, "ground_truth"]) is True
    assert "ground_truth" not in rows.columns
    assert "error_type" not in rows.columns
    assert rows.loc[0, "physics_score"] == 0.481
    assert rows.loc[0, "fused_risk_score"] > rows.loc[0, "physics_score"]
