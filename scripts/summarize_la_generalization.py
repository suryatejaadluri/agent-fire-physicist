#!/usr/bin/env python3
"""Build the Camp/Palisades/Eaton hindcast comparison from run receipts."""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CAMP_RECEIPT = PROJECT_ROOT / "results" / "camp_fire_config_d_receipt.json"
DEFAULT_PALISADES_RECEIPT = PROJECT_ROOT / "results" / "la2025_palisades_receipt.json"
DEFAULT_EATON_RECEIPT = PROJECT_ROOT / "results" / "la2025_eaton_receipt.json"
DEFAULT_BENCHMARK_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "reconstruction_receipt.json"
DEFAULT_JSON_OUTPUT = PROJECT_ROOT / "results" / "la2025_generalization_summary.json"
DEFAULT_MARKDOWN_OUTPUT = PROJECT_ROOT / "results" / "la2025_generalization_summary.md"


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def rel(path: Path) -> str:
    return str(path.resolve().relative_to(PROJECT_ROOT.resolve()))


def require_number(data: dict[str, Any], path: tuple[str, ...]) -> float:
    current: Any = data
    for key in path:
        current = current[key]
    if current is None:
        raise ValueError("missing numeric receipt field: " + ".".join(path))
    return float(current)


def camp_row(camp: dict[str, Any], receipt_path: Path) -> dict[str, Any]:
    distance = camp["baselines"]["distance_only"]
    return {
        "fire": "Camp Fire",
        "event": "Camp 2018",
        "n_buildings": int(camp["n_parcels"]),
        "n_destroyed": int(camp["n_destroyed"]),
        "physics_auc": require_number(camp, ("all_parcels", "auc")),
        "physics_edge_auc": require_number(camp, ("edge_zone", "auc")),
        "distance_only_auc": require_number(distance, ("all_parcels", "auc")),
        "distance_only_edge_auc": require_number(distance, ("edge_zone", "auc")),
        "receipt": rel(receipt_path),
    }


def la_row(receipt: dict[str, Any], receipt_path: Path) -> dict[str, Any]:
    distance = receipt["baselines"]["distance_only"]
    condition = receipt.get("condition", "")
    if "HINDCAST" not in condition:
        raise ValueError(f"{receipt_path} does not label the run condition as HINDCAST")
    leakage = receipt.get("leakage_statement", "")
    leakage_lower = leakage.lower()
    if "label" not in leakage_lower or "engine input" not in leakage_lower:
        raise ValueError(f"{receipt_path} lacks the DINS evaluation-only leakage statement")

    return {
        "fire": f"{receipt['fire_name']} Fire",
        "event": f"{receipt['fire_name']} 2025",
        "n_buildings": int(receipt["n_buildings"]),
        "n_destroyed": int(receipt["n_destroyed"]),
        "physics_auc": require_number(receipt, ("auc",)),
        "physics_edge_auc": require_number(receipt, ("edge_auc",)),
        "distance_only_auc": require_number(distance, ("all_parcels", "auc")),
        "distance_only_edge_auc": require_number(distance, ("edge_zone", "auc")),
        "receipt": rel(receipt_path),
    }


def compare_to_camp(rows: list[dict[str, Any]]) -> None:
    camp = rows[0]
    for row in rows:
        row["delta_vs_camp_physics_auc"] = row["physics_auc"] - camp["physics_auc"]
        row["delta_vs_camp_physics_edge_auc"] = (
            row["physics_edge_auc"] - camp["physics_edge_auc"]
        )


def benchmark_check(
    benchmark: dict[str, Any],
    camp: dict[str, Any],
) -> dict[str, Any]:
    expected = benchmark["expected"]
    tolerance = float(expected["tolerance"])
    overall_delta = abs(camp["physics_auc"] - float(expected["overall_auc"]))
    edge_delta = abs(camp["physics_edge_auc"] - float(expected["edge_auc"]))
    return {
        "overall_delta": overall_delta,
        "edge_delta": edge_delta,
        "tolerance": tolerance,
        "passed": overall_delta <= tolerance and edge_delta <= tolerance,
    }


def fmt(value: float) -> str:
    return f"{value:.6f}"


def signed(value: float) -> str:
    return f"{value:+.6f}"


def markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# LA 2025 Generalization Backtest Summary",
        "",
        "Run condition: HINDCAST. Final public fire perimeter is supplied as an input, "
        "matching the Camp Fire frozen benchmark condition. The perimeter-blind ablation "
        "runs separately on Camp Fire.",
        "",
        "Leakage rule: DINS damage and post-fire fields are evaluation-only labels, never "
        "physics-engine inputs.",
        "",
        "| Fire | Buildings | Destroyed | Physics AUC | Distance-only AUC | Delta vs Camp | "
        "Physics edge AUC | Distance-only edge AUC | Edge delta vs Camp |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary["rows"]:
        lines.append(
            "| {fire} | {n_buildings} | {n_destroyed} | {physics_auc} | "
            "{distance_only_auc} | {delta} | {physics_edge_auc} | "
            "{distance_only_edge_auc} | {edge_delta} |".format(
                fire=row["fire"],
                n_buildings=row["n_buildings"],
                n_destroyed=row["n_destroyed"],
                physics_auc=fmt(row["physics_auc"]),
                distance_only_auc=fmt(row["distance_only_auc"]),
                delta=signed(row["delta_vs_camp_physics_auc"]),
                physics_edge_auc=fmt(row["physics_edge_auc"]),
                distance_only_edge_auc=fmt(row["distance_only_edge_auc"]),
                edge_delta=signed(row["delta_vs_camp_physics_edge_auc"]),
            )
        )
    lines.extend(
        [
            "",
            "Camp frozen-receipt check: {status} (overall delta {overall}, edge delta {edge}, "
            "tolerance {tol}).".format(
                status="PASS" if summary["camp_frozen_receipt_check"]["passed"] else "FAIL",
                overall=fmt(summary["camp_frozen_receipt_check"]["overall_delta"]),
                edge=fmt(summary["camp_frozen_receipt_check"]["edge_delta"]),
                tol=fmt(summary["camp_frozen_receipt_check"]["tolerance"]),
            ),
            "",
            "Receipt sources:",
        ]
    )
    for row in summary["rows"]:
        lines.append(f"- {row['fire']}: `{row['receipt']}`")
    lines.append("")
    return "\n".join(lines)


def build_summary(args: argparse.Namespace) -> dict[str, Any]:
    camp_path = args.camp_receipt.resolve()
    palisades_path = args.palisades_receipt.resolve()
    eaton_path = args.eaton_receipt.resolve()
    benchmark_path = args.benchmark_receipt.resolve()

    rows = [
        camp_row(load_json(camp_path), camp_path),
        la_row(load_json(palisades_path), palisades_path),
        la_row(load_json(eaton_path), eaton_path),
    ]
    compare_to_camp(rows)

    return {
        "study": "LA 2025 Palisades/Eaton generalization backtest",
        "condition": (
            "HINDCAST: final public fire perimeter is supplied as an input, matching "
            "the Camp Fire frozen benchmark condition. Perimeter-blind ablation runs "
            "separately on Camp Fire."
        ),
        "leakage_statement": (
            "DINS damage/post-fire fields are evaluation-only labels. They are never "
            "used as physics-engine inputs."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": rel(Path(__file__)),
        "command": " ".join(sys.argv),
        "engine_commit": git_commit(),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
        },
        "camp_frozen_receipt_check": benchmark_check(load_json(benchmark_path), rows[0]),
        "rows": rows,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camp-receipt", type=Path, default=DEFAULT_CAMP_RECEIPT)
    parser.add_argument("--palisades-receipt", type=Path, default=DEFAULT_PALISADES_RECEIPT)
    parser.add_argument("--eaton-receipt", type=Path, default=DEFAULT_EATON_RECEIPT)
    parser.add_argument("--benchmark-receipt", type=Path, default=DEFAULT_BENCHMARK_RECEIPT)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN_OUTPUT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    summary = build_summary(args)

    json_output = (
        args.json_output if args.json_output.is_absolute() else PROJECT_ROOT / args.json_output
    )
    markdown_output = (
        args.markdown_output
        if args.markdown_output.is_absolute()
        else PROJECT_ROOT / args.markdown_output
    )

    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_output.write_text(markdown(summary), encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
