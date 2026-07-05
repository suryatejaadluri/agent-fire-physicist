#!/usr/bin/env python3
"""Run frozen evidence-pack harness through OpenRouter models."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent.orchestrator import (
    MANDATORY_EVIDENCE_TOOLS,
    PROJECT_ROOT,
    SYSTEM_PROMPT,
    _extract_json,
    _json_dumps,
    _normalize_judgment,
    _safe_agent_payload,
    _sha256_file,
    _sha256_text,
    assert_payloads_leak_free,
    build_evidence_pack_prompt,
    build_payloads,
    build_toolkit,
    call_openclaw_model,
    cited_tool_markers,
    evaluate_predictions,
    load_ground_truth_150,
    load_ground_truth_from_csv,
    load_existing_trace,
    tool_schema_receipt,
    validate_existing_trace_prompt,
)


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

VARIANT_SPECS: dict[str, dict[str, Any]] = {
    "frozen": {
        "label": "Frozen R4 evidence-pack incumbent",
        "rationale": (
            "The already confirmed R4 incumbent: fixed leak-free evidence pack, "
            "then one final model judgment using the v12 scaffold."
        ),
        "instructions": None,
        "tool_order": MANDATORY_EVIDENCE_TOOLS,
    },
    "round1_gate_matrix": {
        "label": "Gate-first component matrix",
        "rationale": (
            "Tests whether a structured exposure/vulnerability/cascade matrix "
            "helps the model apply hard negative gates before assigning risk."
        ),
        "tool_order": [
            "get_distance_to_perimeter",
            "get_fire_zone",
            "get_fuel_model",
            "get_vegetation_dryness",
            "get_canopy_cover",
            "get_ember_exposure",
            "get_wind_exposure",
            "get_terrain_features",
            "get_neighborhood",
            "get_cascade_potential",
        ],
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Use a gate-first component matrix:
1. Exposure: distance/fire-zone, ember, wind, and terrain values.
2. Fuel and vulnerability: LANDFIRE fuel, NDVI dryness, canopy, and pre-fire
   structure context.
3. Cascade: neighborhood density/spacing and cascade potential.
4. Hard negative gates: outside perimeter with low fuel/NDVI/canopy, weak
   ember/wind, or isolated spacing can cap risk. Cite the specific returned
   values that justify any cap.
5. Sustained exposure gates: deep inside the perimeter or inside with strong
   ember/wind/canopy/cascade should remain elevated unless multiple returned
   tools contradict it.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","component_matrix":{"exposure":"...","vulnerability":"...","cascade":"...","hard_gates":"..."},"reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
    "round1_counterevidence": {
        "label": "Counter-evidence ledger",
        "rationale": (
            "Tests whether separating destroy and survive evidence reduces "
            "over-copying of the deterministic prior and makes conflicts explicit."
        ),
        "tool_order": [
            "get_distance_to_perimeter",
            "get_ember_exposure",
            "get_wind_exposure",
            "get_terrain_features",
            "get_vegetation_dryness",
            "get_canopy_cover",
            "get_fuel_model",
            "get_neighborhood",
            "get_cascade_potential",
            "get_fire_zone",
        ],
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Use the v12 frame, but make a counter-evidence ledger before deciding:
- Evidence for destruction: returned values showing direct exposure, ember/wind
  exposure, burnable fuel/vegetation, vulnerable structure context, or cascade.
- Evidence for survival: returned values showing outside/edge exposure, weak
  ember/wind, sparse fuels/canopy, non-burnable fuel, or isolation.
- Conflict rule: one weak component cannot erase strong multi-tool exposure;
  likewise the deterministic prior cannot override multiple hard negative
  returned values.
- Final probability should be the balance of this ledger, not a threshold tuned
  to one building.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","evidence_for_destruction":["..."],"evidence_for_survival":["..."],"reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
    "round1_cascade_first": {
        "label": "Cascade-first exposure integration",
        "rationale": (
            "Tests whether moving neighborhood/cascade evidence earlier improves "
            "edge-zone calls where structure-to-structure spread can dominate."
        ),
        "tool_order": [
            "get_distance_to_perimeter",
            "get_fire_zone",
            "get_neighborhood",
            "get_cascade_potential",
            "get_ember_exposure",
            "get_wind_exposure",
            "get_canopy_cover",
            "get_vegetation_dryness",
            "get_fuel_model",
            "get_terrain_features",
        ],
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Use a cascade-first interpretation of DAMAGE = EXPOSURE x VULNERABILITY x
CASCADE_MODIFIER:
1. Establish the exposure spine from perimeter distance and fire zone.
2. Inspect neighborhood and cascade before assigning the final probability.
3. Then adjust with ember, wind, canopy, NDVI, fuel, and terrain.
4. Tight spacing/high cascade can lift risk when exposure is credible; isolated
   spacing can reduce risk when exposure is marginal.
5. Do not let cascade alone create damage if the exposure/fuel tools rule fire
   out. Cite the returned values either way.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","cascade_read":"...","exposure_read":"...","vulnerability_read":"...","reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
    "round2_calibrated_gates": {
        "label": "Per-gate calibrated physics ledger",
        "rationale": (
            "Tests whether explicit calibration of hard physics gates, exposure "
            "floors, and contradiction rules improves generalization beyond the "
            "edge-case dev set without changing the deterministic physics code."
        ),
        "tool_order": MANDATORY_EVIDENCE_TOOLS,
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Use a calibrated physics-gate ledger. Assign the final probability from returned
tool values only:
- No fuel, no fire: if the returned fuel, NDVI dryness, canopy, ember, wind, and
  perimeter values jointly rule out sustained burning, cap risk and say which
  returned values triggered the cap.
- Exposure floor: inside perimeter, strong ember exposure, strong downwind
  alignment, or intense terrain/wind values can keep risk elevated even when one
  vulnerability field looks favorable.
- Cascade floor: dense/close neighbors and high cascade can lift credible
  exposure, but cascade cannot create damage if exposure/fuel tools rule fire
  out.
- Contradiction rule: when tools conflict, prefer the gate supported by the
  larger number of independent returned physics values, not the most dramatic
  single value.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","calibrated_gates":{"fuel_gate":"...","exposure_gate":"...","cascade_gate":"...","contradictions":"..."},"reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
    "round2_structured_uncertainty": {
        "label": "Structured uncertainty and conflict bands",
        "rationale": (
            "Tests whether forcing lower/central/upper risk estimates and an "
            "explicit conflict register reduces overconfident edge decisions."
        ),
        "tool_order": MANDATORY_EVIDENCE_TOOLS,
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Use structured uncertainty:
1. Build a lower-bound risk from only the strongest survival evidence returned
   by the tools.
2. Build an upper-bound risk from only the strongest destruction evidence
   returned by the tools.
3. Choose a central probability by reconciling the bound with DAMAGE =
   EXPOSURE x VULNERABILITY x CASCADE, using hard physics gates first.
4. If evidence conflicts, do not average blindly. Name the conflict and choose
   the side with more independent returned support.
5. Confidence is high only when the lower and upper reads point to the same
   outcome and cite returned values.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","risk_interval":{"lower":0.0,"central":0.0,"upper":0.0},"conflict_register":["..."],"reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
    "round2_self_consistency": {
        "label": "Three-pass self-consistency judge",
        "rationale": (
            "Tests whether independent exposure, vulnerability, and cascade "
            "passes followed by a final consistency check improves robustness "
            "without additional tool calls or label feedback."
        ),
        "tool_order": MANDATORY_EVIDENCE_TOOLS,
        "instructions": """You are operating after the harness has executed a
fixed leak-free physics evidence pack for this building. Treat the tool
transcript as the evidence source; do not ask for more tools and do not infer
from post-fire outcomes.

Run three independent passes inside your reasoning before the final JSON:
- Pass A, exposure only: perimeter distance, fire zone, ember, wind, and terrain.
- Pass B, vulnerability only: fuel model, NDVI dryness, canopy, and pre-fire
  structure context.
- Pass C, cascade only: neighborhood spacing, density, and cascade potential.

Then reconcile the passes with hard physics rules:
- A low exposure pass can veto B/C unless ember, wind, or perimeter evidence
  restores credible exposure.
- A low vulnerability pass can veto risk only when fuel/vegetation values also
  support low burnability.
- A high cascade pass can amplify but cannot replace exposure.

Return exactly one JSON object and no markdown:
{"action":"final","damage_probability":0.0,"predicted_outcome":"survived","confidence":"low","pass_votes":{"exposure":"...","vulnerability":"...","cascade":"...","final_consistency_check":"..."},"reasoning":"cite specific returned tool values","key_factors":["..."],"applied_gates":["..."],"uncertainty":"..."}
""",
    },
}


def variant_spec(name: str) -> dict[str, Any]:
    try:
        return VARIANT_SPECS[name]
    except KeyError as exc:
        choices = ", ".join(sorted(VARIANT_SPECS))
        raise ValueError(f"Unknown harness variant {name!r}; choose one of {choices}") from exc


def execute_variant_evidence_pack(
    payload: dict[str, Any],
    toolkit: Any,
    variant: str,
) -> list[dict[str, Any]]:
    tool_calls = []
    for turn, tool_name in enumerate(variant_spec(variant)["tool_order"], start=1):
        tool_input = {"building_id": payload["building_id"]}
        result = toolkit.dispatch_dict(tool_name, tool_input)
        tool_calls.append(
            {
                "turn": turn,
                "tool_name": tool_name,
                "tool_input": tool_input,
                "reason": f"mandatory_evidence_pack:{variant}",
                "result": result,
            }
        )
    return tool_calls


def build_variant_prompt(
    payload: dict[str, Any],
    tool_calls: list[dict[str, Any]],
    variant: str,
) -> str:
    if variant == "frozen":
        return build_evidence_pack_prompt(payload, tool_calls)

    body = {
        "task": "Assess one building from the executed leak-free physics evidence pack.",
        "harness_variant": variant,
        "variant_design": {
            "label": variant_spec(variant)["label"],
            "rationale": variant_spec(variant)["rationale"],
            "tool_order": variant_spec(variant)["tool_order"],
        },
        "building_payload_without_precomputed_tool_outputs": _safe_agent_payload(payload),
        "executed_tool_transcript": [
            {
                "tool_name": call["tool_name"],
                "tool_input": call["tool_input"],
                "result": call["result"],
            }
            for call in tool_calls
        ],
        "parse_error_to_fix": None,
    }
    return SYSTEM_PROMPT + "\n\n" + variant_spec(variant)["instructions"] + "\n\n" + _json_dumps(body)


def extract_model_json(content: str) -> dict[str, Any]:
    try:
        return _extract_json(content)
    except Exception:
        decoder = json.JSONDecoder()
        for idx, char in enumerate(content):
            if char != "{":
                continue
            try:
                parsed, _end = decoder.raw_decode(content[idx:])
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
        raise


def select_payload_slice(
    payloads: list[dict[str, Any]],
    start_index: int | None,
    end_index: int | None,
) -> list[dict[str, Any]]:
    if start_index is not None and start_index < 0:
        raise ValueError("--start-index must be non-negative")
    if end_index is not None and end_index < 0:
        raise ValueError("--end-index must be non-negative")
    if start_index is not None and end_index is not None and end_index <= start_index:
        raise ValueError("--end-index must be greater than --start-index")

    selected = [
        payload
        for payload in payloads
        if (start_index is None or int(payload["source_row_index"]) >= start_index)
        and (end_index is None or int(payload["source_row_index"]) < end_index)
    ]
    if not selected:
        raise ValueError("Selected payload slice is empty")
    return selected


def openrouter_key() -> str:
    env_key = os.environ.get("OPENROUTER_API_KEY")
    if env_key:
        return env_key
    key_path = Path.home() / ".openclaw/data/openrouter_key"
    return key_path.read_text(encoding="utf-8").strip()


def model_pricing(model: str) -> dict[str, float]:
    import httpx

    with httpx.Client(timeout=30.0) as client:
        response = client.get(
            "https://openrouter.ai/api/v1/models",
            headers={"Authorization": f"Bearer {openrouter_key()}"},
        )
    response.raise_for_status()
    for item in response.json().get("data", []):
        if item.get("id") == model:
            pricing = item.get("pricing") or {}
            return {
                "prompt": float(pricing.get("prompt") or 0.0),
                "completion": float(pricing.get("completion") or 0.0),
            }
    return {"prompt": 0.0, "completion": 0.0}


def call_openrouter(
    prompt: str,
    model: str,
    temperature: float,
    retries: int = 3,
) -> tuple[str, dict[str, Any]]:
    import httpx

    body = {
        "model": model,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    retryable_statuses = {408, 409, 425, 429, 500, 502, 503, 504}
    attempts = []
    last_error = ""
    for attempt in range(1, retries + 2):
        started = time.time()
        try:
            with httpx.Client(timeout=180.0) as client:
                response = client.post(
                    OPENROUTER_URL,
                    headers={
                        "Authorization": f"Bearer {openrouter_key()}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://github.com/suryatejaadluri/agent-fire-physicist",
                        "X-Title": "agent-fire-physicist-r4",
                    },
                    json=body,
                )
            elapsed = time.time() - started
            attempts.append(
                {
                    "attempt": attempt,
                    "status_code": response.status_code,
                    "elapsed_seconds": round(elapsed, 3),
                }
            )
            if response.status_code < 400:
                break
            last_error = response.text[:1000]
            if response.status_code not in retryable_statuses or attempt > retries:
                raise RuntimeError(
                    f"OpenRouter HTTP {response.status_code}: {response.text[:1000]}"
                )
        except httpx.HTTPError as exc:
            elapsed = time.time() - started
            attempts.append(
                {
                    "attempt": attempt,
                    "status_code": None,
                    "elapsed_seconds": round(elapsed, 3),
                    "error": str(exc)[:1000],
                }
            )
            last_error = str(exc)[:1000]
            if attempt > retries:
                raise RuntimeError(f"OpenRouter request failed: {last_error}") from exc
        time.sleep(min(2**attempt, 20))
    else:
        raise RuntimeError(f"OpenRouter request failed: {last_error}")

    elapsed = attempts[-1]["elapsed_seconds"]
    raw = response.json()
    choice = raw["choices"][0]
    return choice["message"]["content"], {
        "provider": "openrouter",
        "requested_model": model,
        "actual_model": raw.get("model"),
        "temperature": temperature,
        "elapsed_seconds": round(elapsed, 3),
        "attempts": attempts,
        "usage": raw.get("usage", {}),
        "response_id": raw.get("id"),
        "finish_reason": choice.get("finish_reason"),
    }


def call_model(prompt: str, provider: str, model: str, temperature: float) -> tuple[str, dict[str, Any]]:
    if provider == "openrouter":
        return call_openrouter(prompt, model, temperature)
    if provider == "openclaw":
        content, metadata = call_openclaw_model(prompt, model)
        return content, metadata | {"temperature": temperature}
    raise ValueError(f"Unknown provider {provider!r}")


def trace_path(trace_dir: Path, run_name: str, payload: dict[str, Any]) -> Path:
    return trace_dir / f"{run_name}_{payload['source_row_index']:03d}_{payload['building_id']}.json"


def rel_project(path: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(resolved)


def run_dataset(
    buildings_path: Path,
    ground_truth_path: Path | None,
    run_name: str,
    provider: str,
    model: str,
    temperature: float,
    trace_dir: Path,
    limit: int | None,
    resume: bool,
    harness_variant: str,
    start_index: int | None,
    end_index: int | None,
) -> tuple[list[dict[str, Any]], list[Path], dict[str, Any]]:
    all_payloads = build_payloads(buildings_path, limit=limit)
    assert_payloads_leak_free(all_payloads)
    payloads = select_payload_slice(all_payloads, start_index, end_index)
    toolkit = build_toolkit(buildings_path, all_payloads)
    pricing = model_pricing(model) if provider == "openrouter" else {"prompt": 0.0, "completion": 0.0}
    trace_dir.mkdir(parents=True, exist_ok=True)

    judgments = []
    traces = []
    costs = []
    last_metadata: dict[str, Any] = {}
    for payload in payloads:
        path = trace_path(trace_dir, run_name, payload)
        if resume and path.exists():
            expected_prompt = _sha256_text(
                build_variant_prompt(
                    payload,
                    execute_variant_evidence_pack(payload, toolkit, harness_variant),
                    harness_variant,
                )
            )
            trace = load_existing_trace(
                path,
                expected_payload=payload,
                run_name=run_name,
                model=model,
                temperature=temperature,
                tool_loop_mode="evidence_pack",
            )
            validate_existing_trace_prompt(trace, path, expected_prompt)
            judgments.append(trace["final_judgment"])
            traces.append(path.resolve())
            last_metadata = trace.get("model_metadata", {})
            costs.append(last_metadata.get("cost", {}))
            continue

        tool_calls = execute_variant_evidence_pack(payload, toolkit, harness_variant)
        prompt = build_variant_prompt(payload, tool_calls, harness_variant)
        content, metadata = call_model(prompt, provider, model, temperature)
        raw = extract_model_json(content)
        judgment = _normalize_judgment(raw, float(payload["v12_prior"]["probability_after_gates"]))
        markers = cited_tool_markers(tool_calls, judgment)
        if not markers:
            raise RuntimeError(f"Final answer did not cite returned tool values: {payload['building_id']}")
        usage = metadata.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or 0)
        completion_tokens = int(usage.get("completion_tokens") or 0)
        cost = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "prompt_cost_usd": prompt_tokens * pricing["prompt"],
            "completion_cost_usd": completion_tokens * pricing["completion"],
        }
        cost["total_cost_usd"] = cost["prompt_cost_usd"] + cost["completion_cost_usd"]
        metadata = {
            **metadata,
            "provider": metadata.get("provider", provider),
            "tool_loop_mode": "evidence_pack",
            "harness_variant": harness_variant,
            "variant_design": {
                "label": variant_spec(harness_variant)["label"],
                "rationale": variant_spec(harness_variant)["rationale"],
                "tool_order": variant_spec(harness_variant)["tool_order"],
            },
            "prompt_sha256": _sha256_text(prompt),
            "tool_calls": tool_calls,
            "tool_call_count": len(tool_calls),
            "cited_tool_result_markers": markers,
            "cost": cost,
        }
        trace = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "run_name": run_name,
            "harness_variant": harness_variant,
            "building_id": payload["building_id"],
            "input_fingerprint": payload["input_fingerprint"],
            "tools_called": [call["tool_name"] for call in tool_calls],
            "tool_call_count": len(tool_calls),
            "tool_returns": tool_calls,
            "cited_tool_result_markers": markers,
            "v12_prior": payload["v12_prior"],
            "final_judgment": judgment,
            "model_metadata": metadata,
            "payload_visible_to_agent": _safe_agent_payload(payload),
        }
        path.write_text(_json_dumps(trace) + "\n", encoding="utf-8")
        judgments.append(judgment)
        traces.append(path.resolve())
        costs.append(cost)
        last_metadata = metadata

    if ground_truth_path is None:
        ground_truth = load_ground_truth_from_csv(buildings_path)
    else:
        ground_truth = load_ground_truth_150(ground_truth_path)
    total_cost = sum(float(cost.get("total_cost_usd") or 0.0) for cost in costs)
    return judgments, traces, evaluate_predictions(payloads, judgments, ground_truth) | {
        "model_metadata": last_metadata,
        "payloads": payloads,
        "toolkit": toolkit,
        "total_cost_usd": total_cost,
        "cost_per_building_usd": total_cost / len(payloads) if payloads else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=["openrouter", "openclaw"], default="openrouter")
    parser.add_argument("--model", required=True)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--buildings", type=Path, default=PROJECT_ROOT / "data/test_buildings_10.csv")
    parser.add_argument("--ground-truth", type=Path, default=None)
    parser.add_argument("--trace-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--start-index",
        type=int,
        default=None,
        help="Optional inclusive source_row_index for sharded execution.",
    )
    parser.add_argument(
        "--end-index",
        type=int,
        default=None,
        help="Optional exclusive source_row_index for sharded execution.",
    )
    parser.add_argument("--resume", action="store_true")
    parser.add_argument(
        "--harness-variant",
        default="frozen",
        choices=sorted(VARIANT_SPECS),
        help="Prompt/tool-order variant to evaluate; default preserves the frozen incumbent.",
    )
    args = parser.parse_args()
    variant_spec(args.harness_variant)

    judgments, traces, metrics = run_dataset(
        args.buildings,
        args.ground_truth,
        args.run_name,
        args.provider,
        args.model,
        args.temperature,
        args.trace_dir,
        args.limit,
        args.resume,
        args.harness_variant,
        args.start_index,
        args.end_index,
    )
    del judgments
    payloads = metrics.pop("payloads")
    toolkit = metrics.pop("toolkit")
    model_metadata = metrics.pop("model_metadata")
    total_cost = metrics.pop("total_cost_usd")
    cost_per_building = metrics.pop("cost_per_building_usd")
    data_hashes = {rel_project(args.buildings): _sha256_file(args.buildings)}
    if args.ground_truth:
        data_hashes[rel_project(args.ground_truth)] = _sha256_file(args.ground_truth)
    receipt = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": args.provider,
        "model": args.model,
        "temperature": args.temperature,
        "tool_loop_mode": "evidence_pack",
        "harness_variant": args.harness_variant,
        "case_slice": {
            "start_index": args.start_index,
            "end_index": args.end_index,
            "selected_source_row_indices": [
                int(payload["source_row_index"]) for payload in payloads
            ],
        },
        "variant_design": {
            "label": variant_spec(args.harness_variant)["label"],
            "rationale": variant_spec(args.harness_variant)["rationale"],
            "tool_order": variant_spec(args.harness_variant)["tool_order"],
        },
        "prompt_sha256": _sha256_text(
            build_variant_prompt(
                payloads[0],
                execute_variant_evidence_pack(payloads[0], toolkit, args.harness_variant),
                args.harness_variant,
            )
        ),
        "tool_schemas": tool_schema_receipt(toolkit.tool_names()),
        "native_tool_schemas_present": False,
        "native_tool_choice": "not_used_evidence_pack_harness_dispatch",
        "data_hashes": data_hashes,
        "metrics": metrics,
        "cost": {
            "total_cost_usd": total_cost,
            "cost_per_building_usd": cost_per_building,
        },
        "trace_manifest": [
            {
                "path": rel_project(path),
                "sha256": _sha256_file(path),
                "bytes": path.stat().st_size,
            }
            for path in traces
        ],
        "model_metadata": {
            "provider": model_metadata.get("provider"),
            "requested_model": model_metadata.get("requested_model"),
            "actual_model": model_metadata.get("actual_model"),
            "usage": model_metadata.get("usage"),
            "finish_reason": model_metadata.get("finish_reason"),
        },
        "commands": [" ".join(os.sys.argv)],
    }
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(_json_dumps(receipt) + "\n", encoding="utf-8")
    print(_json_dumps({"run_name": args.run_name, "model": args.model, "metrics": metrics, "cost": receipt["cost"]}))
    print(f"Receipt written to {args.receipt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
