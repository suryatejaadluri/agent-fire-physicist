#!/usr/bin/env python3
"""Build the R4 ledger and PR body from executable receipts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
R4_DIR = PROJECT_ROOT / "receipts" / "r4_harness_debug"


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def metric_score(metrics: dict[str, Any] | None) -> str:
    if not metrics or metrics.get("n") is None:
        return "n/a"
    rows = metrics.get("per_building") or []
    correct = sum(1 for row in rows if row.get("correct"))
    return f"{correct}/{metrics['n']}"


def metric_correct(metrics: dict[str, Any] | None) -> int | None:
    if not metrics or metrics.get("n") is None:
        return None
    rows = metrics.get("per_building") or []
    return sum(1 for row in rows if row.get("correct"))


def metric_auc(metrics: dict[str, Any] | None) -> str:
    if not metrics or metrics.get("auc") is None:
        return "n/a"
    return f"{float(metrics['auc']):.4f}"


def metric_p20(metrics: dict[str, Any] | None) -> str:
    if not metrics:
        return "n/a"
    p20 = metrics.get("p_at_20")
    if isinstance(p20, dict) and p20.get("precision") is not None:
        return f"{float(p20['precision']):.4f}"
    return "n/a"


def cost_per_building(receipt: dict[str, Any]) -> str:
    cost = receipt.get("cost")
    if not isinstance(cost, dict) or cost.get("cost_per_building_usd") is None:
        return "not surfaced by provider"
    return f"${float(cost['cost_per_building_usd']):.6f}"


def trace_count(receipt: dict[str, Any], prefix: str) -> int:
    manifest = receipt.get("trace_manifest") or []
    return sum(1 for item in manifest if Path(str(item.get("path", ""))).name.startswith(prefix))


def gpt_metrics(receipt: dict[str, Any], name: str) -> dict[str, Any] | None:
    metrics = receipt.get("computed_metrics") or {}
    value = metrics.get(name)
    return value if isinstance(value, dict) else None


def openrouter_metrics(receipt: dict[str, Any]) -> dict[str, Any] | None:
    metrics = receipt.get("metrics")
    return metrics if isinstance(metrics, dict) else None


def config_hash(receipt: dict[str, Any]) -> str:
    run_config = receipt.get("run_config")
    if isinstance(run_config, dict) and run_config.get("config_sha256"):
        return str(run_config["config_sha256"])
    return "not recorded"


def prompt_version(receipt: dict[str, Any]) -> str:
    run_config = receipt.get("run_config")
    if isinstance(run_config, dict) and run_config.get("prompt_version"):
        return str(run_config["prompt_version"])
    prompt = receipt.get("prompt")
    if isinstance(prompt, dict) and prompt.get("version"):
        return str(prompt["version"])
    return "not recorded"


def status_for_holdout(
    receipt: dict[str, Any],
    metrics: dict[str, Any] | None,
    trace_prefix: str,
) -> str:
    if metrics:
        return f"complete; {trace_count(receipt, trace_prefix)} traces"
    status = receipt.get("status")
    if status == "blocked":
        return f"blocked; {trace_count(receipt, trace_prefix)} traces"
    return "not run"


def build_table(data: dict[str, dict[str, Any]]) -> str:
    gpt = data["gpt_holdout"]
    qwen = data["qwen_dev"]
    deepseek = data["deepseek_dev"]
    deepseek_holdout = data["deepseek_holdout"]

    gpt_edge = gpt_metrics(gpt, "edge10")
    gpt_validation = gpt_metrics(gpt, "validation150")
    qwen_dev = openrouter_metrics(qwen)
    deepseek_dev = openrouter_metrics(deepseek)
    deepseek_validation = openrouter_metrics(deepseek_holdout)
    qwen_correct = metric_correct(qwen_dev)
    deepseek_correct = metric_correct(deepseek_dev)
    if qwen_correct is not None and deepseek_correct is not None and qwen_correct < deepseek_correct:
        qwen_holdout_status = "not run; lower open-model dev score"
    elif qwen_correct is None:
        qwen_holdout_status = "not run"
    else:
        qwen_holdout_status = "not run; not selected for held-out"

    rows = [
        [
            "`openai/gpt-5.5` via OpenClaw",
            metric_score(gpt_edge),
            metric_auc(gpt_edge),
            status_for_holdout(gpt, gpt_validation, "validation150_"),
            metric_auc(gpt_validation),
            metric_p20(gpt_validation),
            cost_per_building(gpt),
        ],
        [
            "`qwen/qwen3.7-max` via OpenRouter",
            metric_score(qwen_dev),
            metric_auc(qwen_dev),
            qwen_holdout_status,
            "n/a",
            "n/a",
            cost_per_building(qwen),
        ],
        [
            "`deepseek/deepseek-v4-flash` via OpenRouter",
            metric_score(deepseek_dev),
            metric_auc(deepseek_dev),
            status_for_holdout(deepseek_holdout, deepseek_validation, "validation150_deepseek_"),
            metric_auc(deepseek_validation),
            metric_p20(deepseek_validation),
            cost_per_building(deepseek_holdout),
        ],
    ]

    lines = [
        "| Model | Dev score | Dev AUC | Held-out status | Held-out AUC | P@20 | Cost/building |",
        "|---|---:|---:|---|---:|---:|---:|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


def receipt_paths() -> dict[str, Path]:
    return {
        "gpt_dev": R4_DIR / "clean_gpt55_once" / "dev_resume_receipt.json",
        "gpt_holdout": R4_DIR / "clean_gpt55_once" / "holdout150_gpt55_receipt.json",
        "qwen_dev": R4_DIR / "openrouter" / "qwen_dev" / "edge10_qwen_receipt.json",
        "deepseek_dev": R4_DIR / "openrouter" / "deepseek_dev" / "edge10_deepseek_receipt.json",
        "deepseek_holdout": (
            R4_DIR / "openrouter" / "deepseek_holdout" / "validation150_deepseek_receipt.json"
        ),
    }


def load_receipts() -> dict[str, dict[str, Any]]:
    return {name: load_json(path) for name, path in receipt_paths().items()}


def relative(path: Path) -> str:
    return str(path.resolve().relative_to(PROJECT_ROOT))


def build_ledger(data: dict[str, dict[str, Any]]) -> str:
    gpt_dev = data["gpt_dev"]
    gpt_holdout = data["gpt_holdout"]
    gpt_edge = gpt_metrics(gpt_dev, "edge10")
    gpt_validation = gpt_metrics(gpt_holdout, "validation150")
    table = build_table(data)

    return f"""# R4 Reasoning Harness Iteration Ledger

## Root-Cause Debug

April zero-tool-call smoke failed because the product-layer call path used a
single chat completion with precomputed `tool_outputs` embedded in the user
payload. No callable tool schema or native function-calling mode was supplied to
the provider, so the model had no API-level mechanism to make tool calls.

The R4 harness uses `evidence_pack` mode: the harness executes a fixed,
leak-free physics tool transcript for each building, then requires the model's
final answer to cite returned tool values. This removes provider/tool-choice
ambiguity while preserving the product rule that decisions are grounded in
pre-fire and real-time evidence only.

Request-debug receipt:
`receipts/r4_harness_debug/clean_gpt55_once/request_debug_first_building.json`

## Frozen Config

Config hash: `{config_hash(gpt_dev or gpt_holdout)}`

Prompt version: `{prompt_version(gpt_dev or gpt_holdout)}`

The dev set is the frozen edge-case set. The clean gpt-5.5 dev score is
`{metric_score(gpt_edge)}` and dev AUC is `{metric_auc(gpt_edge)}`.

## Held-Out Execution

gpt-5.5 held-out status: {status_for_holdout(gpt_holdout, gpt_validation, "validation150_")}.

If complete, the gpt-5.5 held-out AUC is `{metric_auc(gpt_validation)}` and
P@20 is `{metric_p20(gpt_validation)}`. If blocked, no gpt-5.5 held-out AUC is
claimed.

## OpenRouter Bench

The OpenRouter runs used the same evidence-pack prompt/config and wrote
per-building traces plus token-cost receipts.

{table}

## Receipts

- `{relative(receipt_paths()["gpt_dev"])}`
- `{relative(receipt_paths()["gpt_holdout"])}`
- `{relative(receipt_paths()["qwen_dev"])}`
- `{relative(receipt_paths()["deepseek_dev"])}`
- `{relative(receipt_paths()["deepseek_holdout"])}`
"""


def build_pr_body(data: dict[str, dict[str, Any]]) -> str:
    gpt = data["gpt_holdout"]
    qwen = data["qwen_dev"]
    deepseek = data["deepseek_dev"]
    deepseek_holdout = data["deepseek_holdout"]
    gpt_edge = gpt_metrics(gpt, "edge10")
    gpt_validation = gpt_metrics(gpt, "validation150")
    qwen_dev = openrouter_metrics(qwen)
    deepseek_dev = openrouter_metrics(deepseek)
    deepseek_validation = openrouter_metrics(deepseek_holdout)
    table = build_table(data)

    return f"""## Executive Summary

This PR updates the R4 reasoning harness after the zero-tool-call failure and
commits executable receipts from the clean iteration and OpenRouter bench.

Main outcome:
- Root cause found: the earlier smoke path gave the model precomputed
  `tool_outputs` but no provider-native tool schemas/tool-choice and no true
  multi-turn tool-call path.
- Harness fix: added `evidence_pack` mode. The harness executes a fixed
  leak-free physics-tool transcript for each building, then requires the model's
  final JSON answer to cite returned tool values.
- Resume safety: existing traces are only accepted when their payload
  fingerprint, run name, model, temperature, tool-loop mode, and prompt/config
  hash match the current run.
- Dev target status: gpt-5.5 clean resume scored `{metric_score(gpt_edge)}` with
  dev AUC `{metric_auc(gpt_edge)}`.
- OpenRouter dev bench: Qwen scored `{metric_score(qwen_dev)}` and DeepSeek V4
  Flash scored `{metric_score(deepseek_dev)}`.
- gpt-5.5 held-out status: {status_for_holdout(gpt, gpt_validation, "validation150_")}.
- DeepSeek V4 Flash held-out status:
  {status_for_holdout(deepseek_holdout, deepseek_validation, "validation150_deepseek_")}.

All table values below are rendered by `scripts/build_r4_claim_proof.py` from
the receipt JSON and trace manifests.

## Frozen Config

Config hash: `{config_hash(gpt)}`

Prompt version: `{prompt_version(gpt)}`

Mandatory evidence tools:
- `get_distance_to_perimeter`
- `get_fire_zone`
- `get_vegetation_dryness`
- `get_canopy_cover`
- `get_fuel_model`
- `get_ember_exposure`
- `get_wind_exposure`
- `get_terrain_features`
- `get_neighborhood`
- `get_cascade_potential`

No physics/scoring/threshold/label behavior is changed.

## Results Table

{table}

## Receipts

Iteration ledger: `receipts/r4_harness_debug/ITERATION_LEDGER.md`

Tool-call/request debug:
- `receipts/r4_harness_debug/round1/request_debug_first_building.json`
- `receipts/r4_harness_debug/clean_gpt55_once/request_debug_first_building.json`

Dev / gpt receipts:
- `receipts/r4_harness_debug/round1/dev_receipt.json`
- `receipts/r4_harness_debug/clean_gpt55_once/dev_resume_receipt.json`
- `receipts/r4_harness_debug/clean_gpt55_once/holdout150_gpt55_receipt.json`

OpenRouter receipts:
- `receipts/r4_harness_debug/openrouter/qwen_dev/edge10_qwen_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_dev/edge10_deepseek_receipt.json`
- `receipts/r4_harness_debug/openrouter/deepseek_holdout/validation150_deepseek_receipt.json`

Trace policy: receipts include trace manifests and hashes. Selected example
traces are committed where already part of this PR.

## Verification

Commands run locally:
- `ruff check src/agent/orchestrator.py scripts/run_openrouter_evidence_pack.py scripts/build_r4_claim_proof.py tests/test_resume_trace_contract.py`
- `pytest tests/test_resume_trace_contract.py tests/test_r4_claim_proof.py tests/test_payload_leakage.py`
- `python scripts/build_r4_claim_proof.py --ledger receipts/r4_harness_debug/ITERATION_LEDGER.md --pr-body /tmp/pr18-body.md`

## Decision Gate

Result-claiming work. Verdict requested from Jarvis under the delegated Decision
Gate.

Do not merge as a final gpt-5.5 validation claim unless the gpt-5.5 held-out row
above is complete. The completed OpenRouter held-out claim is the DeepSeek V4
Flash row above.
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path, default=R4_DIR / "ITERATION_LEDGER.md")
    parser.add_argument("--pr-body", type=Path, default=Path("/tmp/pr18-body.md"))
    args = parser.parse_args()

    data = load_receipts()
    ledger = build_ledger(data)
    pr_body = build_pr_body(data)

    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    args.ledger.write_text(ledger, encoding="utf-8")
    args.pr_body.parent.mkdir(parents=True, exist_ok=True)
    args.pr_body.write_text(pr_body, encoding="utf-8")
    print(f"Wrote {args.ledger}")
    print(f"Wrote {args.pr_body}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
