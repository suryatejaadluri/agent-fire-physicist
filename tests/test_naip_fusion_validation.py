import json

import pandas as pd
import pytest

from src.validation.naip_fusion_validation import (
    build_predictions,
    build_scored_tabular_features,
    load_150_building_tables,
    load_valid_vision_cache,
    run_missing_vision_resumable,
    run_one_vision_record,
)


def _csv(path):
    path.write_text(
        "objectid,lat,lon,damage,damage_score,is_destroyed,scenario,scenario_why\n"
        "101,39.1,-121.1,Destroyed (>50%),4,True,Destroyed old,post-fire text\n"
        "102,39.2,-121.2,No Damage,0,False,Survived new,post-fire text\n"
    )
    return path


def _vision_record(building_id, adjustment="high"):
    rating = "low" if adjustment == "high" else "high"
    return {
        "building_id": building_id,
        "objectid": "101",
        "lat": 39.1,
        "lon": -121.1,
        "ok": True,
        "errors": [],
        "crop_path": f"/tmp/{building_id}_100m_pre.jpg",
        "model": "mock",
        "extraction": {
            "defensible_space": {
                "rating": rating,
                "vegetation_within_5m": "dense" if adjustment == "high" else "none",
            },
            "roof": {
                "roof_inferable": False,
                "material": "not_inferable",
                "complexity": "unknown",
            },
            "structure_separation": {
                "rating": "low" if adjustment == "high" else "high",
                "nearest_structure_m": 8.0 if adjustment == "high" else 50.0,
            },
            "vegetation_proximity": {
                "rating": "high" if adjustment == "high" else "low",
                "overhanging_canopy": "yes" if adjustment == "high" else "no",
            },
            "access": {"rating": "low" if adjustment == "high" else "high"},
            "image_quality": {"rating": "good"},
            "confidence": "high",
            "limitations": [],
            "extraction_notes": "",
        },
    }


def test_load_150_building_tables_splits_labels_from_scorer_inputs(tmp_path):
    inputs, labels = load_150_building_tables(_csv(tmp_path / "buildings.csv"))

    assert inputs.columns.tolist() == ["building_id", "objectid", "lat", "lon"]
    assert inputs["building_id"].tolist() == ["B001", "B002"]
    assert "damage" not in inputs.columns
    assert "scenario_why" not in inputs.columns
    assert labels["ground_truth"].tolist() == [True, False]


def test_build_scored_tabular_features_does_not_pass_labels(tmp_path):
    inputs, _ = load_150_building_tables(_csv(tmp_path / "buildings.csv"))
    seen = {}

    def fake_scorer(df, perimeter):
        seen["columns"] = df.columns.tolist()
        return pd.DataFrame(
            {
                "lat": df["lat"],
                "lon": df["lon"],
                "physics_score": [0.4, 0.6],
                "distance_to_edge_m": [-1.0, 10.0],
            }
        )

    scored = build_scored_tabular_features(inputs, fire_perimeter=object(), score_buildings=fake_scorer)

    assert seen["columns"] == ["lat", "lon"]
    assert scored["building_id"].tolist() == ["B001", "B002"]
    assert "is_destroyed" not in scored.columns


def test_load_valid_vision_cache_reuses_schema_valid_records_and_warns(tmp_path):
    cache = tmp_path / "vision.jsonl"
    cache.write_text(
        json.dumps(_vision_record("B001")) + "\n"
        + json.dumps({"building_id": "B002", "ok": False, "extraction": {}}) + "\n"
        + "{bad json\n"
    )
    inputs = pd.DataFrame(
        {
            "building_id": ["B001", "B002"],
            "objectid": [101, 102],
            "lat": [39.1, 39.2],
            "lon": [-121.1, -121.2],
        }
    )

    records, warnings = load_valid_vision_cache([cache], inputs)

    assert sorted(records) == ["B001"]
    assert records["B001"]["objectid"] == "101"
    assert "label" not in records["B001"]
    assert any("record is not ok" in warning for warning in warnings)
    assert any("invalid JSON" in warning for warning in warnings)


def test_run_missing_vision_resumable_writes_after_each_missing_record(tmp_path):
    inputs = pd.DataFrame(
        {
            "building_id": ["B001", "B002"],
            "objectid": [101, 102],
            "lat": [39.1, 39.2],
            "lon": [-121.1, -121.2],
        }
    )
    calls = []

    def fake_runner(building_id, **kwargs):
        calls.append((building_id, kwargs))
        assert "damage" not in " ".join(str(v).lower() for v in kwargs.values())
        return {
            "ok": True,
            "errors": [],
            "crop_path": f"/tmp/{building_id}_100m_pre.jpg",
            "model": "mock",
            "extraction": _vision_record(building_id)["extraction"],
        }

    out = tmp_path / "cache.jsonl"
    records = run_missing_vision_resumable(
        inputs,
        out,
        seed_records={"B001": _vision_record("B001")},
        run_vision=fake_runner,
    )

    assert [call[0] for call in calls] == ["B002"]
    assert [r["building_id"] for r in records] == ["B001", "B002"]
    assert len(out.read_text().splitlines()) == 2


def test_run_one_vision_record_omits_label_fields():
    row = pd.DataFrame(
        [{"building_id": "B001", "objectid": 101, "lat": 39.1, "lon": -121.1}]
    ).itertuples(index=False).__next__()

    def fake_runner(building_id, **kwargs):
        return {
            "ok": True,
            "errors": [],
            "crop_path": "/tmp/B001_100m_pre.jpg",
            "model": "mock",
            "extraction": _vision_record("B001")["extraction"],
        }

    record = run_one_vision_record(row, run_vision=fake_runner)

    assert "label" not in record
    assert "damage" not in record
    assert record["building_id"] == "B001"


def test_build_predictions_joins_labels_only_for_metrics():
    tabular = pd.DataFrame(
        {
            "building_id": ["B001", "B002"],
            "objectid": [101, 102],
            "lat": [39.1, 39.2],
            "lon": [-121.1, -121.2],
            "physics_score": [0.49, 0.51],
            "distance_to_edge_m": [-1.0, 1.0],
        }
    )
    labels = pd.DataFrame(
        {
            "building_id": ["B001", "B002"],
            "objectid": [101, 102],
            "damage": ["Destroyed (>50%)", "No Damage"],
            "damage_score": [4, 0],
            "is_destroyed": [True, False],
            "ground_truth": [True, False],
        }
    )

    predictions, metrics = build_predictions(
        tabular,
        [_vision_record("B001", "high"), _vision_record("B002", "low")],
        labels,
    )

    assert "damage" in predictions.columns
    assert metrics["n"] == 2
    assert metrics["baseline_auc"] == 0.0
    assert metrics["fused_auc"] == 1.0


def test_build_predictions_rejects_leaky_tabular_features():
    tabular = pd.DataFrame(
        {
            "building_id": ["B001"],
            "physics_score": [0.2],
            "is_destroyed": [True],
        }
    )

    with pytest.raises(ValueError, match="label/outcome columns"):
        build_predictions(tabular, [_vision_record("B001")], pd.DataFrame())
