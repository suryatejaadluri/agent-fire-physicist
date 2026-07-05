from __future__ import annotations

from scripts.run_openrouter_evidence_pack import (
    VARIANT_SPECS,
    build_variant_prompt,
    execute_variant_evidence_pack,
    extract_model_json,
    select_payload_slice,
)
from src.agent.orchestrator import MANDATORY_EVIDENCE_TOOLS


class _FakeToolkit:
    def dispatch_dict(self, tool_name: str, tool_input: dict[str, str]) -> dict[str, object]:
        return {
            "tool_name": tool_name,
            "building_id": tool_input["building_id"],
            "distance_to_edge_m": -123.4,
            "inside_perimeter": True,
        }


def _payload() -> dict[str, object]:
    return {
        "building_id": "207383",
        "source_row_index": 0,
        "location": {"lat": 39.0, "lon": -121.0},
        "fire_event": {"name": "Camp Fire"},
        "pre_fire_building": {"structure_type": "unknown"},
        "v12_prior": {"probability_after_gates": 0.42},
        "input_fingerprint": "fingerprint",
    }


def test_round1_variants_are_distinct_designs() -> None:
    variants = ["round1_gate_matrix", "round1_counterevidence", "round1_cascade_first"]

    assert len({VARIANT_SPECS[name]["instructions"] for name in variants}) == 3
    assert len({tuple(VARIANT_SPECS[name]["tool_order"]) for name in variants}) == 3


def test_round2_variants_keep_tool_order_and_change_reasoning_design() -> None:
    variants = [
        "round2_calibrated_gates",
        "round2_structured_uncertainty",
        "round2_self_consistency",
    ]

    assert len({VARIANT_SPECS[name]["instructions"] for name in variants}) == 3
    assert all(VARIANT_SPECS[name]["tool_order"] == MANDATORY_EVIDENCE_TOOLS for name in variants)


def test_variant_prompts_and_tool_orders_are_receiptable() -> None:
    payload = _payload()
    toolkit = _FakeToolkit()

    frozen_calls = execute_variant_evidence_pack(payload, toolkit, "frozen")
    cascade_calls = execute_variant_evidence_pack(payload, toolkit, "round1_cascade_first")
    frozen_prompt = build_variant_prompt(payload, frozen_calls, "frozen")
    cascade_prompt = build_variant_prompt(payload, cascade_calls, "round1_cascade_first")

    assert [call["tool_name"] for call in frozen_calls] == MANDATORY_EVIDENCE_TOOLS
    assert [call["tool_name"] for call in cascade_calls] == VARIANT_SPECS[
        "round1_cascade_first"
    ]["tool_order"]
    assert frozen_prompt != cascade_prompt
    assert "post-fire outcomes" in cascade_prompt
    assert "executed_tool_transcript" in cascade_prompt


def test_round2_variant_prompt_is_not_an_order_variant() -> None:
    payload = _payload()
    toolkit = _FakeToolkit()

    frozen_calls = execute_variant_evidence_pack(payload, toolkit, "frozen")
    calibrated_calls = execute_variant_evidence_pack(payload, toolkit, "round2_calibrated_gates")
    calibrated_prompt = build_variant_prompt(payload, calibrated_calls, "round2_calibrated_gates")

    assert [call["tool_name"] for call in calibrated_calls] == [
        call["tool_name"] for call in frozen_calls
    ]
    assert "Per-gate calibrated physics ledger" in calibrated_prompt
    assert "No fuel, no fire" in calibrated_prompt


def test_extract_model_json_accepts_first_complete_object() -> None:
    parsed = extract_model_json('{"action":"final","damage_probability":0.4}\nNote: done.')

    assert parsed == {"action": "final", "damage_probability": 0.4}


def test_select_payload_slice_uses_source_row_indices() -> None:
    payloads = [
        {"source_row_index": 0, "building_id": "a"},
        {"source_row_index": 4, "building_id": "b"},
        {"source_row_index": 9, "building_id": "c"},
    ]

    selected = select_payload_slice(payloads, start_index=4, end_index=10)

    assert [payload["building_id"] for payload in selected] == ["b", "c"]
