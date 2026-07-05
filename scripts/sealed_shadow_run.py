#!/usr/bin/env python3
"""Seal and replay historical-fire payloads without reading repo data at runtime."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent.sealed_replay import (  # noqa: E402
    SealedRunConfig,
    execute_sealed_run,
    load_candidate_manifest,
    parse_timestamp,
    seal_run_inputs,
)


def _load_prompts(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not all(isinstance(v, str) for v in raw.values()):
        raise ValueError("prompt file must be a JSON object of string prompt names to prompt text")
    return raw


def _dry_run_agent(payload: dict, _store, config: SealedRunConfig) -> dict:
    """Offline runner used for infrastructure smoke checks without model calls."""
    building_id = payload.get("building_id")
    tool_logs = []
    for name, value in payload.get("tool_outputs", {}).items():
        tool_logs.append({"tool_name": name, "arguments": {"building_id": building_id}, "result": value})
    prior = payload.get("v12_prior", {})
    return {
        "output": {
            "building_id": building_id,
            "model_id": config.model_id,
            "damage_probability": prior.get("probability_after_gates"),
            "predicted_outcome": prior.get("predicted_outcome"),
            "mode": "dry_run_no_product_score",
        },
        "tool_logs": tool_logs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    seal = sub.add_parser("seal", help="Materialize time-valid candidate artifacts.")
    seal.add_argument("--run-id", required=True)
    seal.add_argument("--time-step", required=True)
    seal.add_argument("--candidate-manifest", type=Path, required=True)
    seal.add_argument("--sealed-dir", type=Path, required=True)
    seal.add_argument("--model-id", required=True)
    seal.add_argument("--temperature", type=float, default=0.0)
    seal.add_argument("--prompts", type=Path, default=None)

    replay = sub.add_parser("replay-dry-run", help="Replay sealed payloads with an offline runner.")
    replay.add_argument("--run-id", required=True)
    replay.add_argument("--time-step", required=True)
    replay.add_argument("--sealed-dir", type=Path, required=True)
    replay.add_argument("--model-id", required=True)
    replay.add_argument("--temperature", type=float, default=0.0)
    replay.add_argument("--prompts", type=Path, default=None)

    args = parser.parse_args(argv)
    config = SealedRunConfig(
        run_id=args.run_id,
        time_step=parse_timestamp(args.time_step),
        model_id=args.model_id,
        temperature=args.temperature,
        prompts=_load_prompts(args.prompts),
    )

    if args.command == "seal":
        artifacts = load_candidate_manifest(args.candidate_manifest)
        manifest_path = seal_run_inputs(artifacts, config, args.sealed_dir)
        print(manifest_path)
        return 0

    receipt_path = execute_sealed_run(args.sealed_dir, config, _dry_run_agent)
    print(receipt_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
