"""Forecast-mode temporal admission (ADR-002 decision 3, second half).

Fixture acquisition receipts prove both directions on synthetic roots: a
receipt-classified non-forecast_clean fragment is refused by the forecast
entrypoints, a forecast_clean fragment is admitted, and camp2018 (pre-receipt
lane) stays exempt. No locked data or network is touched.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from src.fetch.admission import (
    PRE_RECEIPT_LANE_EVENTS,
    TemporalAdmissionError,
    acquisition_temporal_classes,
    assert_forecast_admissible,
    forecast_admission_errors,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]

EVENT = "evtest"
CLEAN_DIGEST = "1" * 64
POST_DIGEST = "2" * 64
DERIVED_DIGEST = "3" * 64
WINDOW_DIGEST = "4" * 64

CLEAN_REL = f"data/events/{EVENT}/rasters/ndvi_pre.tif"
POST_REL = f"data/events/{EVENT}/perimeter/final.geojson"
DERIVED_REL = f"data/events/{EVENT}/labels/points.csv"
WINDOW_REL = f"data/events/{EVENT}/rasters/during.tif"


def write_fixture_receipt(root: Path, event: str = EVENT) -> Path:
    """A minimal acquisition receipt in the committed schema: records carry
    temporal_class + staged-file digests, transforms inherit ``from`` their
    source record, and ``files`` maps pack paths to digests."""
    receipt = {
        "kind": "acquisition_pack",
        "schema": "acquisition_pack_v1",
        "event": event,
        "records": [
            {
                "request_id": "clean_raster",
                "status": "fetched",
                "temporal_class": "forecast_clean",
                "files": {f"derived/staging/{event}/rasters/ndvi_pre.tif": CLEAN_DIGEST},
            },
            {
                "request_id": "post_perimeter",
                "status": "fetched",
                "temporal_class": "post_event_evaluation_only",
                "files": {f"derived/staging/{event}/perimeter/final.geojson": POST_DIGEST},
            },
            {
                "request_id": "window_raster",
                "status": "fetched",
                "temporal_class": "event_window",
                "files": {f"derived/staging/{event}/rasters/during.tif": WINDOW_DIGEST},
            },
        ],
        "transforms": [
            {
                "transform_id": "points_from_post",
                "kind": "geojson_to_csv",
                "from": "post_perimeter",
                "output": "labels/points.csv",
                "status": "derived",
                "sha256": DERIVED_DIGEST,
            }
        ],
        "files": {
            CLEAN_REL: CLEAN_DIGEST,
            POST_REL: POST_DIGEST,
            DERIVED_REL: DERIVED_DIGEST,
            WINDOW_REL: WINDOW_DIGEST,
        },
    }
    path = root / "receipts" / "runs" / f"acquire_{event}_20260101" / "receipt.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return path


def test_camp2018_is_the_only_pre_receipt_lane_event() -> None:
    assert PRE_RECEIPT_LANE_EVENTS == frozenset({"camp2018"})


def test_temporal_classes_join_records_and_transforms_by_digest(tmp_path: Path) -> None:
    write_fixture_receipt(tmp_path)
    classes = acquisition_temporal_classes(EVENT, root=tmp_path)
    assert classes == {
        CLEAN_REL: "forecast_clean",
        POST_REL: "post_event_evaluation_only",
        DERIVED_REL: "post_event_evaluation_only",  # inherited from its source record
        WINDOW_REL: "event_window",
    }


def test_forecast_refuses_non_clean_and_admits_clean(tmp_path: Path) -> None:
    write_fixture_receipt(tmp_path)
    data_root = tmp_path / "data"

    admitted = forecast_admission_errors(
        [data_root / f"events/{EVENT}/rasters/ndvi_pre.tif"],
        data_root=data_root,
        root=tmp_path,
    )
    assert admitted == []

    refused = forecast_admission_errors(
        [
            data_root / f"events/{EVENT}/perimeter/final.geojson",
            data_root / f"events/{EVENT}/labels/points.csv",
            data_root / f"events/{EVENT}/rasters/during.tif",
        ],
        data_root=data_root,
        root=tmp_path,
    )
    assert len(refused) == 3
    assert all("ADR-002 decision 3" in error for error in refused)
    assert any("temporal_class=post_event_evaluation_only" in error for error in refused)
    assert any("temporal_class=event_window" in error for error in refused)


def test_assert_forecast_admissible_raises_loudly(tmp_path: Path) -> None:
    write_fixture_receipt(tmp_path)
    data_root = tmp_path / "data"
    with pytest.raises(TemporalAdmissionError, match="forecast mode refuses"):
        assert_forecast_admissible(
            [data_root / f"events/{EVENT}/perimeter/final.geojson"],
            data_root=data_root,
            root=tmp_path,
        )


def test_camp2018_legacy_inputs_are_exempt(tmp_path: Path) -> None:
    # Pre-receipt-lane data: even a hostile receipt classifying camp2018 bytes
    # as post-event must not fire here — the temporal law for camp2018 is
    # enforced by H7 review, not by this mechanical gate.
    write_fixture_receipt(tmp_path, event="camp2018")
    data_root = tmp_path / "data"
    errors = forecast_admission_errors(
        [
            data_root / "raw/camp_fire_full_with_addresses.csv",
            data_root / "events/camp2018/perimeter/final.geojson",
        ],
        data_root=data_root,
        root=tmp_path,
    )
    assert errors == []


def test_unreceipted_pack_is_not_refused(tmp_path: Path) -> None:
    # No acquisition receipt -> nothing the machine can enforce; absence of a
    # receipt is the H7 reviewer's jurisdiction.
    data_root = tmp_path / "data"
    errors = forecast_admission_errors(
        [data_root / "events/otherevent/rasters/x.tif"],
        data_root=data_root,
        root=tmp_path,
    )
    assert errors == []


def test_paths_outside_the_data_root_are_ignored(tmp_path: Path) -> None:
    errors = forecast_admission_errors(
        [tmp_path / "elsewhere/file.tif"],
        data_root=tmp_path / "data",
        root=tmp_path,
    )
    assert errors == []


# ---------------------------------------------------------------------------
# Entrypoint wiring: both forecast entrypoints must actually run the check.
# ---------------------------------------------------------------------------


def test_ablation_wires_the_admission_check() -> None:
    source = (PROJECT_ROOT / "scripts" / "ablation_perimeter_blind.py").read_text(encoding="utf-8")
    assert "assert_forecast_admissible(blind_input_paths" in source, (
        "the perimeter-blind ablation (forecast mode) must pass its blind "
        "inputs through the ADR-002 decision 3 temporal admission check"
    )


def _gate_fixture_root(tmp_path: Path, temporal_class: str) -> tuple[Path, Path, Path]:
    """A synthetic gate root: binding manifest listing one receipted evtest
    file with the given class, plus tolerance-capped receipts bound to it."""
    root = tmp_path / "gateroot"
    receipt_path = write_fixture_receipt(root)
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    for record in receipt["records"]:
        record["temporal_class"] = temporal_class
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")

    manifest = root / "data" / "events" / "camp2018" / "MANIFEST.sha256"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(f"{POST_DIGEST}  {POST_REL}\n", encoding="utf-8")
    manifest_sha = hashlib.sha256(manifest.read_bytes()).hexdigest()

    reference = {
        "expected": {"overall_auc": 0.5, "edge_auc": 0.5, "tolerance": 0.005},
        "data_manifest_sha256": manifest_sha,
    }
    forecast = root / "forecast_receipt.json"
    reconstruction = root / "reconstruction_receipt.json"
    forecast.write_text(json.dumps(reference), encoding="utf-8")
    reconstruction.write_text(json.dumps(reference), encoding="utf-8")
    return root, forecast, reconstruction


def test_benchmark_gate_refuses_non_clean_manifest_entry(tmp_path, monkeypatch, capsys) -> None:
    import scripts.benchmark_gate as gate

    root, forecast, reconstruction = _gate_fixture_root(tmp_path, "post_event_evaluation_only")
    monkeypatch.setattr(gate, "PROJECT_ROOT", root)
    code = gate.main(
        ["--forecast-receipt", str(forecast), "--reconstruction-receipt", str(reconstruction)]
    )
    out = capsys.readouterr().out
    assert code == 1
    assert "temporal admission" in out
    assert "temporal_class=post_event_evaluation_only" in out


def test_benchmark_gate_admits_clean_manifest_entry(tmp_path, monkeypatch, capsys) -> None:
    # With every receipt-classified fragment forecast_clean the admission check
    # stays silent; the gate proceeds to (and fails at) data verification,
    # because the synthetic root carries no verifier script — which proves the
    # refusal above came from the admission check alone.
    import scripts.benchmark_gate as gate

    root, forecast, reconstruction = _gate_fixture_root(tmp_path, "forecast_clean")
    monkeypatch.setattr(gate, "PROJECT_ROOT", root)
    code = gate.main(
        ["--forecast-receipt", str(forecast), "--reconstruction-receipt", str(reconstruction)]
    )
    out = capsys.readouterr().out
    assert code != 0
    assert "temporal admission" not in out
    assert "data manifest verification failed" in out
