#!/usr/bin/env python3
"""Frozen dual-lane benchmark gate for the Camp Fire physics layer.

The gate is intentionally evaluation-only: it verifies locked data and then
recomputes and freezes TWO receipts, never training or fitting a model.

  - receipts/reference/forecast_receipt.json (PRIMARY / headline): the perimeter-blind forecast.
    The gate re-runs scripts/ablation_perimeter_blind.py and reads its
    ignition_point_only leg (overall ~0.6708 / edge ~0.7424).
  - receipts/reference/reconstruction_receipt.json (hindcast lane): the Config D reconstruction that
    conditions on the observed final perimeter (overall ~0.7104 / edge ~0.8141).
    Recomputed via scripts/validate_reconstruction.py --config D.

Both receipts are tolerance-capped and manifest-bound. The gate fails if either
lane drifts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_paths import resolve_manifest_path  # noqa: E402  (path bootstrap must precede import)

FORECAST_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "forecast_receipt.json"
RECONSTRUCTION_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "reconstruction_receipt.json"

# Hard ceiling on the pass/fail tolerance. The receipt is PR-editable, so it may
# request a *tighter* tolerance but never a looser one. A receipt asking for
# anything above this cap fails the gate outright -- widening the tolerance is a
# way to smuggle a drifted metric past the frozen benchmark.
MAX_TOLERANCE = 0.005

# Both gate lanes measure the Camp Fire, so the receipts bind to the camp2018
# event's locked manifest: data/events/camp2018/MANIFEST.sha256 in the ADR-001
# event-pack layout, falling back to the legacy data/MANIFEST.sha256 on an
# unmigrated tree.
CAMP_EVENT = "camp2018"


def binding_manifest_path(root: Path) -> Path:
    """The manifest file the reference receipts bind to, resolved for ``root``."""
    return resolve_manifest_path(CAMP_EVENT, root=root / "data")


def receipt_tolerance(receipt: dict[str, Any]) -> float:
    """Tolerance requested by the receipt itself."""
    return float(receipt["expected"]["tolerance"])


def tolerance_error(receipt: dict[str, Any]) -> str | None:
    """Return a failure reason if the receipt requests a looser tolerance than the cap."""
    requested = receipt_tolerance(receipt)
    if requested > MAX_TOLERANCE:
        return (
            f"receipt tolerance {requested:g} exceeds hard cap {MAX_TOLERANCE:g}; "
            "the gate refuses to loosen the frozen-metric tolerance"
        )
    return None


def effective_tolerance(receipt: dict[str, Any]) -> float:
    """Tolerance actually used for comparison: never looser than the hard cap."""
    return min(receipt_tolerance(receipt), MAX_TOLERANCE)


def manifest_digest(root: Path) -> str:
    """SHA-256 of the locked data manifest file at run time."""
    return hashlib.sha256(binding_manifest_path(root).read_bytes()).hexdigest()


def manifest_binding_error(receipt: dict[str, Any], root: Path) -> str | None:
    """Return a failure reason if the receipt is not bound to the current manifest.

    The receipt names the exact ``data_manifest_sha256`` it was measured against.
    If that digest is missing, or does not match the SHA-256 of the manifest file
    on disk, the receipt and the data have drifted apart and the gate must fail.
    """
    expected = receipt.get("data_manifest_sha256")
    if not expected:
        return "receipt is missing data_manifest_sha256; cannot bind receipt to locked data"
    manifest_path = binding_manifest_path(root)
    if not manifest_path.exists():
        return f"data manifest not found for binding check: {manifest_path}"
    actual = manifest_digest(root)
    if expected != actual:
        return (
            "receipt data_manifest_sha256 does not match the manifest on disk "
            f"({manifest_path}): receipt={expected} actual={actual}"
        )
    return None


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
    tolerance = effective_tolerance(receipt)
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


def compare_forecast(receipt: dict[str, Any], ablation_report: dict[str, Any]) -> list[GateResult]:
    """Compare forecast_receipt to the ablation's perimeter-blind ignition-only leg."""
    expected = receipt["expected"]
    tolerance = effective_tolerance(receipt)
    leg = ablation_report["metrics"]["ignition_point_only"]
    return [
        GateResult(
            name="overall_auc",
            actual=metric_value(leg, "overall", "auc"),
            expected=float(expected["overall_auc"]),
            tolerance=tolerance,
        ),
        GateResult(
            name="edge_auc",
            actual=metric_value(leg, "edge", "auc"),
            expected=float(expected["edge_auc"]),
            tolerance=tolerance,
        ),
    ]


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
