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


def metric_rows(metrics: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not metrics:
        return []
    rows = metrics.get("per_building") or []
    return rows if isinstance(rows, list) else []


def correct_count(rows: list[dict[str, Any]]) -> int:
    return sum(1 for row in rows if row.get("correct"))


def metric_score(metrics: dict[str, Any] | None) -> str:
    if not metrics or metrics.get("n") is None:
        return "n/a"
    return f"{correct_count(metric_rows(metrics))}/{metrics['n']}"


def metric_correct(metrics: dict[str, Any] | None) -> int | None:
    if not metrics or metrics.get("n") is None:
        return None
    return correct_count(metric_rows(metrics))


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


def metric_accuracy(metrics: dict[str, Any] | None) -> str:
    if not metrics or metrics.get("accuracy_at_0.5") is None:
        return "n/a"
    return f"{float(metrics['accuracy_at_0.5']):.4f}"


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


def receipt_paths() -> dict[str, Path]:
    return {
        "gpt_dev": R4_DIR / "clean_gpt55_once" / "dev_resume_receipt.json",
        "gpt_holdout": R4_DIR / "clean_gpt55_once" / "holdout150_gpt55_receipt.json",
        "qwen_dev": R4_DIR / "openrouter" / "qwen_dev" / "edge10_qwen_receipt.json",
        "qwen_holdout": (
            R4_DIR / "openrouter" / "qwen_holdout" / "validation150_qwen_receipt.json"
        ),
        "deepseek_dev": R4_DIR / "openrouter" / "deepseek_dev" / "edge10_deepseek_receipt.json",
        "deepseek_holdout": (
            R4_DIR / "openrouter" / "deepseek_holdout" / "validation150_deepseek_receipt.json"
        ),
        "round1_gate_matrix": (
            R4_DIR / "v2_rounds" / "round1" / "gate_matrix" / "deepseek_receipt.json"
        ),
        "round1_counterevidence": (
            R4_DIR / "v2_rounds" / "round1" / "counterevidence" / "deepseek_receipt.json"
        ),
        "round1_cascade_first": (
            R4_DIR / "v2_rounds" / "round1" / "cascade_first" / "deepseek_receipt.json"
        ),
        "aux_draw": R4_DIR / "v2_rounds" / "auxiliary_dev" / "aux30_draw_receipt.json",
        "round2_frozen_aux30": (
            R4_DIR
            / "v2_rounds"
            / "round2"
            / "frozen_aux30"
            / "deepseek_aux30_receipt.json"
        ),
        "round2_calibrated_gates": (
            R4_DIR
            / "v2_rounds"
            / "round2"
            / "calibrated_gates"
            / "deepseek_edge_aux_receipt.json"
        ),
        "round2_structured_uncertainty": (
            R4_DIR
            / "v2_rounds"
            / "round2"
            / "structured_uncertainty"
            / "deepseek_edge_aux_receipt.json"
        ),
        "round2_self_consistency": (
            R4_DIR
            / "v2_rounds"
            / "round2"
            / "self_consistency"
            / "deepseek_edge_aux_receipt.json"
        ),
        "round2_self_consistency_gpt": (
            R4_DIR
            / "v2_rounds"
            / "round2"
            / "self_consistency"
            / "gpt55_edge_aux_receipt.json"
        ),
    }


def load_receipts() -> dict[str, dict[str, Any]]:
    return {name: load_json(path) for name, path in receipt_paths().items()}


def relative(path: Path) -> str:
    return str(path.resolve().relative_to(PROJECT_ROOT))


def receipt_link(name: str) -> str:
    return f"`{relative(receipt_paths()[name])}`"


def variant_label(receipt: dict[str, Any]) -> str:
    design = receipt.get("variant_design")
    if isinstance(design, dict) and design.get("label"):
        return str(design["label"])
    return str(receipt.get("harness_variant") or "not recorded")


def variant_rationale(receipt: dict[str, Any]) -> str:
    design = receipt.get("variant_design")
    if isinstance(design, dict) and design.get("rationale"):
        return str(design["rationale"])
    return "not recorded"


def score_for_source_range(metrics: dict[str, Any] | None, start: int, end: int) -> str:
    rows = [
        row
        for row in metric_rows(metrics)
        if start <= int(row.get("source_row_index", -1)) < end
    ]
    if not rows:
        return "n/a"
    return f"{correct_count(rows)}/{len(rows)}"


def correct_for_source_range(metrics: dict[str, Any] | None, start: int, end: int) -> int | None:
    rows = [
        row
        for row in metric_rows(metrics)
        if start <= int(row.get("source_row_index", -1)) < end
    ]
    if not rows:
        return None
    return correct_count(rows)


def metric_n(metrics: dict[str, Any] | None) -> int:
    if not metrics or metrics.get("n") is None:
        return 0
    return int(metrics["n"])


def build_table(data: dict[str, dict[str, Any]]) -> str:
    gpt = data.get("gpt_holdout", {})
    qwen = data.get("qwen_dev", {})
    qwen_holdout = data.get("qwen_holdout", {})
    deepseek = data.get("deepseek_dev", {})
    deepseek_holdout = data.get("deepseek_holdout", {})

    gpt_edge = gpt_metrics(gpt, "edge10")
    gpt_validation = gpt_metrics(gpt, "validation150")
    qwen_dev = openrouter_metrics(qwen)
    qwen_validation = openrouter_metrics(qwen_holdout)
    deepseek_dev = openrouter_metrics(deepseek)
    deepseek_validation = openrouter_metrics(deepseek_holdout)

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
            status_for_holdout(qwen_holdout, qwen_validation, "validation150_qwen_"),
            metric_auc(qwen_validation),
            metric_p20(qwen_validation),
            cost_per_building(qwen_holdout or qwen),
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


def round1_section(data: dict[str, dict[str, Any]]) -> str:
    deepseek_dev = openrouter_metrics(data.get("deepseek_dev", {}))
    round_keys = [
        "round1_gate_matrix",
        "round1_counterevidence",
        "round1_cascade_first",
    ]
    rows = []
    for key in round_keys:
        receipt = data.get(key, {})
        metrics = openrouter_metrics(receipt)
        rows.append(
            [
                f"`{receipt.get('harness_variant', key)}`",
                variant_rationale(receipt),
                metric_score(metrics),
                metric_auc(metrics),
                cost_per_building(receipt),
                receipt_link(key),
            ]
        )

    lines = [
        "## Iteration Directive v2 Round 1",
        "",
        "Founder directive v2 split iteration traffic so dev-set variant evaluation used",
        "OpenRouter DeepSeek V4 Flash, while Codex kept code changes and round judgment.",
        f"The frozen DeepSeek incumbent was `{metric_score(deepseek_dev)}` on the dev set.",
        "",
        "| Variant | Design rationale | DeepSeek dev score | Dev AUC | Cost/building | Receipt |",
        "|---|---|---:|---:|---:|---|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)

    incumbent_correct = metric_correct(deepseek_dev)
    round_correct = [metric_correct(openrouter_metrics(data.get(key, {}))) for key in round_keys]
    if incumbent_correct is not None and all(value is not None for value in round_correct):
        max_round_score = max(value for value in round_correct if value is not None)
        if max_round_score <= incumbent_correct:
            lines.extend(
                [
                    "",
                    "No round-1 variant beat the frozen DeepSeek incumbent, so v2 did",
                    "not trigger a gpt-5.5 confirmation run in round 1.",
                ]
            )
    return "\n".join(lines)


def aux_section(data: dict[str, dict[str, Any]]) -> str:
    receipt = data.get("aux_draw", {})
    ids = [str(item) for item in receipt.get("aux30_building_ids_in_draw_order", [])]
    wrapped_ids = []
    for idx in range(0, len(ids), 7):
        wrapped_ids.append("`" + "`, `".join(ids[idx : idx + 7]) + "`")

    lines = [
        "## Iteration Directive v2 Auxiliary Dev Slice",
        "",
        "Round 2 used the founder-approved one-time random auxiliary development slice",
        "to reduce edge-set overfit. The draw receipt records the source pool, excluded",
        "edge/holdout files, overlap checks, random seed, selected IDs, and output hashes.",
        "",
        f"Auxiliary draw receipt: {receipt_link('aux_draw')}",
        "",
        f"Auxiliary count: `{receipt.get('aux30_count', 'n/a')}`",
        "",
        f"Random seed: `{receipt.get('random_seed_int', 'not recorded')}`",
        "",
        "Auxiliary building IDs in draw order:",
    ]
    lines.extend(wrapped_ids or ["`not recorded`"])
    return "\n".join(lines)


def round2_variant_rows(data: dict[str, dict[str, Any]]) -> list[list[str]]:
    deepseek_dev = openrouter_metrics(data.get("deepseek_dev", {}))
    edge_n = metric_n(deepseek_dev)
    rows = []
    for key in [
        "round2_calibrated_gates",
        "round2_structured_uncertainty",
        "round2_self_consistency",
    ]:
        receipt = data.get(key, {})
        metrics = openrouter_metrics(receipt)
        combined_n = metric_n(metrics)
        rows.append(
            [
                f"`{receipt.get('harness_variant', key)}`",
                variant_label(receipt),
                score_for_source_range(metrics, 0, edge_n),
                score_for_source_range(metrics, edge_n, combined_n),
                metric_score(metrics),
                metric_auc(metrics),
                cost_per_building(receipt),
                receipt_link(key),
            ]
        )
    return rows


def round2_section(data: dict[str, dict[str, Any]]) -> str:
    deepseek_dev = openrouter_metrics(data.get("deepseek_dev", {}))
    frozen_aux = openrouter_metrics(data.get("round2_frozen_aux30", {}))
    gpt_confirmation = openrouter_metrics(data.get("round2_self_consistency_gpt", {}))
    edge_n = metric_n(deepseek_dev)
    aux_n = metric_n(frozen_aux)
    deepseek_edge_correct = metric_correct(deepseek_dev)
    frozen_aux_correct = metric_correct(frozen_aux)
    frozen_combined = "n/a"
    if deepseek_edge_correct is not None and frozen_aux_correct is not None:
        frozen_combined = f"{deepseek_edge_correct + frozen_aux_correct}/{edge_n + aux_n}"

    lines = [
        "## Iteration Directive v2 Round 2",
        "",
        "Round 2 treated round 1 as evidence that orchestration-order variants were",
        "likely exhausted. The three round-2 variants kept the frozen evidence tool",
        "order and instead tested gate calibration, structured uncertainty, and",
        "self-consistency reasoning.",
        "",
        f"The frozen DeepSeek edge incumbent was `{metric_score(deepseek_dev)}`.",
        f"The frozen auxiliary DeepSeek baseline was `{metric_score(frozen_aux)}`.",
        f"The frozen edge+aux reference was `{frozen_combined}`.",
        "",
        "| Variant | Dimension tested | DeepSeek edge score | DeepSeek aux score | "
        "DeepSeek edge+aux score | Edge+aux AUC | Cost/building | Receipt |",
        "|---|---|---:|---:|---:|---:|---:|---|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in round2_variant_rows(data))
    lines.extend(
        [
            "",
            f"gpt-5.5 confirmation on `round2_self_consistency` scored "
            f"`{score_for_source_range(gpt_confirmation, 0, edge_n)}` on edge, "
            f"`{score_for_source_range(gpt_confirmation, edge_n, metric_n(gpt_confirmation))}` "
            f"on aux, and `{metric_score(gpt_confirmation)}` combined with edge+aux AUC "
            f"`{metric_auc(gpt_confirmation)}`.",
            "",
            f"Confirmation receipt: {receipt_link('round2_self_consistency_gpt')}",
            "",
            "Round verdict: DeepSeek found one candidate above the edge gate, but gpt-5.5",
            "did not confirm it. The incumbent therefore remains the frozen gpt-5.5 config.",
            "No validation150 holdout run was made in round 2.",
            "",
            "Convergence verdict: rounds 1 and 2 are two consecutive rounds with no",
            "gpt-5.5-confirmed improvement. Per the founder convergence rule, R4 harness",
            "iteration stops here and reports honest convergence rather than forcing another",
            "round.",
        ]
    )
    return "\n".join(lines)


def qwen_holdout_section(data: dict[str, dict[str, Any]]) -> str:
    receipt = data.get("qwen_holdout", {})
    metrics = openrouter_metrics(receipt)
    return "\n".join(
        [
            "## Qwen Holdout Completion",
            "",
            "Directive v2 asked for a Qwen validation150 leg in the final 3-way table,",
            "so Qwen was run once on the frozen config after the incumbent stayed unchanged.",
            f"The completed Qwen receipt reports `{trace_count(receipt, 'validation150_qwen_')}`",
            f"traces, AUC `{metric_auc(metrics)}`, P@20 `{metric_p20(metrics)}`, accuracy",
            f"`{metric_accuracy(metrics)}`, and cost/building `{cost_per_building(receipt)}`.",
            "",
            f"Receipt: {receipt_link('qwen_holdout')}",
            "",
            "Sharding note: a first Qwen sharded attempt was rejected by the full resume",
            "validator because sliced shards built a sliced toolkit context, producing prompt",
            "hash mismatches. Those stale traces were moved out of the repo and not claimed.",
            "The final Qwen receipt was written only after the full trace resume validation",
            "passed.",
        ]
    )


def final_verdict_section(data: dict[str, dict[str, Any]]) -> str:
    gpt = data.get("gpt_holdout", {})
    qwen = data.get("qwen_holdout", {})
    deepseek = data.get("deepseek_holdout", {})
    gpt_edge = gpt_metrics(gpt, "edge10")
    gpt_validation = gpt_metrics(gpt, "validation150")
    qwen_validation = openrouter_metrics(qwen)
    deepseek_validation = openrouter_metrics(deepseek)
    round1_scores = [
        metric_score(openrouter_metrics(data.get(key, {})))
        for key in ["round1_gate_matrix", "round1_counterevidence", "round1_cascade_first"]
    ]

    return "\n".join(
        [
            "## Final Verdict",
            "",
            "Founder decision on 2026-07-05: the R4 iteration thread is terminated.",
            "The historical receipt is valuable: the tool loop was fixed and proven,",
            "but per-building reasoning did not beat the deterministic prior on this data.",
            "",
            f"- Clean gpt-5.5 edge-dev score was `{metric_score(gpt_edge)}` with AUC "
            f"`{metric_auc(gpt_edge)}`; this was edge-case-specific.",
            f"- Held-out gpt-5.5 AUC was `{metric_auc(gpt_validation)}` with P@20 "
            f"`{metric_p20(gpt_validation)}`.",
            f"- Held-out Qwen AUC was `{metric_auc(qwen_validation)}` with P@20 "
            f"`{metric_p20(qwen_validation)}`.",
            f"- Held-out DeepSeek V4 Flash AUC was `{metric_auc(deepseek_validation)}` with "
            f"P@20 `{metric_p20(deepseek_validation)}`.",
            f"- Round 1 variant scores were `{', '.join(round1_scores)}` and did not beat the",
            "frozen incumbent.",
            "- Round 2 produced one DeepSeek candidate, but gpt-5.5 confirmation rejected it;",
            "the incumbent stayed frozen.",
            "- Companion blind-spot receipts show severity remains near-null across three",
            "intelligence tiers, supporting the data-gap interpretation: reasoning cannot",
            "extract signal that the available inputs do not carry.",
            "",
            "This PR is final historical evidence. Do not continue iterating it and do not",
            "merge without founder sign-off.",
        ]
    )


def receipts_section() -> str:
    lines = ["## Receipts", ""]
    for key, path in receipt_paths().items():
        if path.exists():
            lines.append(f"- `{relative(path)}`")
    aux_dir = R4_DIR / "v2_rounds" / "auxiliary_dev"
    for path in [
        aux_dir / "aux30_buildings.csv",
        aux_dir / "edge10_plus_aux30_buildings.csv",
    ]:
        if path.exists():
            lines.append(f"- `{relative(path)}`")
    return "\n".join(lines)


def build_ledger(data: dict[str, dict[str, Any]]) -> str:
    gpt_dev = data.get("gpt_dev", {})
    gpt_holdout = data.get("gpt_holdout", {})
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

{round1_section(data)}

{aux_section(data)}

{round2_section(data)}

{qwen_holdout_section(data)}

{final_verdict_section(data)}

{receipts_section()}
"""


def build_pr_body(data: dict[str, dict[str, Any]]) -> str:
    gpt = data.get("gpt_holdout", {})
    qwen = data.get("qwen_dev", {})
    deepseek = data.get("deepseek_dev", {})
    deepseek_holdout = data.get("deepseek_holdout", {})
    gpt_edge = gpt_metrics(gpt, "edge10")
    gpt_validation = gpt_metrics(gpt, "validation150")
    qwen_dev = openrouter_metrics(qwen)
    deepseek_dev = openrouter_metrics(deepseek)
    deepseek_validation = openrouter_metrics(deepseek_holdout)
    table = build_table(data)

    return f"""## Executive Summary

This PR is the final historical R4 reasoning-harness receipt. The tool-loop
defect was fixed and proven, but the founder has ended the iteration: per-building
reasoning did not beat the deterministic prior on the available data.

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
- Dev status: gpt-5.5 clean resume scored `{metric_score(gpt_edge)}` with dev
  AUC `{metric_auc(gpt_edge)}`.
- Held-out gpt-5.5 status:
  {status_for_holdout(gpt, gpt_validation, "validation150_")}.
- OpenRouter dev bench: Qwen scored `{metric_score(qwen_dev)}` and DeepSeek V4
  Flash scored `{metric_score(deepseek_dev)}`.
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

{final_verdict_section(data)}

## Iteration Receipts

The full iteration ledger, including round-1, auxiliary-dev, round-2,
confirmation, and Qwen holdout sections, is generated from receipts at:
`receipts/r4_harness_debug/ITERATION_LEDGER.md`

{receipts_section()}

## Verification

Commands run locally:
- `python scripts/build_r4_claim_proof.py --ledger receipts/r4_harness_debug/ITERATION_LEDGER.md --pr-body /tmp/pr18-body.md`
- `python -m ruff check .`
- `python -m pytest`

## Decision Gate

Result-claiming work. Founder decision: this PR is a final historical receipt,
not an active iteration thread. Do not merge without founder sign-off.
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
