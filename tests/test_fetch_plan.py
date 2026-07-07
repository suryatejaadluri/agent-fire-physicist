"""PLAN.yaml schema validator contracts (ADR-002 P1; no network)."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

pytest.importorskip("yaml", reason="PyYAML not installed (gate venv runs this)")

from src.fetch.plan import PLAN_SCHEMA, PlanError, load_plan, parse_plan  # noqa: E402
from src.fetch.registry import load_catalog  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

CATALOG = load_catalog()

VALID_PLAN = {
    "schema": PLAN_SCHEMA,
    "event": "la2025",
    "event_window": {
        "start": "2025-01-07T00:00:00+00:00",
        "end": "2025-01-31T23:59:59+00:00",
    },
    "requests": [
        {
            "id": "eaton_dins",
            "variable": "damage_labels",
            "source": "calfire_dins_2025",
            "endpoint_params": {"fire": "Eaton"},
            "bbox": [-118.23, 34.11, -117.98, 34.25],
            "time_window": {
                "start": "2025-01-07T00:00:00+00:00",
                "end": "2025-02-28T23:59:59+00:00",
            },
            "fetch": {"where": "1=1"},
            "outputs": ["eaton/eaton_dins_raw.geojson"],
        },
    ],
    "transforms": [
        {
            "id": "eaton_dins_points",
            "kind": "dins_points",
            "from": "eaton_dins",
            "output": "eaton/eaton_dins_points.csv",
            "params": {"fire": "eaton"},
        },
    ],
}


def plan_doc(**overrides):
    doc = copy.deepcopy(VALID_PLAN)
    doc.update(overrides)
    return doc


def test_valid_plan_parses():
    plan = parse_plan(VALID_PLAN, CATALOG)
    assert plan.event == "la2025"
    assert plan.entries[0].request_id == "eaton_dins"
    assert plan.entries[0].request.params["fetch"] == {"where": "1=1"}
    assert plan.transforms[0].source_request_id == "eaton_dins"
    assert plan.all_outputs == (
        "eaton/eaton_dins_raw.geojson",
        "eaton/eaton_dins_points.csv",
    )


def test_acquisition_plan_bridge_reuses_p0_type():
    plan = parse_plan(VALID_PLAN, CATALOG)
    bridged = plan.acquisition_plan()
    assert bridged.event == "la2025"
    assert bridged.requests[0].source_id == "calfire_dins_2025"


def test_committed_la2025_plan_is_valid():
    plan = load_plan(ROOT / "data" / "events" / "la2025" / "PLAN.yaml", CATALOG)
    assert plan.event == "la2025"
    assert len(plan.entries) == 10
    assert len(plan.transforms) == 2
    assert plan.source_sha256 is not None
    # Every output the committed manifest expects from the plan lane is declared.
    outputs = set(plan.all_outputs)
    assert "eaton/rasters/eaton_dem_3dep.tif" in outputs
    assert "palisades/palisades_dins_points.csv" in outputs


def test_wrong_schema_refused():
    with pytest.raises(PlanError, match="schema"):
        parse_plan(plan_doc(schema="acquisition_plan_v0"), CATALOG)


def test_unknown_top_level_key_refused():
    with pytest.raises(PlanError, match="unknown top-level"):
        parse_plan(plan_doc(extra=1), CATALOG)


def test_naive_event_window_refused():
    doc = plan_doc(event_window={"start": "2025-01-07T00:00:00", "end": "2025-01-31T00:00:00"})
    with pytest.raises(PlanError, match="timezone-aware"):
        parse_plan(doc, CATALOG)


def _with_request(**overrides):
    doc = copy.deepcopy(VALID_PLAN)
    doc["requests"][0].update(overrides)
    return doc


def test_unknown_source_refused():
    with pytest.raises(Exception, match="unknown source"):
        parse_plan(_with_request(source="nope"), CATALOG)


def test_registered_only_source_refused():
    # usfs_rds_wrc_v1 is the P2 example: its distribution is dead upstream,
    # so it stays registered_only until bytes arrive via file_drop.
    doc = _with_request(
        variable="wrc_score",
        source="usfs_rds_wrc_v1",
        endpoint_params={"state": "Colorado"},
        fetch={},
    )
    with pytest.raises(PlanError, match="registered_only"):
        parse_plan(doc, CATALOG)


def test_discovery_role_source_refused():
    doc = _with_request(variable="damage_labels", source="arcgis_online_search")
    with pytest.raises(PlanError, match="role"):
        parse_plan(doc, CATALOG)


def test_variable_not_served_by_source_refused():
    with pytest.raises(PlanError, match="does not serve"):
        parse_plan(_with_request(variable="dem"), CATALOG)


def test_bad_endpoint_params_refused():
    with pytest.raises(PlanError, match="not in"):
        parse_plan(_with_request(endpoint_params={"fire": "Camp"}), CATALOG)


def test_missing_required_fetch_key_refused():
    with pytest.raises(PlanError, match="missing required.*where"):
        parse_plan(_with_request(fetch={}), CATALOG)


def test_unknown_fetch_key_refused():
    with pytest.raises(PlanError, match="unknown keys"):
        parse_plan(_with_request(fetch={"where": "1=1", "sql": "drop"}), CATALOG)


@pytest.mark.parametrize(
    "output", ["/abs/path.geojson", "../escape.geojson", "receipts/sneaky.json"]
)
def test_unsafe_output_paths_refused(output):
    with pytest.raises(PlanError):
        parse_plan(_with_request(outputs=[output]), CATALOG)


def test_duplicate_outputs_refused():
    doc = copy.deepcopy(VALID_PLAN)
    doc["transforms"][0]["output"] = "eaton/eaton_dins_raw.geojson"
    with pytest.raises(PlanError, match="duplicate output"):
        parse_plan(doc, CATALOG)


def test_duplicate_ids_refused():
    doc = copy.deepcopy(VALID_PLAN)
    doc["transforms"][0]["id"] = "eaton_dins"
    with pytest.raises(PlanError, match="duplicate ids"):
        parse_plan(doc, CATALOG)


def test_transform_from_unknown_request_refused():
    doc = copy.deepcopy(VALID_PLAN)
    doc["transforms"][0]["from"] = "missing_request"
    with pytest.raises(PlanError, match="not a request id"):
        parse_plan(doc, CATALOG)


def test_unknown_transform_kind_refused():
    doc = copy.deepcopy(VALID_PLAN)
    doc["transforms"][0]["kind"] = "make_up_data"
    with pytest.raises(PlanError, match="unknown transform kind"):
        parse_plan(doc, CATALOG)
