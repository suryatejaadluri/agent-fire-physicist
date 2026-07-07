"""Dual-lane gate tests: the gate freezes both the forecast (headline) and the
reconstruction (hindcast) receipts, and reads the forecast metric from the
perimeter-blind ablation's ignition-only leg."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.benchmark_gate import (
    FORECAST_RECEIPT,
    RECONSTRUCTION_RECEIPT,
    compare_forecast,
    load_json,
    manifest_binding_error,
    tolerance_error,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = PROJECT_ROOT / "data" / "MANIFEST.sha256"

_FORECAST_EXPECTED = {"overall_auc": 0.670801281796669, "edge_auc": 0.7424089999271515}


def _ablation_report(overall: float, edge: float) -> dict:
    return {"metrics": {"ignition_point_only": {"overall": {"auc": overall}, "edge": {"auc": edge}}}}


def _forecast_receipt(tolerance: float = 0.005) -> dict:
    return {
        "expected": {**_FORECAST_EXPECTED, "tolerance": tolerance},
        "data_manifest_sha256": "0" * 64,
    }


def test_compare_forecast_reads_ignition_only_leg_and_passes() -> None:
    report = _ablation_report(0.670801281796669, 0.7424089999271515)
    results = compare_forecast(_forecast_receipt(), report)
    assert [r.name for r in results] == ["overall_auc", "edge_auc"]
    assert all(r.passed for r in results)


def test_compare_forecast_fails_on_drift() -> None:
    report = _ablation_report(0.60, 0.70)  # both well outside tolerance
    results = compare_forecast(_forecast_receipt(), report)
    assert not all(r.passed for r in results)


def test_both_default_receipts_exist() -> None:
    assert FORECAST_RECEIPT.exists(), "forecast_receipt.json (primary) is missing"
    assert RECONSTRUCTION_RECEIPT.exists(), "reconstruction_receipt.json (hindcast) is missing"


def test_both_default_receipts_have_capped_tolerance() -> None:
    assert tolerance_error(load_json(FORECAST_RECEIPT)) is None
    assert tolerance_error(load_json(RECONSTRUCTION_RECEIPT)) is None


def test_forecast_receipt_headline_numbers() -> None:
    expected = load_json(FORECAST_RECEIPT)["expected"]
    assert expected["overall_auc"] == _FORECAST_EXPECTED["overall_auc"]
    assert expected["edge_auc"] == _FORECAST_EXPECTED["edge_auc"]


@pytest.mark.skipif(
    not MANIFEST_PATH.exists(),
    reason="locked data manifest not present (CI runners carry no data tree)",
)
def test_both_default_receipts_are_manifest_bound() -> None:
    assert manifest_binding_error(load_json(FORECAST_RECEIPT), PROJECT_ROOT) is None
    assert manifest_binding_error(load_json(RECONSTRUCTION_RECEIPT), PROJECT_ROOT) is None
