"""
Agent runner: execute the LLM agent on a single building.

Uses Anthropic's tool use API to let the agent call physics tools,
then collects the structured assessment.
"""

import json
import logging
import os
from pathlib import Path

from anthropic import Anthropic

from src.agent.prompt import SYSTEM_PROMPT, build_user_message
from src.agent.schemas import TOOL_DEFINITIONS, AGENT_OUTPUT_SCHEMA
from src.agent.tools import PhysicsToolkit, BuildingRecord

logger = logging.getLogger(__name__)

# Default model — Sonnet for cost efficiency in experiments
DEFAULT_MODEL = "claude-sonnet-4-6-20250514"
MAX_TOOL_ROUNDS = 12  # Agent should call ~10 tools, allow some buffer


def run_agent_on_building(
    toolkit: PhysicsToolkit,
    building: BuildingRecord,
    model: str = None,
    fire_params: dict = None,
) -> dict:
    """
    Run the LLM agent on a single building and return structured assessment.

    Args:
        toolkit: Pre-loaded PhysicsToolkit with rasters and building registry.
        building: The building to analyze.
        model: Anthropic model ID (default: Sonnet).
        fire_params: Fire event parameters (default: Camp Fire).

    Returns:
        Dict with agent assessment + metadata:
        {
            "building_id": str,
            "assessment": {<AGENT_OUTPUT_SCHEMA fields>},
            "tool_calls": [{"tool": str, "result": str}, ...],
            "total_tokens": int,
            "model": str,
        }
    """
    model = model or DEFAULT_MODEL
    client = Anthropic()  # Uses ANTHROPIC_API_KEY env var

    # Build the user message
    user_message = build_user_message(
        building_id=building.building_id,
        structure_type=building.structure_type,
        address=building.address,
        fire_params=fire_params,
    )

    messages = [{"role": "user", "content": user_message}]
    tool_call_log = []
    total_input_tokens = 0
    total_output_tokens = 0

    # Agentic loop: let the agent call tools until it produces a final response
    for round_num in range(MAX_TOOL_ROUNDS):
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        total_input_tokens += response.usage.input_tokens
        total_output_tokens += response.usage.output_tokens

        # Check if the agent is done (no more tool calls)
        if response.stop_reason == "end_turn":
            # Extract the text response
            text_blocks = [
                b.text for b in response.content if b.type == "text"
            ]
            final_text = "\n".join(text_blocks)
            break

        # Process tool calls
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input
                tool_id = block.id

                logger.info(
                    f"  [{building.building_id}] Tool call: {tool_name}"
                )

                result_str = toolkit.dispatch(tool_name, tool_input)
                tool_call_log.append({
                    "tool": tool_name,
                    "input": tool_input,
                    "result": result_str,
                })

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": result_str,
                })

        # Add assistant response and tool results to conversation
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

    else:
        # Hit max rounds without final response
        logger.warning(
            f"  [{building.building_id}] Hit max tool rounds ({MAX_TOOL_ROUNDS})"
        )
        final_text = ""

    # Parse the structured assessment from the final text
    assessment = _parse_assessment(final_text)

    return {
        "building_id": building.building_id,
        "assessment": assessment,
        "tool_calls": tool_call_log,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
        "total_tokens": total_input_tokens + total_output_tokens,
        "model": model,
        "rounds": len(tool_call_log),
    }


def _parse_assessment(text: str) -> dict:
    """
    Extract the JSON assessment from the agent's final text response.

    The agent should return a JSON object. We try to parse it,
    falling back to extracting JSON from markdown code blocks.
    """
    if not text:
        return {"error": "No response from agent"}

    # Try direct JSON parse
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try extracting from ```json ... ``` blocks
    import re
    json_match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass

    # Try finding any {...} block
    brace_match = re.search(r"\{.*\}", text, re.DOTALL)
    if brace_match:
        try:
            return json.loads(brace_match.group(0))
        except json.JSONDecodeError:
            pass

    # Last resort: return the raw text
    return {
        "error": "Could not parse structured JSON from agent response",
        "raw_text": text[:2000],
    }


def run_phase0_experiment(
    toolkit: PhysicsToolkit,
    buildings: list[BuildingRecord],
    model: str = None,
    fire_params: dict = None,
) -> list[dict]:
    """
    Run the agent on all Phase 0 buildings and collect results.

    Args:
        toolkit: Pre-loaded PhysicsToolkit.
        buildings: List of 10 edge-case buildings.
        model: Anthropic model ID.
        fire_params: Fire event parameters.

    Returns:
        List of result dicts, one per building.
    """
    results = []
    total_cost = 0.0

    for i, building in enumerate(buildings):
        logger.info(
            f"\n{'='*60}\n"
            f"Building {i+1}/{len(buildings)}: {building.building_id}\n"
            f"Ground truth: {'DESTROYED' if building.gt_is_destroyed else 'SURVIVED'}\n"
            f"Fixed formula score: {building.fixed_formula_score:.4f}\n"
            f"{'='*60}"
        )

        result = run_agent_on_building(
            toolkit, building, model=model, fire_params=fire_params
        )

        # Estimate cost (Sonnet pricing: $3/M input, $15/M output)
        input_cost = result["total_input_tokens"] * 3.0 / 1_000_000
        output_cost = result["total_output_tokens"] * 15.0 / 1_000_000
        result["estimated_cost_usd"] = round(input_cost + output_cost, 4)
        total_cost += result["estimated_cost_usd"]

        # Add ground truth for evaluation
        result["ground_truth"] = {
            "damage": building.gt_damage,
            "is_destroyed": building.gt_is_destroyed,
        }
        result["fixed_formula_score"] = building.fixed_formula_score

        results.append(result)

        logger.info(
            f"  Agent prediction: {result['assessment'].get('predicted_outcome', 'N/A')}\n"
            f"  Agent risk score: {result['assessment'].get('risk_score', 'N/A')}\n"
            f"  Tool calls: {result['rounds']}\n"
            f"  Cost: ${result['estimated_cost_usd']:.4f}"
        )

    logger.info(f"\nTotal experiment cost: ${total_cost:.4f}")
    return results
