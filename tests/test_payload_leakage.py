from __future__ import annotations

from pathlib import Path

import pytest

from src.agent.payloads import (
    SAFE_INPUT_COLUMNS,
    build_payloads,
    find_forbidden_payload_keys,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_10 = PROJECT_ROOT / "data/test_buildings_10.csv"
DATA_150 = PROJECT_ROOT / "data/test_buildings_150.csv"


def _require_local_validation_data() -> None:
    missing = [path for path in (DATA_10, DATA_150) if not path.exists()]
    if missing:
        skipped = ", ".join(str(path.relative_to(PROJECT_ROOT)) for path in missing)
        pytest.skip(f"local validation data absent in this checkout: {skipped}")


def _flatten_keys(obj, prefix=""):
    if isinstance(obj, dict):
        for key, value in obj.items():
            path = f"{prefix}.{key}" if prefix else str(key)
            yield path
            yield from _flatten_keys(value, path)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from _flatten_keys(value, f"{prefix}[{index}]")


def test_forbidden_registry_detects_old_leak_fields() -> None:
    payload = {
        "damage": "Destroyed (>50%)",
        "neighborhood": {
            "destruction_fraction_100m": 0.9,
            "neighbors_destroyed_within_100m": 4,
        },
        "dins_construction": {"roof": "Asphalt"},
        "inspection": {"field_inspected": True},
    }

    offenders = find_forbidden_payload_keys(payload)

    assert "damage" in offenders
    assert "neighborhood.destruction_fraction_100m" in offenders
    assert "neighborhood.neighbors_destroyed_within_100m" in offenders
    assert "dins_construction" in offenders
    assert "inspection" in offenders


def test_payloads_do_not_contain_forbidden_leakage_fields() -> None:
    _require_local_validation_data()
    payloads = []
    payloads.extend(build_payloads(DATA_10, limit=3))
    payloads.extend(build_payloads(DATA_150, limit=3))

    offenders = []
    for payload in payloads:
        offenders.extend(
            f"{payload['building_id']}:{path}"
            for path in find_forbidden_payload_keys(payload)
        )

    assert offenders == []


def test_payload_schema_uses_prefire_or_live_legitimate_sources_only() -> None:
    _require_local_validation_data()
    payload = build_payloads(DATA_150, limit=1)[0]

    assert set(payload) == {
        "building_id",
        "source_row_index",
        "location",
        "fire_event",
        "pre_fire_building",
        "tool_outputs",
        "v12_prior",
        "input_fingerprint",
    }
    assert set(payload["pre_fire_building"]) == {
        "year_built",
        "code_era",
        "structure_type",
        "structural_vulnerability",
        "nsi",
    }
    assert set(payload["tool_outputs"]) == {
        "exposure",
        "terrain",
        "vegetation_fuel",
        "wind",
        "neighborhood_structure",
        "fuel_connectivity",
    }
    assert payload["tool_outputs"]["neighborhood_structure"]["data_source"] == (
        "Microsoft building geometry"
    )
    assert payload["tool_outputs"]["fuel_connectivity"]["status"] == (
        "unknown_not_inferred_from_post_fire_data"
    )
    assert payload["v12_prior"]["framework"] == (
        "DAMAGE = EXPOSURE x VULNERABILITY x CASCADE_MODIFIER"
    )


def test_payload_does_not_copy_non_whitelisted_csv_fields() -> None:
    _require_local_validation_data()
    payload = build_payloads(DATA_150, limit=1)[0]
    key_text = "\n".join(_flatten_keys(payload)).lower()

    copied_csv_leaks = {
        "cal_fire_unit",
        "incident_name",
        "incident_number",
        "defense_actions",
        "roof_combustible",
        "has_combustible_deck",
        "single_pane_windows",
        "combustible_siding",
        "vulnerability_score",
    }
    for field in copied_csv_leaks - SAFE_INPUT_COLUMNS:
        assert field not in key_text
