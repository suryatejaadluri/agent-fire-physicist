import json

from src.agent.edge_vision_batch import (
    generate_quality_report,
    load_edge_cases,
    run_batch,
    summarize_records,
    write_jsonl,
)
from src.agent.schemas import validate_vision_output
from src.agent.vision_runner import _normalize_extraction


def _valid_extraction(confidence="medium"):
    return {
        "defensible_space": {"rating": "high"},
        "roof": {"roof_inferable": False, "material": "not_inferable"},
        "structure_separation": {"rating": "moderate"},
        "vegetation_proximity": {"rating": "low"},
        "access": {"rating": "high"},
        "image_quality": {"rating": "good"},
        "confidence": confidence,
        "limitations": ["roof material not resolvable at 1m"],
        "extraction_notes": "usable crop",
    }


def test_load_edge_cases_assigns_building_ids_and_minimal_labels(tmp_path):
    csv_path = tmp_path / "test_buildings_10.csv"
    csv_path.write_text(
        "scenario_num,objectid,lat,lon,damage,damage_score,scenario\n"
        "1,207383,39.1,-121.1,Destroyed (>50%),4,Destroyed old wood\n"
        "2,214705,39.2,-121.2,No Damage,0,Survived new build\n"
    )

    rows = load_edge_cases(csv_path)

    assert [r["building_id"] for r in rows] == ["B001", "B002"]
    assert rows[0]["label"] == {
        "damage": "Destroyed (>50%)",
        "damage_score": 4,
        "is_destroyed": True,
    }
    assert "scenario" not in rows[0]


def test_run_batch_calls_existing_runner_without_label_leakage():
    rows = [
        {
            "building_id": "B001",
            "scenario_num": 1,
            "objectid": "207383",
            "lat": 39.1,
            "lon": -121.1,
            "label": {
                "damage": "Destroyed (>50%)",
                "damage_score": 4,
                "is_destroyed": True,
            },
        }
    ]
    calls = []

    def fake_runner(building_id, **kwargs):
        calls.append((building_id, kwargs))
        promptish = " ".join(str(v) for v in kwargs.values())
        assert "Destroyed" not in promptish
        assert "damage" not in promptish.lower()
        assert "207383" not in promptish
        return {
            "building_id": building_id,
            "ok": True,
            "errors": [],
            "crop_path": "/tmp/B001_100m_pre.jpg",
            "model": "mock-model",
            "extraction": _valid_extraction("high"),
        }

    records = run_batch(rows, run_vision=fake_runner, model="mock-model")

    assert calls[0][0] == "B001"
    assert calls[0][1]["crop_descriptor"] == "2018 NAIP 100m pre-fire crop"
    assert records[0]["ok"] is True
    assert records[0]["label"]["damage"] == "Destroyed (>50%)"
    assert records[0]["scenario_num"] == 1


def test_jsonl_and_report_generation_with_mocked_outputs(tmp_path):
    records = [
        {
            "building_id": "B001",
            "scenario_num": 1,
            "objectid": "207383",
            "lat": 39.1,
            "lon": -121.1,
            "ok": True,
            "errors": [],
            "crop_path": "/tmp/B001_100m_pre.jpg",
            "model": "mock-model",
            "extraction": _valid_extraction("high"),
            "label": {"damage": "Destroyed (>50%)", "damage_score": 4},
        },
        {
            "building_id": "B002",
            "scenario_num": 2,
            "objectid": "214705",
            "lat": 39.2,
            "lon": -121.2,
            "ok": False,
            "errors": ["could not parse model output as JSON"],
            "crop_path": "/tmp/B002_100m_pre.jpg",
            "model": "mock-model",
            "extraction": {
                "defensible_space": {"status": "not_inferable"},
                "roof": {"status": "not_inferable"},
                "structure_separation": {"status": "not_inferable"},
                "vegetation_proximity": {"status": "not_inferable"},
                "access": {"status": "not_inferable"},
                "image_quality": {"status": "not_inferable"},
                "confidence": "low",
                "limitations": ["vision extraction unavailable: schema validation failed"],
            },
            "label": {"damage": "No Damage", "damage_score": 0},
        },
    ]

    jsonl_path = write_jsonl(records, tmp_path / "out.jsonl")
    loaded = [json.loads(line) for line in jsonl_path.read_text().splitlines()]
    assert [r["building_id"] for r in loaded] == ["B001", "B002"]

    summary = summarize_records(records)
    assert summary["success_count"] == 1
    assert summary["failure_count"] == 1
    assert summary["errors"] == {"parse_failure": 1}
    assert summary["confidence"] == {"high": 1}

    report_path = generate_quality_report(records, tmp_path / "report.md")
    report = report_path.read_text()
    assert "AUC 0.120" in report
    assert "No fused scores or rescoring were computed" in report
    assert "Schema-valid successes: 1" in report
    assert "parse_failure: 1" in report
    assert "B001 (scenario 1, objectid 207383)" in report


def test_normalize_extraction_maps_variant_model_keys_to_schema():
    raw = {
        "defensible_space": {
            "cleared_space_extent": "limited_to_moderate",
            "vegetation_within_home_ignition_zone": "present",
        },
        "roof": {
            "roof_inferable": False,
            "roof_material": "not_inferable",
            "roof_shape": "approximately_rectangular",
        },
        "structure_separation": {
            "separation": "moderate",
            "nearest_structure_distance": "unknown",
        },
        "vegetation_proximity": {
            "overhanging_canopy": "present_or_nearby",
        },
        "access": {
            "access_clarity": "moderate",
        },
        "image_quality": {
            "quality": "moderate",
            "issues": ["tree canopy occlusion", "shadows"],
        },
        "confidence": "medium",
        "limitations": ["roof material is not inferable"],
    }

    normalized = _normalize_extraction(raw)

    assert validate_vision_output(normalized) == []
    assert normalized["defensible_space"]["rating"] == "moderate"
    assert normalized["defensible_space"]["vegetation_within_5m"] == "dense"
    assert normalized["roof"]["material"] == "not_inferable"
    assert normalized["roof"]["complexity"] == "simple"
    assert normalized["structure_separation"]["nearest_structure_m"] is None
    assert normalized["vegetation_proximity"]["overhanging_canopy"] == "yes"
    assert normalized["image_quality"]["rating"] == "fair"
