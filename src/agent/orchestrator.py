"""Leak-free R4 Fire Physicist orchestrator."""

from __future__ import annotations

import argparse
import json
import os
import signal
import shlex
import shutil
import subprocess
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from src import receipts
from src.features import build_payloads, find_forbidden_payload_keys
from src.agent.system_prompt import SYSTEM_PROMPT
from src.agent.tools import BuildingRecord, PhysicsToolkit
from src.data_paths import resolve_data_path
from src.engine.neighborhood import compute_neighborhood_features
from src.spatial.analysis import load_fire_perimeter
from src.validation.metrics import precision_at_k

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = "openai/gpt-5.5"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
R4_MANIFEST = PROJECT_ROOT / "data" / "MANIFEST-r4.sha256"
DEFAULT_PROVIDER = "openclaw"

TOOL_LOOP_PROMPT_VERSION = "r4-tool-loop-v2-evidence-pack"
TOOL_LOOP_INSTRUCTIONS = """You are operating inside a tool loop.

You must inspect the building by calling at least one available physics tool before
you make a final judgment. Prefer the tools whose returned values are needed for
the v12 framework: distance/fire zone, fuel/vegetation, wind, terrain, ember, and
neighborhood/cascade. Do not use post-fire labels or infer from outcomes.

At each turn return exactly one JSON object and no markdown.

To call a tool:
{"action":"tool","tool_name":"get_distance_to_perimeter","building_id":"...","reason":"why this value is needed"}

To finish after tools have returned:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","reasoning":"cite the specific tool-returned values that drove the answer","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}

The final reasoning must explicitly cite numeric or boolean values returned by
the tools so the receipt can show that tool outputs influenced the answer.
"""

EVIDENCE_PACK_INSTRUCTIONS = """You are operating after the harness has executed
a fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer from
post-fire outcomes.

Use the v12 frame:
DAMAGE = EXPOSURE x VULNERABILITY x CASCADE_MODIFIER.

Reasoning scaffold:
1. Start from the deterministic v12 prior in the payload.
2. Apply hard negative evidence only when the returned tools support it:
   outside perimeter plus very low NDVI (<0.25) caps risk near 0.20.
3. Apply sustained-exposure evidence when returned tools support it:
   buildings deep inside the perimeter (more than 3000m inside), or inside with
   very high ember/wind/canopy exposure, should not be treated as low risk merely
   because one component is uncertain.
4. Account for vulnerability and cascade: mobile homes and tight structure
   spacing increase risk; infrastructure/non-combustible evidence and isolated
   spacing reduce risk.
5. If evidence conflicts, explain the conflict and choose the probability that
   best reflects exposure, vulnerability, and cascade together.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
"""

TOOL_DESCRIPTIONS = {
    "get_distance_to_perimeter": "Signed distance to Camp Fire perimeter and inside/outside flag.",
    "get_terrain_features": "DEM-derived elevation, slope, aspect, terrain class, wind acceleration.",
    "get_canopy_cover": "NLCD canopy cover percent.",
    "get_vegetation_dryness": "Pre-fire Sentinel-2 NDVI and dryness score.",
    "get_fuel_model": "LANDFIRE fuel model and non-burnable class flag.",
    "get_ember_exposure": "Ember probability zone using perimeter distance and wind.",
    "get_wind_exposure": "Wind exposure and effective wind speed.",
    "get_neighborhood": "Structure spacing and density within ignition/cascade radii.",
    "get_cascade_potential": "Structure-to-structure cascade potential.",
    "get_fire_zone": "Fire exposure zone classification from distance and wind.",
}

MANDATORY_EVIDENCE_TOOLS = [
    "get_distance_to_perimeter",
    "get_fire_zone",
    "get_vegetation_dryness",
    "get_canopy_cover",
    "get_fuel_model",
    "get_ember_exposure",
    "get_wind_exposure",
    "get_terrain_features",
    "get_neighborhood",
    "get_cascade_potential",
]


@dataclass(frozen=True)
class HarnessRunConfig:
    """One harness run's model/prompt/toolset/temperature (ADR-001 decision 7).

    Every default is exactly the value this module used to hard-code, so
    ``HarnessRunConfig()`` reproduces the frozen R4 harness bit-for-bit and a
    variant study constructs a config instead of rewriting orchestrator code.
    """

    model: str = DEFAULT_MODEL
    temperature: float = 0.0
    provider: str = DEFAULT_PROVIDER
    tool_loop_mode: str = "react"
    prompt_version: str = TOOL_LOOP_PROMPT_VERSION
    system_prompt: str = SYSTEM_PROMPT
    tool_loop_instructions: str = TOOL_LOOP_INSTRUCTIONS
    evidence_pack_instructions: str = EVIDENCE_PACK_INSTRUCTIONS
    tool_descriptions: Mapping[str, str] = field(
        default_factory=lambda: dict(TOOL_DESCRIPTIONS)
    )
    mandatory_evidence_tools: tuple[str, ...] = tuple(MANDATORY_EVIDENCE_TOOLS)
    max_tool_turns: int = 8
    max_parse_turns: int = 2


DEFAULT_HARNESS_CONFIG = HarnessRunConfig()


class AgentRuntimeError(RuntimeError):
    """Raised when live agent execution is unavailable or invalid."""


def _json_dumps(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, default=str)


# Shared receipt plumbing (src/receipts.py); the underscore aliases stay because
# variant-study scripts import them from this module.
_sha256_file = receipts.sha256_file
_sha256_text = receipts.sha256_text
_git_commit = receipts.git_commit


def verify_r4_inputs(manifest: Path = R4_MANIFEST) -> str:
    """Verify the R4 product inputs against the locked manifest at run start.

    R4 receipts are only re-derivable if the exact input bytes are pinned, so
    the harness checks every product input against ``data/MANIFEST-r4.sha256``
    before doing any work.

    Returns:
        "verified" -- every manifest input is present and its sha256 matches.
        "skipped"  -- the manifest or its inputs are absent in this checkout
                      (e.g. a data-less CI runner), or the skip env var is set.

    Raises:
        AgentRuntimeError -- an input is present but its hash does not match, so
        the run must not proceed and emit a receipt over drifted inputs.

    Set ``R4_SKIP_MANIFEST_VERIFY=1`` to force-skip. This mirrors the report-only
    posture of the GitHub CI workflows: the data-less runner skips, while the
    full hash gate runs on the Mac Mini review gate.
    """
    if os.environ.get("R4_SKIP_MANIFEST_VERIFY") == "1":
        print("R4 manifest verification skipped (R4_SKIP_MANIFEST_VERIFY=1)")
        return "skipped"
    if not manifest.exists():
        print(f"R4 manifest verification skipped: {manifest.name} absent")
        return "skipped"

    entries = receipts.parse_manifest(manifest)
    missing = [entry.path for entry in entries if not entry.absolute_path.exists()]
    if missing:
        print(
            "R4 manifest verification skipped: "
            f"{len(missing)}/{len(entries)} product input(s) absent in this checkout"
        )
        return "skipped"

    mismatched = [
        entry.path for entry in entries if receipts.sha256_file(entry.absolute_path) != entry.sha256
    ]
    if mismatched:
        raise AgentRuntimeError(
            "R4 product inputs failed manifest verification (hash mismatch): "
            + ", ".join(mismatched)
        )
    print(f"R4 manifest verified: {len(entries)} product inputs match {manifest.name}")
    return "verified"


def _relative_to_project(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(resolved)


def _extract_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            return json.loads(text[start:end])
    raise AgentRuntimeError("Model response did not contain parseable JSON")


def _normalize_judgment(raw: dict[str, Any], prior_probability: float) -> dict[str, Any]:
    probability = raw.get("damage_probability", raw.get("risk_score", prior_probability))
    try:
        probability = float(probability)
    except (TypeError, ValueError):
        probability = prior_probability
    probability = min(1.0, max(0.0, probability))
    predicted = raw.get("predicted_outcome") or ("destroyed" if probability >= 0.5 else "survived")
    if predicted not in {"destroyed", "survived"}:
        predicted = "destroyed" if probability >= 0.5 else "survived"
    return {
        "damage_probability": round(probability, 4),
        "predicted_outcome": predicted,
        "confidence": raw.get("confidence", "low"),
        "reasoning": raw.get("reasoning", ""),
        "key_factors": raw.get("key_factors", []),
        "applied_gates": raw.get("applied_gates", []),
        "uncertainty": raw.get("uncertainty", ""),
    }


def prompt_text(config: HarnessRunConfig | None = None) -> str:
    cfg = config or DEFAULT_HARNESS_CONFIG
    return cfg.system_prompt + "\n\n" + cfg.tool_loop_instructions


def evidence_pack_prompt_text(config: HarnessRunConfig | None = None) -> str:
    cfg = config or DEFAULT_HARNESS_CONFIG
    return cfg.system_prompt + "\n\n" + cfg.evidence_pack_instructions


def config_hash(config: dict[str, Any]) -> str:
    return _sha256_text(json.dumps(config, sort_keys=True, separators=(",", ":"), default=str))


def _score_label(metrics: dict[str, Any] | None) -> str | None:
    if not metrics or metrics.get("n") is None:
        return None
    return f"{_accuracy_count(metrics)}/{metrics.get('n')}"


def _benchmark_context(runs: dict[str, Any]) -> dict[str, Any]:
    v12_metrics = runs.get("v12_prior_edge10_computed")
    return {
        "v12_prior_edge10_reference": {
            "source": "computed_from_current_edge10_payloads_and_ground_truth",
            "score": _score_label(v12_metrics),
            "auc": v12_metrics.get("auc") if v12_metrics else None,
            "p_at_20": v12_metrics.get("p_at_20") if v12_metrics else None,
        },
        "historical_april_context": {
            "status": "omitted_from_executable_metrics",
            "note": (
                "Historical April numbers are contaminated context only and are not "
                "written into claim-proof receipts. Current receipt metrics are "
                "computed from the included payloads, traces, and ground truth."
            ),
        },
    }


def _safe_agent_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Payload visible to the model before it asks tools.

    The deterministic prior is shown as the baseline to beat, but precomputed
    tool_outputs are withheld so the model must call the live tool loop.
    """
    return {
        "building_id": payload["building_id"],
        "source_row_index": payload["source_row_index"],
        "location": payload["location"],
        "fire_event": payload["fire_event"],
        "pre_fire_building": payload["pre_fire_building"],
        "v12_prior": payload["v12_prior"],
        "input_fingerprint": payload["input_fingerprint"],
    }


def _extract_numeric_and_bool_markers(value: Any) -> list[str]:
    markers: list[str] = []
    if isinstance(value, bool):
        markers.append(str(value).lower())
    elif isinstance(value, int | float):
        if np.isfinite(float(value)):
            markers.append(str(value))
            markers.append(f"{float(value):.1f}")
            markers.append(f"{float(value):.2f}")
            markers.append(f"{float(value):.3f}")
            markers.append(f"{float(value):.4f}")
    elif isinstance(value, dict):
        for child in value.values():
            markers.extend(_extract_numeric_and_bool_markers(child))
    elif isinstance(value, list):
        for child in value:
            markers.extend(_extract_numeric_and_bool_markers(child))
    return sorted({marker for marker in markers if marker not in {"0.0", "0.00", "0.000", "0.0000"}})


def cited_tool_markers(tool_calls: list[dict[str, Any]], judgment: dict[str, Any]) -> list[str]:
    final_text = json.dumps(judgment, sort_keys=True, default=str).lower()
    markers: list[str] = []
    for call in tool_calls:
        for marker in _extract_numeric_and_bool_markers(call.get("result", {})):
            if marker.lower() in final_text:
                markers.append(marker)
    return sorted(set(markers))


def _extract_openclaw_text(response: dict[str, Any]) -> str:
    outputs = response.get("outputs") or []
    texts = [str(item.get("text", "")) for item in outputs if isinstance(item, dict)]
    return "\n".join(text for text in texts if text).strip()


def call_openclaw_model(prompt: str, model: str, retries: int = 2) -> tuple[str, dict[str, Any]]:
    """Run one model turn through the configured OpenClaw/Codex subscription path."""
    command = [
        "openclaw",
        "infer",
        "model",
        "run",
        "--gateway",
        "--json",
        "--model",
        model,
        "--prompt",
        prompt,
    ]
    attempts = []
    last_error = ""
    for attempt in range(1, retries + 2):
        started = time.time()
        completed = subprocess.run(
            command,
            cwd=PROJECT_ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=180,
            check=False,
        )
        elapsed = time.time() - started
        attempts.append(
            {
                "attempt": attempt,
                "returncode": completed.returncode,
                "elapsed_seconds": round(elapsed, 3),
                "stderr_tail": completed.stderr[-1000:],
            }
        )
        if completed.returncode != 0:
            last_error = completed.stderr[:1000]
            stderr_lower = completed.stderr.lower()
            retryable_gateway_error = any(
                marker in stderr_lower
                for marker in (
                    "gateway timeout",
                    "gateway closed",
                    "abnormal closure",
                    "gateway not yet ready",
                )
            )
            if retryable_gateway_error and attempt <= retries + 1:
                continue
            raise AgentRuntimeError("OpenClaw model run failed: " + last_error)
        try:
            response_json = json.loads(completed.stdout)
        except json.JSONDecodeError as exc:
            raise AgentRuntimeError(
                "OpenClaw model run returned non-JSON output: " + completed.stdout[:1000]
            ) from exc
        text = _extract_openclaw_text(response_json)
        metadata = {
            "provider": response_json.get("provider"),
            "requested_model": model,
            "actual_model": response_json.get("model"),
            "transport": response_json.get("transport"),
            "capability": response_json.get("capability"),
            "elapsed_seconds": round(elapsed, 3),
            "command": " ".join(shlex.quote(part) for part in command[:8] + ["<prompt>"]),
            "stderr": completed.stderr[-2000:],
            "attempts": attempts,
        }
        return text, metadata
    raise AgentRuntimeError("OpenClaw model run failed: " + last_error)


def parse_action(text: str) -> dict[str, Any]:
    return _extract_json(text)


def build_turn_prompt(
    payload: dict[str, Any],
    available_tools: list[str],
    tool_calls: list[dict[str, Any]],
    parse_error: str | None = None,
    config: HarnessRunConfig | None = None,
) -> str:
    cfg = config or DEFAULT_HARNESS_CONFIG
    transcript = [
        {
            "turn": call["turn"],
            "tool_name": call["tool_name"],
            "reason": call.get("reason"),
            "result": call["result"],
        }
        for call in tool_calls
    ]
    body = {
        "task": "Assess one building using the tool loop.",
        "allowed_tools": [
            {"name": name, "description": cfg.tool_descriptions.get(name, "")}
            for name in available_tools
        ],
        "building_payload_without_tool_outputs": _safe_agent_payload(payload),
        "tool_call_transcript": transcript,
        "parse_error_to_fix": parse_error,
    }
    return prompt_text(cfg) + "\n\n" + _json_dumps(body)


def build_evidence_pack_prompt(
    payload: dict[str, Any],
    tool_calls: list[dict[str, Any]],
    parse_error: str | None = None,
    config: HarnessRunConfig | None = None,
) -> str:
    cfg = config or DEFAULT_HARNESS_CONFIG
    body = {
        "task": "Assess one building from the executed leak-free physics evidence pack.",
        "building_payload_without_precomputed_tool_outputs": _safe_agent_payload(payload),
        "executed_tool_transcript": [
            {
                "tool_name": call["tool_name"],
                "tool_input": call["tool_input"],
                "result": call["result"],
            }
            for call in tool_calls
        ],
        "parse_error_to_fix": parse_error,
    }
    return evidence_pack_prompt_text(cfg) + "\n\n" + _json_dumps(body)


def execute_evidence_pack(
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    config: HarnessRunConfig | None = None,
) -> list[dict[str, Any]]:
    cfg = config or DEFAULT_HARNESS_CONFIG
    tool_calls = []
    for turn, tool_name in enumerate(cfg.mandatory_evidence_tools, start=1):
        tool_input = {"building_id": payload["building_id"]}
        result = toolkit.dispatch_dict(tool_name, tool_input)
        tool_calls.append(
            {
                "turn": turn,
                "tool_name": tool_name,
                "tool_input": tool_input,
                "reason": "mandatory_evidence_pack",
                "result": result,
            }
        )
    return tool_calls


def tool_schema_receipt(
    tool_names: list[str],
    config: HarnessRunConfig | None = None,
) -> list[dict[str, Any]]:
    cfg = config or DEFAULT_HARNESS_CONFIG
    return [
        {
            "name": name,
            "description": cfg.tool_descriptions.get(name, ""),
            "parameters": {
                "type": "object",
                "properties": {
                    "building_id": {
                        "type": "string",
                        "description": "Leak-free building id from the current payload.",
                    }
                },
                "required": ["building_id"],
                "additionalProperties": False,
            },
        }
        for name in tool_names
    ]


def write_request_debug_receipt(
    path: Path,
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    model: str,
    temperature: float,
    provider: str,
    tool_loop_mode: str,
    config: HarnessRunConfig | None = None,
) -> None:
    cfg = config or DEFAULT_HARNESS_CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    if tool_loop_mode == "evidence_pack":
        tool_calls = execute_evidence_pack(payload, toolkit, cfg)
        prompt = build_evidence_pack_prompt(payload, tool_calls, config=cfg)
        prompt_version = cfg.prompt_version
        loop_wiring = "mandatory_evidence_pack_then_single_final_model_turn"
        native_tool_schemas_present = False
        tool_choice = "not_applicable_openclaw_cli_no_native_tool_choice"
    else:
        tool_calls = []
        prompt = build_turn_prompt(payload, toolkit.tool_names(), tool_calls, config=cfg)
        prompt_version = cfg.prompt_version
        loop_wiring = "react_json_multi_turn_model_requests_tool_then_harness_dispatches"
        native_tool_schemas_present = False
        tool_choice = "not_applicable_openclaw_cli_no_native_tool_choice"
    command = [
        "openclaw",
        "infer",
        "model",
        "run",
        "--gateway",
        "--json",
        "--model",
        model,
        "--prompt",
        "<prompt omitted from command line; stored below>",
    ]
    receipt = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "model": model,
        "temperature_requested": temperature,
        "temperature_adapter_note": "OpenClaw infer model run CLI has no temperature flag",
        "tool_loop_mode": tool_loop_mode,
        "loop_wiring": loop_wiring,
        "native_tool_schemas_present": native_tool_schemas_present,
        "tool_choice": tool_choice,
        "provider_adapter_fields": {
            "transport": "openclaw_gateway_cli",
            "command": command,
            "secrets_redacted": True,
            "max_turns": 1 if tool_loop_mode == "evidence_pack" else cfg.max_tool_turns + 1,
            "parser_expectation": "exactly one JSON object",
            "parser_handles_native_tool_call_blocks": False,
            "parser_handles_text_json_tool_actions": True,
        },
        "available_tool_schemas": tool_schema_receipt(toolkit.tool_names(), cfg),
        "mandatory_evidence_tools": list(cfg.mandatory_evidence_tools)
        if tool_loop_mode == "evidence_pack"
        else [],
        "pre_executed_tool_calls": tool_calls,
        "visible_payload": _safe_agent_payload(payload),
        "prompt": {
            "version": prompt_version,
            "sha256": _sha256_text(prompt),
            "text": prompt,
        },
        "leakage_check": {
            "forbidden_payload_keys": find_forbidden_payload_keys(payload),
            "visible_payload_omits_precomputed_tool_outputs": "tool_outputs"
            not in _safe_agent_payload(payload),
        },
    }
    path.write_text(_json_dumps(receipt) + "\n", encoding="utf-8")


def call_evidence_pack_agent(
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    model: str,
    temperature: float,
    max_parse_turns: int | None = None,
    config: HarnessRunConfig | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    cfg = config or DEFAULT_HARNESS_CONFIG
    if max_parse_turns is None:
        max_parse_turns = cfg.max_parse_turns
    prior_probability = float(payload["v12_prior"]["probability_after_gates"])
    tool_calls = execute_evidence_pack(payload, toolkit, cfg)
    model_turns: list[dict[str, Any]] = []
    parse_error: str | None = None
    model_metadata: dict[str, Any] = {
        "requested_model": model,
        "temperature_requested": temperature,
        "temperature_transport": "OpenClaw infer model run CLI has no temperature flag",
        "provider_path": "openclaw infer model run --gateway via Codex subscription OAuth",
        "tool_loop_mode": "evidence_pack",
        "mandatory_evidence_tools": list(cfg.mandatory_evidence_tools),
    }

    for turn in range(1, max_parse_turns + 1):
        prompt = build_evidence_pack_prompt(payload, tool_calls, parse_error, cfg)
        text, turn_metadata = call_openclaw_model(prompt, model)
        model_metadata.update(
            {
                "actual_model": turn_metadata.get("actual_model"),
                "provider": turn_metadata.get("provider"),
                "transport": turn_metadata.get("transport"),
                "capability": turn_metadata.get("capability"),
            }
        )
        model_turn = {
            "turn": turn,
            "prompt_sha256": _sha256_text(prompt),
            "raw_text": text,
            "metadata": turn_metadata,
        }
        model_turns.append(model_turn)
        try:
            action = parse_action(text)
        except Exception as exc:
            parse_error = f"Return exactly one parseable JSON object. Error: {exc}"
            model_turn["parse_error"] = parse_error
            continue
        model_turn["parsed_action"] = action
        if action.get("action") != "final":
            parse_error = "Evidence-pack mode already executed tools; return action='final'."
            continue
        judgment = _normalize_judgment(action, prior_probability)
        markers = cited_tool_markers(tool_calls, judgment)
        if not markers:
            raise AgentRuntimeError(
                "HARNESS DEFECT: final answer did not cite any returned tool values "
                f"for building {payload['building_id']}"
            )
        metadata = {
            **model_metadata,
            "model_turns": model_turns,
            "tool_calls": tool_calls,
            "tool_call_count": len(tool_calls),
            "cited_tool_result_markers": markers,
        }
        return judgment, metadata
    raise AgentRuntimeError(
        f"Model did not produce a valid evidence-pack final judgment for {payload['building_id']}"
    )


def call_tool_loop_agent(
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    model: str,
    temperature: float,
    max_tool_turns: int | None = None,
    config: HarnessRunConfig | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run the ReAct-style tool loop through OpenClaw model turns."""
    cfg = config or DEFAULT_HARNESS_CONFIG
    if max_tool_turns is None:
        max_tool_turns = cfg.max_tool_turns
    prior_probability = float(payload["v12_prior"]["probability_after_gates"])
    available_tools = toolkit.tool_names()
    tool_calls: list[dict[str, Any]] = []
    model_turns: list[dict[str, Any]] = []
    parse_error: str | None = None
    model_metadata: dict[str, Any] = {
        "requested_model": model,
        "temperature_requested": temperature,
        "temperature_transport": "OpenClaw infer model run CLI has no temperature flag",
        "provider_path": "openclaw infer model run --gateway via Codex subscription OAuth",
    }

    for turn in range(1, max_tool_turns + 2):
        prompt = build_turn_prompt(payload, available_tools, tool_calls, parse_error, cfg)
        text, turn_metadata = call_openclaw_model(prompt, model)
        model_metadata.update(
            {
                "actual_model": turn_metadata.get("actual_model"),
                "provider": turn_metadata.get("provider"),
                "transport": turn_metadata.get("transport"),
                "capability": turn_metadata.get("capability"),
            }
        )
        model_turn = {
            "turn": turn,
            "prompt_sha256": _sha256_text(prompt),
            "raw_text": text,
            "metadata": turn_metadata,
        }
        model_turns.append(model_turn)
        parse_error = None

        try:
            action = parse_action(text)
        except Exception as exc:
            parse_error = f"Return exactly one parseable JSON object. Error: {exc}"
            model_turn["parse_error"] = parse_error
            continue

        model_turn["parsed_action"] = action
        action_type = action.get("action")
        if action_type == "tool":
            if len(tool_calls) >= max_tool_turns:
                parse_error = "Maximum tool turns reached; return final JSON now."
                continue
            tool_name = str(action.get("tool_name", ""))
            if tool_name not in available_tools:
                parse_error = f"Unknown tool_name {tool_name!r}; choose one allowed tool."
                continue
            tool_input = {"building_id": payload["building_id"]}
            result = toolkit.dispatch_dict(tool_name, tool_input)
            tool_calls.append(
                {
                    "turn": turn,
                    "tool_name": tool_name,
                    "tool_input": tool_input,
                    "reason": action.get("reason", ""),
                    "result": result,
                }
            )
            continue

        if action_type == "final":
            if not tool_calls:
                raise AgentRuntimeError(
                    f"HARNESS DEFECT: {payload['building_id']} returned final with zero tool calls"
                )
            judgment = _normalize_judgment(action, prior_probability)
            markers = cited_tool_markers(tool_calls, judgment)
            if not markers:
                raise AgentRuntimeError(
                    "HARNESS DEFECT: final answer did not cite any returned tool values "
                    f"for building {payload['building_id']}"
                )
            metadata = {
                **model_metadata,
                "model_turns": model_turns,
                "tool_calls": tool_calls,
                "tool_call_count": len(tool_calls),
                "cited_tool_result_markers": markers,
            }
            return judgment, metadata

        parse_error = "JSON action must be either 'tool' or 'final'."

    raise AgentRuntimeError(
        f"Model did not produce a valid final judgment for {payload['building_id']}"
    )


def call_openai_agent(
    payload: dict[str, Any],
    model: str,
    temperature: float,
    base_url: str,
    api_key: str,
    config: HarnessRunConfig | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Call an OpenAI-compatible chat completions endpoint."""
    import httpx

    cfg = config or DEFAULT_HARNESS_CONFIG
    if not api_key:
        raise AgentRuntimeError("OPENAI_API_KEY is not set")

    prior_probability = float(payload["v12_prior"]["probability_after_gates"])
    user_content = (
        "Assess this leak-free building payload. Return only the required JSON.\n\n"
        + _json_dumps(payload)
    )
    request_body = {
        "model": model,
        "temperature": temperature,
        "messages": [
            {"role": "system", "content": cfg.system_prompt},
            {"role": "user", "content": user_content},
        ],
    }

    started = time.time()
    with httpx.Client(timeout=120.0) as client:
        response = client.post(
            base_url.rstrip("/") + "/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=request_body,
        )
    elapsed = time.time() - started
    if response.status_code >= 400:
        raise AgentRuntimeError(
            f"OpenAI-compatible endpoint returned HTTP {response.status_code}: "
            f"{response.text[:500]}"
        )

    response_json = response.json()
    content = response_json["choices"][0]["message"]["content"]
    judgment = _normalize_judgment(_extract_json(content), prior_probability)
    metadata = {
        "requested_model": model,
        "actual_model": response_json.get("model"),
        "temperature": temperature,
        "usage": response_json.get("usage", {}),
        "elapsed_seconds": round(elapsed, 3),
        "base_url": base_url,
    }
    return judgment, metadata


def write_trace(
    trace_dir: Path,
    run_name: str,
    payload: dict[str, Any],
    judgment: dict[str, Any],
    model_metadata: dict[str, Any],
) -> Path:
    trace_dir.mkdir(parents=True, exist_ok=True)
    trace = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "run_name": run_name,
        "building_id": payload["building_id"],
        "input_fingerprint": payload["input_fingerprint"],
        "tools_called": [
            call["tool_name"] for call in model_metadata.get("tool_calls", [])
        ],
        "tool_call_count": model_metadata.get("tool_call_count", 0),
        "tool_returns": model_metadata.get("tool_calls", []),
        "cited_tool_result_markers": model_metadata.get("cited_tool_result_markers", []),
        "v12_prior": payload["v12_prior"],
        "reasoning": judgment.get("reasoning", ""),
        "final_judgment": judgment,
        "model_metadata": model_metadata,
        "payload_visible_to_agent": _safe_agent_payload(payload),
        "payload_leakage_check": {
            "forbidden_payload_keys": find_forbidden_payload_keys(payload),
            "visible_payload_omits_precomputed_tool_outputs": "tool_outputs"
            not in _safe_agent_payload(payload),
        },
    }
    path = trace_dir / f"{run_name}_{payload['source_row_index']:03d}_{payload['building_id']}.json"
    path.write_text(_json_dumps(trace) + "\n", encoding="utf-8")
    return path.resolve()


def load_ground_truth_150(path: Path) -> dict[int, int]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {int(k): int(v["destroyed"]) for k, v in raw.items()}


def load_ground_truth_from_csv(path: Path) -> dict[int, int]:
    import pandas as pd

    df = pd.read_csv(path)
    if "damage" not in df.columns:
        return {}
    return {
        int(i): 1 if "destroy" in str(row["damage"]).lower() else 0
        for i, row in df.iterrows()
    }


def compute_auc(labels: list[int], scores: list[float]) -> float | None:
    if len(set(labels)) < 2:
        return None
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(labels, scores))


def evaluate_predictions(
    payloads: list[dict[str, Any]],
    judgments: list[dict[str, Any]],
    ground_truth: dict[int, int],
) -> dict[str, Any]:
    rows = []
    labels = []
    scores = []
    for payload, judgment in zip(payloads, judgments):
        idx = int(payload["source_row_index"])
        if idx not in ground_truth:
            continue
        gt = ground_truth[idx]
        score = float(judgment["damage_probability"])
        pred = 1 if score >= 0.5 else 0
        rows.append(
            {
                "source_row_index": idx,
                "building_id": payload["building_id"],
                "ground_truth_destroyed": gt,
                "damage_probability": score,
                "predicted_destroyed": pred,
                "correct": pred == gt,
            }
        )
        labels.append(gt)
        scores.append(score)

    metrics: dict[str, Any] = {
        "n": len(rows),
        "per_building": rows,
        "accuracy_at_0.5": (
            sum(1 for row in rows if row["correct"]) / len(rows) if rows else None
        ),
        "auc": compute_auc(labels, scores) if rows else None,
    }
    if rows:
        p20 = precision_at_k(np.asarray(scores), np.asarray(labels), k_percentages=[20])[20]
        metrics["p_at_20"] = p20
    return metrics


def evaluate_v12_prior(
    payloads: list[dict[str, Any]],
    ground_truth: dict[int, int],
) -> dict[str, Any]:
    judgments = [
        {
            "damage_probability": payload["v12_prior"]["probability_after_gates"],
            "predicted_outcome": (
                "destroyed"
                if float(payload["v12_prior"]["probability_after_gates"]) >= 0.5
                else "survived"
            ),
        }
        for payload in payloads
    ]
    return evaluate_predictions(payloads, judgments, ground_truth)


def trace_manifest(trace_paths: list[Path]) -> list[dict[str, Any]]:
    return [
        {
            "path": _relative_to_project(path),
            "sha256": _sha256_file(path),
            "bytes": path.stat().st_size,
        }
        for path in trace_paths
    ]


def assert_payloads_leak_free(payloads: list[dict[str, Any]]) -> None:
    offenders = []
    for payload in payloads:
        offenders.extend(
            f"{payload.get('building_id')}:{path}"
            for path in find_forbidden_payload_keys(payload)
        )
    if offenders:
        raise AgentRuntimeError("Forbidden payload fields found: " + ", ".join(offenders[:20]))


def _read_buildings_for_toolkit(buildings_path: Path, payloads: list[dict[str, Any]]) -> pd.DataFrame:
    df = pd.read_csv(buildings_path)
    row_indices = [int(payload["source_row_index"]) for payload in payloads]
    return df.iloc[row_indices].reset_index(drop=True)


def build_toolkit(buildings_path: Path, payloads: list[dict[str, Any]]) -> PhysicsToolkit:
    rows = _read_buildings_for_toolkit(buildings_path, payloads)
    perimeter = load_fire_perimeter(resolve_data_path("processed/camp_fire_final.geojson"))
    records = []
    target_geometries = []
    target_index = []
    for payload, row in zip(payloads, rows.itertuples(index=False)):
        lat = float(getattr(row, "lat"))
        lon = float(getattr(row, "lon"))
        records.append(
            BuildingRecord(
                building_id=payload["building_id"],
                lat=lat,
                lon=lon,
                structure_type=str(payload["pre_fire_building"].get("structure_type") or ""),
                address=str(payload["location"].get("address") or ""),
            )
        )
        target_geometries.append(Point(lon, lat))
        target_index.append(payload["building_id"])

    toolkit = PhysicsToolkit(perimeter, records)
    toolkit.load_rasters()

    ms_path = resolve_data_path("external/microsoft_buildings/camp_fire_buildings.geojson")
    if ms_path.exists():
        base = gpd.read_file(ms_path)[["geometry"]].copy()
        base = base.set_crs("EPSG:4326", allow_override=True)
    else:
        base = gpd.GeoDataFrame({"geometry": []}, crs="EPSG:4326")
    targets = gpd.GeoDataFrame(
        {"geometry": target_geometries},
        index=target_index,
        crs="EPSG:4326",
    )
    combined = gpd.GeoDataFrame(pd.concat([base, targets]), geometry="geometry", crs="EPSG:4326")
    toolkit._neighborhood_df = compute_neighborhood_features(combined, fire_perimeter_geom=None)
    return toolkit


def run_payloads(
    payloads: list[dict[str, Any]],
    toolkit: PhysicsToolkit,
    run_name: str,
    trace_dir: Path,
    model: str,
    temperature: float,
    provider: str,
    resume_traces: bool = False,
    tool_loop_mode: str = "react",
    config: HarnessRunConfig | None = None,
) -> tuple[list[dict[str, Any]], list[Path], dict[str, Any]]:
    cfg = config or DEFAULT_HARNESS_CONFIG
    judgments: list[dict[str, Any]] = []
    traces: list[Path] = []
    model_metadata: dict[str, Any] = {
        "requested_model": model,
        "temperature": temperature,
        "resumed_existing_traces": 0,
    }
    for payload in payloads:
        if resume_traces:
            existing = trace_path_for(trace_dir, run_name, payload)
            if existing.exists():
                trace = load_existing_trace(
                    existing,
                    expected_payload=payload,
                    run_name=run_name,
                    model=model,
                    temperature=temperature,
                    tool_loop_mode=tool_loop_mode,
                )
                validate_existing_trace_prompt(
                    trace,
                    existing,
                    expected_resume_prompt_sha256(payload, toolkit, tool_loop_mode, cfg),
                )
                judgments.append(trace["final_judgment"])
                traces.append(existing.resolve())
                model_metadata = dict(trace.get("model_metadata") or model_metadata)
                model_metadata["resumed_existing_traces"] = (
                    int(model_metadata.get("resumed_existing_traces", 0)) + 1
                )
                continue
        if provider == "openclaw":
            if tool_loop_mode == "evidence_pack":
                judgment, model_metadata = call_evidence_pack_agent(
                    payload=payload,
                    toolkit=toolkit,
                    model=model,
                    temperature=temperature,
                    config=cfg,
                )
            else:
                judgment, model_metadata = call_tool_loop_agent(
                    payload=payload,
                    toolkit=toolkit,
                    model=model,
                    temperature=temperature,
                    config=cfg,
                )
        else:
            raise AgentRuntimeError(f"Unsupported provider for tool-loop run: {provider}")
        judgments.append(judgment)
        traces.append(write_trace(trace_dir, run_name, payload, judgment, model_metadata))
    return judgments, traces, model_metadata


def trace_path_for(trace_dir: Path, run_name: str, payload: dict[str, Any]) -> Path:
    return (
        trace_dir
        / f"{run_name}_{payload['source_row_index']:03d}_{payload['building_id']}.json"
    )


def expected_resume_prompt_sha256(
    payload: dict[str, Any],
    toolkit: PhysicsToolkit,
    tool_loop_mode: str,
    config: HarnessRunConfig | None = None,
) -> str:
    cfg = config or DEFAULT_HARNESS_CONFIG
    if tool_loop_mode == "evidence_pack":
        return _sha256_text(
            build_evidence_pack_prompt(payload, execute_evidence_pack(payload, toolkit, cfg), config=cfg)
        )
    return _sha256_text(build_turn_prompt(payload, toolkit.tool_names(), [], config=cfg))


def _trace_prompt_sha256(trace: dict[str, Any]) -> str | None:
    metadata = trace.get("model_metadata") or {}
    if metadata.get("prompt_sha256"):
        return str(metadata["prompt_sha256"])
    turns = metadata.get("model_turns") or []
    if turns and turns[0].get("prompt_sha256"):
        return str(turns[0]["prompt_sha256"])
    return None


def _trace_temperature(trace: dict[str, Any]) -> float | None:
    metadata = trace.get("model_metadata") or {}
    for key in ("temperature", "temperature_requested"):
        if metadata.get(key) is not None:
            return float(metadata[key])
    return None


def _stale_trace(path: Path, detail: str) -> AgentRuntimeError:
    return AgentRuntimeError(f"Existing trace is stale for current payload: {path} ({detail})")


def validate_existing_trace_prompt(
    trace: dict[str, Any],
    path: Path,
    expected_prompt_sha256: str,
) -> None:
    actual = _trace_prompt_sha256(trace)
    if actual != expected_prompt_sha256:
        raise _stale_trace(
            path,
            "prompt/config hash mismatch; trace was not produced from the current prompt",
        )


def load_existing_trace(
    path: Path,
    *,
    expected_payload: dict[str, Any] | None = None,
    run_name: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    tool_loop_mode: str | None = None,
) -> dict[str, Any]:
    trace = json.loads(path.read_text(encoding="utf-8"))
    if int(trace.get("tool_call_count", 0)) < 1:
        raise AgentRuntimeError(f"Existing trace has zero tool calls: {path}")
    if not trace.get("cited_tool_result_markers"):
        raise AgentRuntimeError(f"Existing trace lacks cited tool result markers: {path}")
    if not trace.get("final_judgment"):
        raise AgentRuntimeError(f"Existing trace lacks final judgment: {path}")
    if expected_payload is not None:
        expected_fingerprint = expected_payload.get("input_fingerprint")
        if expected_fingerprint and trace.get("input_fingerprint") != expected_fingerprint:
            raise _stale_trace(
                path,
                "input_fingerprint mismatch; trace does not match the current payload",
            )
        expected_building = str(expected_payload.get("building_id"))
        if trace.get("building_id") != expected_building:
            raise _stale_trace(path, "building_id mismatch")
    if run_name is not None and trace.get("run_name") != run_name:
        raise _stale_trace(path, "run_name mismatch")
    metadata = trace.get("model_metadata") or {}
    if model is not None and metadata.get("requested_model") != model:
        raise _stale_trace(path, "requested_model mismatch")
    if temperature is not None:
        actual_temperature = _trace_temperature(trace)
        if actual_temperature is None or abs(actual_temperature - float(temperature)) > 1e-9:
            raise _stale_trace(path, "temperature mismatch")
    if tool_loop_mode is not None and metadata.get("tool_loop_mode") != tool_loop_mode:
        raise _stale_trace(path, "tool_loop_mode mismatch")
    return trace


def run_precondition(
    payloads: list[dict[str, Any]],
    toolkit: PhysicsToolkit,
    trace_dir: Path,
    model: str,
    temperature: float,
    provider: str,
    resume_traces: bool = False,
    tool_loop_mode: str = "react",
    config: HarnessRunConfig | None = None,
) -> tuple[list[dict[str, Any]], list[Path], dict[str, Any]]:
    sample_payloads = payloads[:2]
    judgments, traces, metadata = run_payloads(
        sample_payloads,
        toolkit,
        "precondition",
        trace_dir,
        model,
        temperature,
        provider,
        resume_traces=resume_traces,
        tool_loop_mode=tool_loop_mode,
        config=config,
    )
    proof = []
    for payload, judgment, trace_path in zip(sample_payloads, judgments, traces):
        trace = json.loads(trace_path.read_text(encoding="utf-8"))
        tool_call_count = int(trace.get("tool_call_count", 0))
        markers = trace.get("cited_tool_result_markers", [])
        if tool_call_count < 1:
            raise AgentRuntimeError(
                f"HARNESS DEFECT: precondition sample {payload['building_id']} made zero tool calls"
            )
        if not markers:
            raise AgentRuntimeError(
                "HARNESS DEFECT: precondition sample "
                f"{payload['building_id']} did not cite returned tool values"
            )
        proof.append(
            {
                "building_id": payload["building_id"],
                "trace": _relative_to_project(trace_path),
                "tool_call_count": tool_call_count,
                "tools_called": trace["tools_called"],
                "cited_tool_result_markers": markers,
                "final_judgment": judgment,
            }
        )
    return proof, traces, metadata


def run_dataset(
    buildings_path: Path,
    run_name: str,
    trace_dir: Path,
    model: str,
    temperature: float,
    base_url: str,
    api_key: str,
    limit: int | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[Path], dict[str, Any]]:
    payloads = build_payloads(buildings_path, limit=limit)
    assert_payloads_leak_free(payloads)
    judgments: list[dict[str, Any]] = []
    traces: list[Path] = []
    model_metadata: dict[str, Any] = {"requested_model": model, "temperature": temperature}

    for payload in payloads:
        judgment, model_metadata = call_openai_agent(
            payload=payload,
            model=model,
            temperature=temperature,
            base_url=base_url,
            api_key=api_key,
        )
        judgments.append(judgment)
        traces.append(write_trace(trace_dir, run_name, payload, judgment, model_metadata))

    return payloads, judgments, traces, model_metadata


def write_receipt(
    path: Path,
    status: str,
    model: str,
    temperature: float,
    data_files: list[Path],
    trace_paths: list[Path],
    runs: dict[str, Any],
    model_metadata: dict[str, Any] | None = None,
    blocker: str | None = None,
    manifest_status: str | None = None,
    provider: str = DEFAULT_PROVIDER,
    precondition: list[dict[str, Any]] | None = None,
    commands: list[str] | None = None,
    leakage_check: dict[str, Any] | None = None,
    tool_loop_mode: str = "react",
    config: HarnessRunConfig | None = None,
) -> None:
    cfg = config or DEFAULT_HARNESS_CONFIG
    path.parent.mkdir(parents=True, exist_ok=True)
    run_config = {
        "provider": provider,
        "model": model,
        "temperature": temperature,
        "prompt_version": cfg.prompt_version,
        "tool_loop": tool_loop_mode,
        "mandatory_evidence_tools": list(cfg.mandatory_evidence_tools)
        if tool_loop_mode == "evidence_pack"
        else [],
        "edge10_gate": (
            "run validation150 iff edge10 >= computed v12 prior edge10 reference"
        ),
    }
    receipt = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "executive_summary": runs.get("executive_summary"),
        "delta_table": runs.get("delta_table"),
        "benchmark_context": _benchmark_context(runs),
        "run_config": {
            **run_config,
            "config_sha256": config_hash(run_config),
        },
        "prompt": {
            "version": cfg.prompt_version,
            "sha256": _sha256_text(
                evidence_pack_prompt_text(cfg)
                if tool_loop_mode == "evidence_pack"
                else prompt_text(cfg)
            ),
            "text": evidence_pack_prompt_text(cfg)
            if tool_loop_mode == "evidence_pack"
            else prompt_text(cfg),
        },
        "model": {
            "requested": model,
            "actual": (model_metadata or {}).get("actual_model"),
            "provider": (model_metadata or {}).get("provider"),
            "transport": (model_metadata or {}).get("transport"),
            "provider_path": (model_metadata or {}).get("provider_path"),
        },
        "temperature": temperature,
        "temperature_note": (model_metadata or {}).get("temperature_transport"),
        "payload_generator_commit": _git_commit(),
        "input_manifest": {
            "manifest": str(R4_MANIFEST.relative_to(PROJECT_ROOT)),
            "status": manifest_status,
        },
        "commands": commands or [],
        "data_hashes": receipts.data_hashes(data_files, PROJECT_ROOT),
        "trace_manifest": trace_manifest(trace_paths),
        "harness_precondition": precondition or [],
        "leakage_check": leakage_check or {},
        "computed_metrics": runs,
        "blocker": blocker,
    }
    receipts.write_receipt(path, receipt, default=str)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--provider", choices=["openclaw"], default=DEFAULT_PROVIDER)
    parser.add_argument(
        "--tool-loop-mode",
        choices=["react", "evidence_pack"],
        default="react",
    )
    parser.add_argument("--base-url", default=os.environ.get("OPENAI_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument(
        "--trace-dir",
        type=Path,
        default=PROJECT_ROOT / "receipts" / "r4_decisive_tool_loop" / "traces",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=PROJECT_ROOT / "receipts" / "r4_decisive_tool_loop" / "agent_validation_receipt.json",
    )
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--payloads-only",
        action="store_true",
        help="Generate and leak-check payloads without live model calls.",
    )
    parser.add_argument(
        "--skip-manifest-verify",
        action="store_true",
        help="Skip the run-start R4 input manifest verification (CI / data-less runner).",
    )
    parser.add_argument(
        "--precondition-only",
        action="store_true",
        help="Run the two-building live tool-loop precondition without scoring.",
    )
    parser.add_argument(
        "--resume-traces",
        action="store_true",
        help="Reuse validated existing trace files and continue missing buildings.",
    )
    parser.add_argument(
        "--request-debug-receipt",
        type=Path,
        default=None,
        help="Write the exact redacted provider request payload for the first building.",
    )
    parser.add_argument(
        "--dev-only",
        action="store_true",
        help="Run precondition and edge10 dev set only; do not trigger validation150.",
    )
    return parser


def _accuracy_count(metrics: dict[str, Any]) -> int:
    return sum(1 for row in metrics.get("per_building", []) if row.get("correct"))


def _leakage_check(payloads_by_name: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    result: dict[str, Any] = {"status": "pass", "datasets": {}}
    for name, payloads in payloads_by_name.items():
        offenders = []
        for payload in payloads:
            offenders.extend(
                f"{payload.get('building_id')}:{path}"
                for path in find_forbidden_payload_keys(payload)
            )
        result["datasets"][name] = {
            "payloads_checked": len(payloads),
            "forbidden_payload_keys": offenders,
            "visible_payloads_omit_precomputed_tool_outputs": all(
                "tool_outputs" not in _safe_agent_payload(payload) for payload in payloads
            ),
        }
        if offenders:
            result["status"] = "fail"
    return result


def _all_trace_files(trace_dir: Path) -> list[Path]:
    if not trace_dir.exists():
        return []
    return sorted(path.resolve() for path in trace_dir.glob("*.json"))


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen = set()
    result = []
    for path in paths:
        resolved = path.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        result.append(resolved)
    return result


def _delta_table(
    v12_prior_edge_metrics: dict[str, Any] | None,
    edge_metrics: dict[str, Any] | None,
    validation_metrics: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    rows = [
        {
            "benchmark": "v12 deterministic prior",
            "frozen_10_edge_cases": _score_label(v12_prior_edge_metrics),
            "validation150_auc": None,
            "status": "computed reference from current payloads and ground truth",
        },
    ]
    if edge_metrics is not None:
        rows.append(
            {
                "benchmark": "R4 agent tool loop",
                "frozen_10_edge_cases": f"{_accuracy_count(edge_metrics)}/{edge_metrics.get('n')}",
                "validation150_auc": (
                    validation_metrics.get("auc") if validation_metrics is not None else None
                ),
                "status": "computed from this run",
            }
        )
    return rows


def _executive_summary(
    precondition: list[dict[str, Any]],
    v12_prior_edge_metrics: dict[str, Any] | None,
    edge_metrics: dict[str, Any] | None,
    validation_triggered: bool,
) -> str:
    if edge_metrics is None:
        return "Harness did not reach scoring."
    edge_score = _accuracy_count(edge_metrics)
    tool_counts = [item["tool_call_count"] for item in precondition]
    return (
        "Harness precondition passed with real tool use "
        f"(sample tool-call counts: {tool_counts}). Frozen 10 edge-case result: "
        f"{edge_score}/{edge_metrics.get('n')} versus v12 prior reference "
        f"{_score_label(v12_prior_edge_metrics)}. 150-building validation "
        f"{'was triggered' if validation_triggered else 'was not triggered'}."
    )


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    signal.signal(
        signal.SIGTERM,
        lambda signum, frame: (_ for _ in ()).throw(
            AgentRuntimeError("Interrupted by SIGTERM; partial traces preserved")
        ),
    )
    if args.skip_manifest_verify:
        os.environ["R4_SKIP_MANIFEST_VERIFY"] = "1"
    run_config = HarnessRunConfig(
        model=args.model,
        temperature=args.temperature,
        provider=args.provider,
        tool_loop_mode=args.tool_loop_mode,
    )
    manifest_status = verify_r4_inputs()
    data_10 = resolve_data_path("test_buildings_10.csv")
    data_150 = resolve_data_path("test_buildings_150.csv")
    gt_150_path = resolve_data_path("ground_truth_150.json")

    if args.payloads_only:
        payloads = build_payloads(data_10, limit=args.limit)
        assert_payloads_leak_free(payloads)
        print(f"Generated {len(payloads)} leak-free payloads")
        return 0

    command = (
        "python -m src.agent.orchestrator "
        f"--provider {args.provider} --model {args.model} "
        f"--tool-loop-mode {args.tool_loop_mode} "
        f"--temperature {args.temperature} --trace-dir {args.trace_dir} "
        f"--receipt {args.receipt}"
    )
    all_traces: list[Path] = []
    runs: dict[str, Any] = {}
    model_metadata: dict[str, Any] | None = None
    precondition: list[dict[str, Any]] = []
    leakage_check: dict[str, Any] = {}

    try:
        if args.provider == "openclaw" and shutil.which("openclaw") is None:
            raise AgentRuntimeError("openclaw CLI is not available on PATH")

        payloads_10 = build_payloads(data_10, limit=args.limit)
        assert_payloads_leak_free(payloads_10)
        gt_10 = load_ground_truth_from_csv(data_10)
        runs["v12_prior_edge10_computed"] = evaluate_v12_prior(payloads_10, gt_10)
        v12_reference_count = _accuracy_count(runs["v12_prior_edge10_computed"])
        toolkit_10 = build_toolkit(data_10, payloads_10)
        if args.request_debug_receipt:
            write_request_debug_receipt(
                args.request_debug_receipt,
                payloads_10[0],
                toolkit_10,
                args.model,
                args.temperature,
                args.provider,
                args.tool_loop_mode,
                config=run_config,
            )

        precondition, precondition_traces, model_metadata = run_precondition(
            payloads_10,
            toolkit_10,
            args.trace_dir,
            args.model,
            args.temperature,
            args.provider,
            resume_traces=args.resume_traces,
            tool_loop_mode=args.tool_loop_mode,
            config=run_config,
        )
        all_traces.extend(precondition_traces)
        if args.precondition_only:
            leakage_check = _leakage_check({"edge10_sample": payloads_10[:2]})
            runs["executive_summary"] = (
                "Harness precondition passed on two sample buildings; no scoring run was started."
            )
            runs["delta_table"] = _delta_table(runs["v12_prior_edge10_computed"], None, None)
            write_receipt(
                args.receipt,
                "precondition_passed",
                args.model,
                args.temperature,
                [data_10, data_150, gt_150_path],
                all_traces,
                runs,
                model_metadata=model_metadata,
                provider=args.provider,
                precondition=precondition,
                commands=[command + " --precondition-only"],
                leakage_check=leakage_check,
                tool_loop_mode=args.tool_loop_mode,
                config=run_config,
            )
            print(
                "HARNESS_PRECONDITION_STATUS: "
                f"tool_loop_proof=passed samples=2 receipt={args.receipt}"
            )
            return 0

        judgments_10, traces_10, model_metadata = run_payloads(
            payloads_10,
            toolkit_10,
            "edge10",
            args.trace_dir,
            args.model,
            args.temperature,
            args.provider,
            resume_traces=args.resume_traces,
            tool_loop_mode=args.tool_loop_mode,
            config=run_config,
        )
        all_traces.extend(traces_10)
        runs["edge10"] = evaluate_predictions(
            payloads_10,
            judgments_10,
            gt_10,
        )
        edge_score = _accuracy_count(runs["edge10"])
        should_run_150 = (edge_score >= v12_reference_count) and not args.dev_only
        leakage_check = _leakage_check({"edge10": payloads_10})
        runs["delta_table"] = _delta_table(runs["v12_prior_edge10_computed"], runs["edge10"], None)
        runs["executive_summary"] = _executive_summary(
            precondition,
            runs["v12_prior_edge10_computed"],
            runs["edge10"],
            should_run_150,
        )
        print(
            "EDGE_CASE_STATUS: "
            f"tool_loop_proof=passed score={edge_score}/{runs['edge10']['n']} "
            f"prior_reference={_score_label(runs['v12_prior_edge10_computed'])} "
            f"validation150={'start' if should_run_150 else 'skip'} "
            f"receipt={args.receipt}"
        )

        if should_run_150:
            payloads_150 = build_payloads(data_150, limit=args.limit)
            assert_payloads_leak_free(payloads_150)
            toolkit_150 = build_toolkit(data_150, payloads_150)
            judgments_150, traces_150, model_metadata = run_payloads(
                payloads_150,
                toolkit_150,
                "validation150",
                args.trace_dir,
                args.model,
                args.temperature,
                args.provider,
                resume_traces=args.resume_traces,
                tool_loop_mode=args.tool_loop_mode,
                config=run_config,
            )
            all_traces.extend(traces_150)
            runs["validation150"] = evaluate_predictions(
                payloads_150,
                judgments_150,
                load_ground_truth_150(gt_150_path),
            )
            leakage_check = _leakage_check({"edge10": payloads_10, "validation150": payloads_150})
            runs["delta_table"] = _delta_table(
                runs["v12_prior_edge10_computed"],
                runs["edge10"],
                runs["validation150"],
            )
            runs["executive_summary"] = _executive_summary(
                precondition,
                runs["v12_prior_edge10_computed"],
                runs["edge10"],
                True,
            )
            print(
                "VALIDATION150_STATUS: "
                f"auc={runs['validation150']['auc']} receipt_path={args.receipt}"
            )
    except AgentRuntimeError as exc:
        all_traces = _dedupe_paths(all_traces + _all_trace_files(args.trace_dir))
        write_receipt(
            args.receipt,
            "blocked",
            args.model,
            args.temperature,
            [data_10, data_150, gt_150_path],
            all_traces,
            runs,
            model_metadata=model_metadata,
            blocker=str(exc),
            manifest_status=manifest_status,
            provider=args.provider,
            precondition=precondition,
            commands=[command],
            leakage_check=leakage_check,
            tool_loop_mode=args.tool_loop_mode,
            config=run_config,
        )
        print(f"AGENT VALIDATION BLOCKED: {exc}", file=sys.stderr)
        return 2

    write_receipt(
        args.receipt,
        "complete",
        args.model,
        args.temperature,
        [data_10, data_150, gt_150_path],
        all_traces,
        runs,
        model_metadata=model_metadata,
        manifest_status=manifest_status,
        provider=args.provider,
        precondition=precondition,
        commands=[command],
        leakage_check=leakage_check,
        tool_loop_mode=args.tool_loop_mode,
        config=run_config,
    )
    print(_json_dumps(runs))
    print(f"Receipt written to {args.receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
