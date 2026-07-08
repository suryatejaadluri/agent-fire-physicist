#!/usr/bin/env python3
"""Frozen dual-lane benchmark gate for the Camp Fire physics layer.

The gate is intentionally evaluation-only: it verifies locked data and then
recomputes and freezes TWO receipts, never training or fitting a model.

  - receipts/reference/forecast_receipt.json (PRIMARY / headline): the perimeter-blind forecast.
    The gate re-runs scripts/ablation_perimeter_blind.py and reads its
    ignition_point_only leg (overall ~0.6708 / edge ~0.7424).
  - receipts/reference/reconstruction_receipt.json (hindcast lane): the Config D reconstruction that
    conditions on the observed final perimeter (hindcast, overall ~0.6890 / edge ~0.8042).
    Recomputed via scripts/validate_reconstruction.py --config D.

Both receipts are tolerance-capped and manifest-bound. The gate fails if either
lane drifts.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

# The guard lane (tolerance cap, dual-layout manifest binding, expected-vs-
# actual compare) is the shared receipt verifier in src/receipts.py (ADR-001
# decision 7b); the names are re-exported here because this script is a gate
# entrypoint whose import surface is pinned by tests.
from src.fetch.admission import forecast_admission_errors  # noqa: E402
from src.receipts import (  # noqa: E402, F401
    MANIFEST_REL,
    MAX_TOLERANCE,
    GateResult,
    binding_manifest_path,
    compare_expected,
    effective_tolerance,
    manifest_binding_error,
    manifest_digest,
    parse_manifest,
    receipt_tolerance,
    tolerance_error,
)

FORECAST_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "forecast_receipt.json"
RECONSTRUCTION_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "reconstruction_receipt.json"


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
    return compare_expected(
        receipt,
        {
            "overall_auc": metric_value(validation_report, "all_parcels", "auc"),
            "edge_auc": metric_value(validation_report, "edge_zone", "auc"),
        },
    )


def compare_forecast(receipt: dict[str, Any], ablation_report: dict[str, Any]) -> list[GateResult]:
    """Compare forecast_receipt to the ablation's perimeter-blind ignition-only leg."""
    leg = ablation_report["metrics"]["ignition_point_only"]
    return compare_expected(
        receipt,
        {
            "overall_auc": metric_value(leg, "overall", "auc"),
            "edge_auc": metric_value(leg, "edge", "auc"),
        },
    )


def print_comparison_table(title: str, results: list[GateResult]) -> None:
    print(f"\n== {title} ==")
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


def _guard_receipt(name: str, receipt: dict[str, Any]) -> str | None:
    """Tolerance-cap and manifest-binding checks shared by both lanes."""
    tol_error = tolerance_error(receipt)
    if tol_error is not None:
        return f"{name} receipt: {tol_error}"
    binding_error = manifest_binding_error(receipt, PROJECT_ROOT)
    if binding_error is not None:
        return f"{name} receipt: {binding_error}"
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--forecast-receipt",
        type=Path,
        default=FORECAST_RECEIPT,
        help="Primary (headline) forecast receipt JSON. Defaults to receipts/reference/forecast_receipt.json.",
    )
    parser.add_argument(
        "--reconstruction-receipt",
        type=Path,
        default=RECONSTRUCTION_RECEIPT,
        help="Hindcast reconstruction receipt JSON. Defaults to receipts/reference/reconstruction_receipt.json.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    def _resolve(path: Path) -> Path:
        return path if path.is_absolute() else PROJECT_ROOT / path

    forecast_receipt = load_json(_resolve(args.forecast_receipt))
    reconstruction_receipt = load_json(_resolve(args.reconstruction_receipt))

    for name, receipt in (
        ("forecast", forecast_receipt),
        ("reconstruction", reconstruction_receipt),
    ):
        error = _guard_receipt(name, receipt)
        if error is not None:
            print(f"\nBENCHMARK GATE: FAIL ({error})")
            return 1

    # Temporal admission (ADR-002 decision 3, second half): the gate's forecast
    # lane may not consume any fragment whose acquisition receipt classifies it
    # as anything but forecast_clean. Every entry of the binding manifest is
    # checked; camp2018 predates the receipt lane and is allowlisted inside
    # src/fetch/admission.py (pre-receipt-lane data, temporal law enforced by
    # H7 review), so today's locked Camp data passes unchanged.
    manifest_path = binding_manifest_path(PROJECT_ROOT)
    if manifest_path.exists():
        admission_errors = forecast_admission_errors(
            (PROJECT_ROOT / entry.path for entry in parse_manifest(manifest_path)),
            data_root=PROJECT_ROOT / "data",
            root=PROJECT_ROOT,
        )
        if admission_errors:
            print(f"\nBENCHMARK GATE: FAIL (temporal admission: {'; '.join(admission_errors)})")
            return 1

    python = sys.executable
    # Verify the exact manifest the receipts bind to, so the binding check and
    # the data verification can never target different files.
    verify = run_step(
        "Data manifest verification",
        [
            python,
            "scripts/acquire_verify.py",
            "--manifest",
            str(binding_manifest_path(PROJECT_ROOT)),
        ],
    )
    if verify.returncode != 0:
        print("\nBENCHMARK GATE: FAIL (data manifest verification failed)")
        return verify.returncode

    with tempfile.TemporaryDirectory(prefix="benchmark-gate-") as tmp_dir:
        tmp = Path(tmp_dir)

        # Forecast lane (PRIMARY): re-run the perimeter-blind ablation and read
        # its ignition-only leg.
        ablation_json = tmp / "perimeter_blind_ablation.json"
        ablation_summary = tmp / "perimeter_blind_ablation.md"
        ablation = run_step(
            "Perimeter-blind forecast (ablation)",
            [
                python,
                "scripts/ablation_perimeter_blind.py",
                "--receipt",
                str(ablation_json),
                "--summary",
                str(ablation_summary),
            ],
        )
        if ablation.returncode != 0:
            print("\nBENCHMARK GATE: FAIL (forecast ablation command failed)")
            return ablation.returncode
        forecast_results = compare_forecast(forecast_receipt, load_json(ablation_json))

        # Reconstruction lane (hindcast): Config D reconstruction.
        validation_json = tmp / "validate_reconstruction_config_d.json"
        validate = run_step(
            "Config D reconstruction (hindcast)",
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
        reconstruction_results = compare_metrics(reconstruction_receipt, load_json(validation_json))

    print_comparison_table("FORECAST lane (perimeter-blind, PRIMARY headline)", forecast_results)
    print_comparison_table("RECONSTRUCTION lane (hindcast, post-event)", reconstruction_results)

    all_results = forecast_results + reconstruction_results
    if all(result.passed for result in all_results):
        print("\nBENCHMARK GATE: PASS (both lanes)")
        return 0

    failed_lanes = []
    if not all(r.passed for r in forecast_results):
        failed_lanes.append("forecast")
    if not all(r.passed for r in reconstruction_results):
        failed_lanes.append("reconstruction")
    print(f"\nBENCHMARK GATE: FAIL (frozen metric mismatch in {', '.join(failed_lanes)} lane)")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
