"""
Tests for the agent module — data-independent unit tests.

Tests prompt construction, schema validation, evaluation logic,
and tool dispatch structure. Does NOT require raster data or API key.
"""

import json
import pytest

from src.agent.schemas import TOOL_DEFINITIONS, AGENT_OUTPUT_SCHEMA
from src.agent.prompt import (
    SYSTEM_PROMPT,
    build_fire_context,
    build_building_context,
    build_user_message,
)
from src.agent.evaluator import (
    evaluate_single_building,
    evaluate_experiment,
    format_experiment_report,
    KNOWN_FAILURE_PATTERNS,
)


# -----------------------------------------------------------------------
# Schema tests
# -----------------------------------------------------------------------

class TestSchemas:
    def test_tool_definitions_count(self):
        """Should have exactly 11 tool definitions (10 physics + NAIP image)."""
        assert len(TOOL_DEFINITIONS) == 11

    def test_tool_definitions_have_required_fields(self):
        for tool in TOOL_DEFINITIONS:
            assert "name" in tool, f"Tool missing 'name'"
            assert "description" in tool, f"Tool {tool.get('name')} missing 'description'"
            assert "input_schema" in tool, f"Tool {tool.get('name')} missing 'input_schema'"

    def test_all_tools_accept_building_id(self):
        """Every tool should accept building_id as required input."""
        for tool in TOOL_DEFINITIONS:
            schema = tool["input_schema"]
            assert "building_id" in schema["properties"], (
                f"Tool {tool['name']} missing building_id input"
            )
            assert "building_id" in schema["required"], (
                f"Tool {tool['name']} should require building_id"
            )

    def test_tool_names_are_unique(self):
        names = [t["name"] for t in TOOL_DEFINITIONS]
        assert len(names) == len(set(names)), "Duplicate tool names"

    def test_expected_tools_present(self):
        names = {t["name"] for t in TOOL_DEFINITIONS}
        expected = {
            "get_distance_to_perimeter",
            "get_terrain_features",
            "get_canopy_cover",
            "get_vegetation_dryness",
            "get_ember_exposure",
            "get_wind_exposure",
            "get_neighborhood",
            "get_cascade_potential",
            "get_fire_zone",
            "get_fixed_formula_score",
            "get_naip_image",
        }
        assert names == expected

    def test_output_schema_required_fields(self):
        required = AGENT_OUTPUT_SCHEMA["required"]
        assert "risk_score" in required
        assert "confidence" in required
        assert "predicted_outcome" in required
        assert "reasoning" in required
        assert "formula_critique" in required
        assert "suggested_weights" in required

    def test_output_schema_is_valid_json_schema(self):
        """Basic check that the schema is well-formed."""
        assert AGENT_OUTPUT_SCHEMA["type"] == "object"
        assert "properties" in AGENT_OUTPUT_SCHEMA
        for field, spec in AGENT_OUTPUT_SCHEMA["properties"].items():
            assert "type" in spec or "enum" in spec, (
                f"Field {field} missing type/enum"
            )


# -----------------------------------------------------------------------
# Prompt tests
# -----------------------------------------------------------------------

class TestPrompt:
    def test_system_prompt_mentions_fixed_weights(self):
        """Agent needs to know the fixed formula weights to critique them."""
        assert "35%" in SYSTEM_PROMPT
        assert "5%" in SYSTEM_PROMPT
        assert "ember" in SYSTEM_PROMPT.lower()

    def test_system_prompt_mentions_ember_underweight(self):
        """Key domain insight should be in the prompt."""
        assert "90%" in SYSTEM_PROMPT
        assert "IBHS" in SYSTEM_PROMPT

    def test_system_prompt_mentions_interactions(self):
        """Agent should reason about factor interactions."""
        assert "interaction" in SYSTEM_PROMPT.lower()

    def test_build_fire_context_default(self):
        ctx = build_fire_context()
        assert "Camp Fire" in ctx
        assert "80" in ctx  # wind speed
        assert "45" in ctx  # wind direction

    def test_build_fire_context_custom(self):
        params = {
            "name": "Test Fire",
            "wind_speed_kmh": 60,
            "wind_direction_deg": 180,
            "peak_spread_rate_kmh": 20,
            "max_spotting_distance_km": 4,
            "total_acres": 10000,
            "structures_destroyed": 500,
            "start_date": "2025-01-01",
            "end_date": "2025-01-15",
        }
        ctx = build_fire_context(params)
        assert "Test Fire" in ctx
        assert "60" in ctx

    def test_build_building_context(self):
        ctx = build_building_context("B001", "Single Family", "123 Main St")
        assert "B001" in ctx
        assert "Single Family" in ctx
        assert "123 Main St" in ctx

    def test_build_user_message_contains_all_parts(self):
        msg = build_user_message("B001", "Commercial", "456 Oak Ave")
        assert "Camp Fire" in msg
        assert "B001" in msg
        assert "Commercial" in msg
        assert "tools" in msg.lower()


# -----------------------------------------------------------------------
# Evaluator tests
# -----------------------------------------------------------------------

class TestEvaluator:
    def _make_result(self, prediction="destroyed", gt_destroyed=True,
                     fixed_score=0.2, agent_score=0.8,
                     reasoning="", formula_critique=""):
        return {
            "building_id": "B001",
            "assessment": {
                "risk_score": agent_score,
                "confidence": "high",
                "predicted_outcome": prediction,
                "top_risk_factors": ["ember_exposure", "cascade_potential"],
                "reasoning": reasoning,
                "formula_critique": formula_critique,
                "suggested_weights": {"ember": 0.4, "cascade": 0.3},
            },
            "ground_truth": {
                "damage": "Destroyed (>50%)" if gt_destroyed else "No Damage",
                "is_destroyed": gt_destroyed,
            },
            "fixed_formula_score": fixed_score,
        }

    def test_correct_prediction_destroyed(self):
        result = self._make_result(prediction="destroyed", gt_destroyed=True)
        evaluation = evaluate_single_building(result)
        assert evaluation["prediction_correct"] is True
        assert evaluation["prediction_score"] == 1.0

    def test_correct_prediction_survived(self):
        result = self._make_result(prediction="survived", gt_destroyed=False,
                                   fixed_score=0.8)
        evaluation = evaluate_single_building(result)
        assert evaluation["prediction_correct"] is True

    def test_wrong_prediction(self):
        result = self._make_result(prediction="survived", gt_destroyed=True)
        evaluation = evaluate_single_building(result)
        assert evaluation["prediction_correct"] is False
        assert evaluation["prediction_score"] == 0.0

    def test_false_negative_detection(self):
        result = self._make_result(
            prediction="destroyed", gt_destroyed=True,
            fixed_score=0.2,  # low score → formula said safe
        )
        evaluation = evaluate_single_building(result)
        assert evaluation["error_type"] == "false_negative"

    def test_false_positive_detection(self):
        result = self._make_result(
            prediction="survived", gt_destroyed=False,
            fixed_score=0.8,  # high score → formula said destroyed
        )
        evaluation = evaluate_single_building(result)
        assert evaluation["error_type"] == "false_positive"

    def test_failure_id_correct_with_keywords(self):
        """Agent reasoning with multiple matching keywords should score CORRECT."""
        result = self._make_result(
            prediction="destroyed", gt_destroyed=True,
            fixed_score=0.2,
            reasoning="The ember exposure is extremely high and spotting probability is 0.75.",
            formula_critique="The fixed formula underweights ember at 5%. "
                           "Firebrand ignition source is the primary mechanism here.",
        )
        evaluation = evaluate_single_building(result)
        assert evaluation["failure_id_label"] == "CORRECT"
        assert evaluation["failure_id_score"] == 1.0

    def test_failure_id_partial(self):
        """One matching pattern should score PARTIAL."""
        result = self._make_result(
            prediction="destroyed", gt_destroyed=True,
            fixed_score=0.2,
            reasoning="The ember probability is high and this building faces spotting risk.",
            formula_critique="The weights should be adjusted.",
        )
        evaluation = evaluate_single_building(result)
        assert evaluation["failure_id_label"] == "PARTIAL"
        assert evaluation["failure_id_score"] == 0.5

    def test_failure_id_incorrect(self):
        """No matching keywords should score INCORRECT."""
        result = self._make_result(
            prediction="destroyed", gt_destroyed=True,
            fixed_score=0.2,
            reasoning="This building is at moderate risk.",
            formula_critique="The formula seems reasonable.",
        )
        evaluation = evaluate_single_building(result)
        assert evaluation["failure_id_label"] == "INCORRECT"
        assert evaluation["failure_id_score"] == 0.0

    def test_experiment_evaluation_success(self):
        """7+/10 correct should meet success criteria."""
        results = []
        # 8 correct
        for i in range(8):
            results.append(self._make_result(
                prediction="destroyed", gt_destroyed=True,
                fixed_score=0.2,
                reasoning="Ember exposure is very high with spotting probability above threshold. "
                         "Cascade from adjacent structures amplifies risk via radiant heat from structure fires.",
                formula_critique="Ember and cascade underweighted. "
                               "Distance overweight dominant factor masks the real ignition source mechanism.",
            ))
            results[-1]["building_id"] = f"B{i+1:03d}"
        # 2 incorrect
        for i in range(2):
            results.append(self._make_result(
                prediction="survived", gt_destroyed=True,
                fixed_score=0.2,
                reasoning="Moderate risk.",
                formula_critique="Formula seems ok.",
            ))
            results[-1]["building_id"] = f"B{i+9:03d}"

        summary = evaluate_experiment(results)
        assert summary["success_criteria_met"] is True

    def test_experiment_evaluation_failure(self):
        """<7/10 correct should not meet success criteria."""
        results = []
        # 5 correct
        for i in range(5):
            results.append(self._make_result(
                prediction="destroyed", gt_destroyed=True,
                fixed_score=0.2,
                reasoning="Ember exposure and spotting are extreme. Firebrand ignition is the driver.",
                formula_critique="Distance is too dominant, ember underweighted as ignition source.",
            ))
            results[-1]["building_id"] = f"B{i+1:03d}"
        # 5 incorrect
        for i in range(5):
            results.append(self._make_result(
                prediction="survived", gt_destroyed=True,
                fixed_score=0.2,
                reasoning="Moderate risk.",
                formula_critique="Formula seems ok.",
            ))
            results[-1]["building_id"] = f"B{i+6:03d}"

        summary = evaluate_experiment(results)
        assert summary["success_criteria_met"] is False

    def test_format_report_has_sections(self):
        result = self._make_result(
            reasoning="Ember exposure high with spotting. Firebrand ignition primary source.",
            formula_critique="Ember underweighted. Distance overweight dominant.",
        )
        summary = evaluate_experiment([result])
        report = format_experiment_report(summary)
        assert "Dimension 1" in report
        assert "Dimension 2" in report
        assert "SUCCESS" in report

    def test_known_failure_patterns_are_defined(self):
        assert len(KNOWN_FAILURE_PATTERNS) >= 5
        for name, pattern in KNOWN_FAILURE_PATTERNS.items():
            assert "description" in pattern
            assert "keywords" in pattern
            assert len(pattern["keywords"]) >= 2
            assert "applies_to" in pattern
