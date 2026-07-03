#!/usr/bin/env python3
"""Frozen benchmark gate for the Camp Fire physics-layer receipt.

The gate is intentionally evaluation-only: verify locked data, recompute the
Config D reconstruction metrics, and compare them to the committed receipt.
It must never train or fit a model.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RECEIPT = PROJECT_ROOT / "benchmark_receipt.json"


@dataclass(frozen=True)
class GateResult:
    name: str
    actual: float
    expected: float
    tolerance: float

    @property
    def delta(self) -> float:
        return abs(self.actual - self.expected)

    @property
    def passed(self) -> bool:
        return self.delta <= self.tolerance


def run_step(label: str, command: list[str]) -> subprocess.CompletedProcess[str]:
    """Run a gate subprocess and mirror its output into the gate log."""
    print(f"\n== {label} ==")
    print("$ " + " ".join(command))
    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
    return result


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def metric_value(report: dict[str, Any], section: str, key: str) -> float:
    value = report[section][key]
    if value is None:
        raise ValueError(f"missing metric {section}.{key}")
    return float(value)


def compare_metrics(receipt: dict[str, Any], validation_report: dict[str, Any]) -> list[GateResult]:
    expected = receipt["expected"]
    tolerance = float(expected["tolerance"])
    return [
        GateResult(
            name="overall_auc",
            actual=metric_value(validation_report, "all_parcels", "auc"),
            expected=float(expected["overall_auc"]),
            tolerance=tolerance,
        ),
        GateResult(
            name="edge_auc",
            actual=metric_value(validation_report, "edge_zone", "auc"),
            expected=float(expected["edge_auc"]),
            tolerance=tolerance,
        ),
    ]


def print_comparison_table(results: list[GateResult]) -> None:
    print("\n== Frozen benchmark comparison ==")
    print(f"{'metric':<14} {'actual':>8} {'expected':>9} {'delta':>8} {'tol':>8} {'status':>8}")
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        print(
            f"{result.name:<14} "
            f"{result.actual:>8.3f} "
            f"{result.expected:>9.3f} "
            f"{result.delta:>8.3f} "
            f"{result.tolerance:>8.3f} "
            f"{status:>8}"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--receipt",
        type=Path,
        default=DEFAULT_RECEIPT,
        help="Frozen benchmark receipt JSON. Defaults to benchmark_receipt.json.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    receipt_path = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    receipt = load_json(receipt_path)

    python = sys.executable
    verify = run_step("Data manifest verification", [python, "scripts/acquire_verify.py"])
    if verify.returncode != 0:
        print("\nBENCHMARK GATE: FAIL (data manifest verification failed)")
        return verify.returncode

    with tempfile.TemporaryDirectory(prefix="benchmark-gate-") as tmp_dir:
        validation_json = Path(tmp_dir) / "validate_reconstruction_config_d.json"
        validate = run_step(
            "Config D reconstruction",
            [
                python,
                "scripts/validate_reconstruction.py",
                "--config",
                "D",
                "--json-output",
                str(validation_json),
            ],
        )
        if validate.returncode != 0:
            print("\nBENCHMARK GATE: FAIL (reconstruction command failed)")
            return validate.returncode

        validation_report = load_json(validation_json)

    results = compare_metrics(receipt, validation_report)
    print_comparison_table(results)
    if all(result.passed for result in results):
        print("\nBENCHMARK GATE: PASS")
        return 0

    print("\nBENCHMARK GATE: FAIL (frozen metric mismatch)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
