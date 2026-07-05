#!/usr/bin/env python3
"""Run frozen evidence-pack harness through OpenRouter models."""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent.orchestrator import (
    PROJECT_ROOT,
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
    cited_tool_markers,
    evaluate_predictions,
    execute_evidence_pack,
    load_ground_truth_150,
    load_ground_truth_from_csv,
    load_existing_trace,
    expected_resume_prompt_sha256,
    tool_schema_receipt,
    validate_existing_trace_prompt,
)


OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


def openrouter_key() -> str:
    env_key = os.environ.get("OPENROUTER_API_KEY")
    if env_key:
        return env_key
    key_path = Path.home() / ".openclaw/data/openrouter_key"
    return key_path.read_text(encoding="utf-8").strip()


def model_pricing(model: str) -> dict[str, float]:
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


def call_openrouter(prompt: str, model: str, temperature: float) -> tuple[str, dict[str, Any]]:
    body = {
        "model": model,
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    started = time.time()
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
    if response.status_code >= 400:
        raise RuntimeError(f"OpenRouter HTTP {response.status_code}: {response.text[:1000]}")
    raw = response.json()
    choice = raw["choices"][0]
    return choice["message"]["content"], {
        "provider": "openrouter",
        "requested_model": model,
        "actual_model": raw.get("model"),
        "temperature": temperature,
        "elapsed_seconds": round(elapsed, 3),
        "usage": raw.get("usage", {}),
        "response_id": raw.get("id"),
        "finish_reason": choice.get("finish_reason"),
    }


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
    model: str,
    temperature: float,
    trace_dir: Path,
    limit: int | None,
    resume: bool,
) -> tuple[list[dict[str, Any]], list[Path], dict[str, Any]]:
    payloads = build_payloads(buildings_path, limit=limit)
    assert_payloads_leak_free(payloads)
    toolkit = build_toolkit(buildings_path, payloads)
    pricing = model_pricing(model)
    trace_dir.mkdir(parents=True, exist_ok=True)

    judgments = []
    traces = []
    costs = []
    last_metadata: dict[str, Any] = {}
    for payload in payloads:
        path = trace_path(trace_dir, run_name, payload)
        if resume and path.exists():
            trace = load_existing_trace(
                path,
                expected_payload=payload,
                run_name=run_name,
                model=model,
                temperature=temperature,
                tool_loop_mode="evidence_pack",
            )
            validate_existing_trace_prompt(
                trace,
                path,
                expected_resume_prompt_sha256(payload, toolkit, "evidence_pack"),
            )
            judgments.append(trace["final_judgment"])
            traces.append(path.resolve())
            last_metadata = trace.get("model_metadata", {})
            costs.append(last_metadata.get("cost", {}))
            continue

        tool_calls = execute_evidence_pack(payload, toolkit)
        prompt = build_evidence_pack_prompt(payload, tool_calls)
        content, metadata = call_openrouter(prompt, model, temperature)
        raw = _extract_json(content)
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
            "tool_loop_mode": "evidence_pack",
            "prompt_sha256": _sha256_text(prompt),
            "tool_calls": tool_calls,
            "tool_call_count": len(tool_calls),
            "cited_tool_result_markers": markers,
            "cost": cost,
        }
        trace = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "run_name": run_name,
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
    parser.add_argument("--model", required=True)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--buildings", type=Path, default=PROJECT_ROOT / "data/test_buildings_10.csv")
    parser.add_argument("--ground-truth", type=Path, default=None)
    parser.add_argument("--trace-dir", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    judgments, traces, metrics = run_dataset(
        args.buildings,
        args.ground_truth,
        args.run_name,
        args.model,
        args.temperature,
        args.trace_dir,
        args.limit,
        args.resume,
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
        "provider": "openrouter",
        "model": args.model,
        "temperature": args.temperature,
        "tool_loop_mode": "evidence_pack",
        "prompt_sha256": _sha256_text(
            build_evidence_pack_prompt(
                payloads[0],
                execute_evidence_pack(payloads[0], toolkit),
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
