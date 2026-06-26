"""
Tests for the NAIP zero-shot vulnerability extraction contract.

Covers the output schema shape, the dependency-free validator (valid and
invalid cases), prompt rendering, and the no-leakage / roof-inferability
guarantees. Data-independent: no rasters, no API key.
"""

import pytest

from src.agent.schemas import (
    NAIP_VULN_VISION_SCHEMA,
    VISION_FEATURE_GROUPS,
    validate_vision_output,
)
from src.agent.vision_prompt import (
    VISION_SYSTEM_PROMPT,
    build_vision_extraction_prompt,
)


# Six required feature groups per the approved plan.
EXPECTED_GROUPS = [
    "defensible_space",
    "roof",
    "structure_separation",
    "vegetation_proximity",
    "access",
    "image_quality",
]


def _valid_output():
    """A minimal fully-valid extraction object."""
    return {
        "defensible_space": {"rating": "high"},
        "roof": {"roof_inferable": False, "material": "not_inferable"},
        "structure_separation": {"rating": "moderate"},
        "vegetation_proximity": {"rating": "low"},
        "access": {"rating": "moderate"},
        "image_quality": {"rating": "good"},
        "confidence": "medium",
        "limitations": ["roof material not resolvable at 1m"],
    }


# -----------------------------------------------------------------------
# Schema shape
# -----------------------------------------------------------------------

class TestSchema:
    def test_top_level_is_object(self):
        assert NAIP_VULN_VISION_SCHEMA["type"] == "object"
        assert "properties" in NAIP_VULN_VISION_SCHEMA

    def test_feature_groups_present(self):
        props = NAIP_VULN_VISION_SCHEMA["properties"]
        for group in EXPECTED_GROUPS:
            assert group in props, f"missing feature group {group}"
            assert props[group]["type"] == "object", (
                f"feature group {group} should be a nested object"
            )

    def test_feature_group_constant_matches(self):
        assert VISION_FEATURE_GROUPS == EXPECTED_GROUPS

    def test_required_keys(self):
        required = NAIP_VULN_VISION_SCHEMA["required"]
        for group in EXPECTED_GROUPS:
            assert group in required
        assert "confidence" in required
        assert "limitations" in required

    def test_confidence_enum(self):
        conf = NAIP_VULN_VISION_SCHEMA["properties"]["confidence"]
        assert conf["enum"] == ["low", "medium", "high"]

    def test_limitations_is_array(self):
        lim = NAIP_VULN_VISION_SCHEMA["properties"]["limitations"]
        assert lim["type"] == "array"
        assert lim["items"]["type"] == "string"

    def test_roof_inferability_handling(self):
        roof = NAIP_VULN_VISION_SCHEMA["properties"]["roof"]
        roof_props = roof["properties"]
        assert "roof_inferable" in roof_props
        assert roof_props["roof_inferable"]["type"] == "boolean"
        # Material must permit a "not_inferable" answer.
        assert "not_inferable" in roof_props["material"]["enum"]
        assert "roof_inferable" in roof["required"]

    def test_extraction_notes_is_optional_string(self):
        props = NAIP_VULN_VISION_SCHEMA["properties"]
        assert props["extraction_notes"]["type"] == "string"
        assert "extraction_notes" not in NAIP_VULN_VISION_SCHEMA["required"]


# -----------------------------------------------------------------------
# Validator
# -----------------------------------------------------------------------

class TestValidator:
    def test_valid_output_returns_no_errors(self):
        assert validate_vision_output(_valid_output()) == []

    def test_empty_dict_reports_missing_required(self):
        errors = validate_vision_output({})
        assert errors  # non-empty
        # Every required key should be flagged.
        joined = " ".join(errors)
        for key in NAIP_VULN_VISION_SCHEMA["required"]:
            assert key in joined

    def test_non_dict_returns_single_error(self):
        errors = validate_vision_output(["not", "a", "dict"])
        assert len(errors) == 1
        assert "dict" in errors[0]

    def test_non_dict_none(self):
        assert validate_vision_output(None)  # non-empty error list

    def test_bad_confidence_enum(self):
        obj = _valid_output()
        obj["confidence"] = "very-high"
        errors = validate_vision_output(obj)
        assert any("confidence" in e for e in errors)

    def test_limitations_must_be_list(self):
        obj = _valid_output()
        obj["limitations"] = "not a list"
        errors = validate_vision_output(obj)
        assert any("limitations" in e for e in errors)

    def test_limitations_items_must_be_strings(self):
        obj = _valid_output()
        obj["limitations"] = ["ok", 123]
        errors = validate_vision_output(obj)
        assert any("limitations[1]" in e for e in errors)

    def test_feature_group_must_be_object(self):
        obj = _valid_output()
        obj["roof"] = "shingle"
        errors = validate_vision_output(obj)
        assert any("roof" in e for e in errors)

    def test_feature_group_required_nested_key(self):
        obj = _valid_output()
        obj["defensible_space"] = {"notes": "missing rating"}
        errors = validate_vision_output(obj)
        assert any("defensible_space.rating" in e for e in errors)

    def test_extraction_notes_must_be_string(self):
        obj = _valid_output()
        obj["extraction_notes"] = {"not": "a string"}
        errors = validate_vision_output(obj)
        assert any("extraction_notes" in e for e in errors)

    def test_empty_limitations_list_is_valid(self):
        obj = _valid_output()
        obj["limitations"] = []
        assert validate_vision_output(obj) == []


# -----------------------------------------------------------------------
# Prompt rendering
# -----------------------------------------------------------------------

class TestPromptRendering:
    def test_user_prompt_includes_building_id(self):
        prompt = build_vision_extraction_prompt("B001")
        assert "B001" in prompt

    def test_user_prompt_mentions_naip(self):
        prompt = build_vision_extraction_prompt("B001")
        assert "NAIP" in prompt

    def test_user_prompt_includes_feature_names(self):
        prompt = build_vision_extraction_prompt("B001")
        for group in EXPECTED_GROUPS:
            assert group in prompt, f"prompt missing feature group {group}"

    def test_user_prompt_includes_crop_descriptor(self):
        prompt = build_vision_extraction_prompt("B001", crop_descriptor="tile_2018_42")
        assert "tile_2018_42" in prompt

    def test_user_prompt_works_without_building_id(self):
        prompt = build_vision_extraction_prompt()
        assert "NAIP" in prompt
        assert "Building under analysis" in prompt

    def test_system_prompt_lists_feature_groups(self):
        for group in EXPECTED_GROUPS:
            assert group in VISION_SYSTEM_PROMPT

    def test_system_prompt_confidence_levels(self):
        for level in ("low", "medium", "high"):
            assert level in VISION_SYSTEM_PROMPT


# -----------------------------------------------------------------------
# No-leakage and resolution-honesty guarantees
# -----------------------------------------------------------------------

class TestNoLeakageAndHonesty:
    def test_system_prompt_forbids_outcome_prediction(self):
        lowered = VISION_SYSTEM_PROMPT.lower()
        assert "do not predict" in lowered
        assert "survival" in lowered or "survive" in lowered
        assert "damage" in lowered

    def test_system_prompt_no_fire_knowledge(self):
        lowered = VISION_SYSTEM_PROMPT.lower()
        assert "pre-fire" in lowered
        assert "perimeter" in lowered  # explicitly disclaimed
        assert "weather" in lowered

    def test_system_prompt_resolution_honesty(self):
        lowered = VISION_SYSTEM_PROMPT.lower()
        assert "not_inferable" in lowered
        assert "unknown" in lowered
        assert "limitations" in lowered

    def test_roof_inferability_wording(self):
        lowered = VISION_SYSTEM_PROMPT.lower()
        assert "roof_inferable" in lowered
        assert "material" in lowered
        assert "not_inferable" in lowered

    def test_user_prompt_forbids_outcome_prediction(self):
        prompt = build_vision_extraction_prompt("B001").lower()
        assert "do not predict" in prompt
        assert "not_inferable" in prompt

    def test_user_prompt_has_no_fire_event_context(self):
        # The user prompt must not smuggle in fire/event specifics.
        prompt = build_vision_extraction_prompt("B001").lower()
        for banned in ("camp fire", "wind", "perimeter", "destroyed", "spread rate"):
            assert banned not in prompt, f"user prompt leaked event context: {banned}"
