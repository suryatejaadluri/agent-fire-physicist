from __future__ import annotations

import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
RECEIPT_DIR = ROOT / "receipts" / "runs" / "smoke_exposure_la2025"
HRRR_DIR = ROOT / "derived" / "external" / "hrrr_smoke_la2025"
FIRE_KEYS = ("eaton", "palisades")


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def analysis():
    return load_module(
        ROOT / "attic" / "smoke-exposure" / "analyze_smoke_exposure_la2025.py",
        "analyze_smoke_exposure_la2025_for_test",
    )


@pytest.fixture(scope="module")
def acquire():
    return load_module(
        ROOT / "attic" / "smoke-exposure" / "fetch_hrrr_smoke_la2025.py",
        "fetch_hrrr_smoke_la2025_for_test",
    )


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def test_build_features_windowed_integral_and_peak(analysis) -> None:
    hours = pd.DatetimeIndex([utc(2025, 1, 7, h) for h in range(6)])
    hourly = pd.DataFrame(
        {"b1": [0.0, 10.0, 20.0, 5.0, 0.0, 100.0], "b2": [0.0] * 6},
        index=hours,
    )
    points = pd.DataFrame({"building_id": ["b1", "b2"], "lat": [34.1, 34.2], "lon": [-118.2, -118.1]})
    windows = {
        "event": (utc(2025, 1, 7, 0), utc(2025, 1, 7, 6)),
        "first72h": (utc(2025, 1, 7, 1), utc(2025, 1, 7, 4)),
    }
    features = analysis.build_features(points, hourly, windows)
    b1 = features[features["building_id"] == "b1"].iloc[0]
    b2 = features[features["building_id"] == "b2"].iloc[0]
    assert b1["event_conc_hours_ugm3h"] == pytest.approx(135.0)
    assert b1["event_conc_peak_ugm3"] == pytest.approx(100.0)
    # window end is exclusive: hours 1, 2, 3 only
    assert b1["first72h_conc_hours_ugm3h"] == pytest.approx(35.0)
    assert b1["first72h_conc_peak_ugm3"] == pytest.approx(20.0)
    assert b1["event_hours_available"] == 6
    assert b1["first72h_hours_available"] == 3
    assert b2["event_conc_hours_ugm3h"] == 0.0
    assert b2["event_conc_peak_ugm3"] == 0.0


def test_build_features_empty_window(analysis) -> None:
    hours = pd.DatetimeIndex([utc(2025, 1, 7, 0)])
    hourly = pd.DataFrame({"b1": [42.0]}, index=hours)
    points = pd.DataFrame({"building_id": ["b1"], "lat": [34.1], "lon": [-118.2]})
    windows = {"event": (utc(2025, 2, 1, 0), utc(2025, 2, 2, 0))}
    features = analysis.build_features(points, hourly, windows)
    assert features.iloc[0]["event_conc_hours_ugm3h"] == 0.0
    assert features.iloc[0]["event_conc_peak_ugm3"] == 0.0
    assert features.iloc[0]["event_hours_available"] == 0


def test_feature_input_rejects_damage_columns(analysis) -> None:
    # Leakage guard: the feature path accepts locations only. Any DINS field
    # reaching it must raise, per docs/DATA_STANDARD.md.
    points = pd.DataFrame(
        {
            "building_id": ["b1"],
            "lat": [34.1],
            "lon": [-118.2],
            "damage_ordinal": [1],
        }
    )
    with pytest.raises(ValueError, match="forbidden columns"):
        analysis.build_features(points, hourly_ugm3=None, windows={})
    with pytest.raises(ValueError, match="forbidden columns"):
        analysis.sample_hourly_concentrations(points, fragments=[])


def test_nearest_grid_indices_picks_local_cell(analysis) -> None:
    # Synthetic 5x5 grid around the LA basin, HRRR-style 0-360 longitudes.
    grid_lats, grid_lons = np.meshgrid(
        np.linspace(34.0, 34.4, 5), np.linspace(241.6, 242.0, 5), indexing="ij"
    )
    flat_lats = grid_lats.ravel()
    flat_lons = grid_lons.ravel()
    indices = analysis.nearest_grid_indices(
        flat_lats,
        flat_lons,
        np.array([34.195, 34.0]),
        np.array([-118.105, -118.4]),  # negative degrees east
    )
    assert flat_lats[indices[0]] == pytest.approx(34.2)
    assert flat_lons[indices[0]] == pytest.approx(241.9)
    assert flat_lats[indices[1]] == pytest.approx(34.0)
    assert flat_lons[indices[1]] == pytest.approx(241.6)


def test_massden_byte_range_parsing(acquire) -> None:
    idx = (
        "1:0:d=2025010718:REFC:entire atmosphere:anl:\n"
        "2:1000:d=2025010718:MASSDEN:8 m above ground:anl:\n"
        "3:2500:d=2025010718:UGRD:10 m above ground:anl:\n"
    )
    assert acquire.massden_byte_range(idx) == (1000, 2499)
    # MASSDEN as the final message: open-ended range
    tail = (
        "1:0:d=2025010718:REFC:entire atmosphere:anl:\n"
        "2:1000:d=2025010718:MASSDEN:8 m above ground:anl:\n"
    )
    assert acquire.massden_byte_range(tail) == (1000, None)
    with pytest.raises(ValueError, match="exactly one MASSDEN"):
        acquire.massden_byte_range("1:0:d=2025010718:REFC:entire atmosphere:anl:\n")
    with pytest.raises(ValueError, match="exactly one MASSDEN"):
        acquire.massden_byte_range(idx + "4:3000:d=2025010718:MASSDEN:8 m above ground:anl:\n")


def test_acquisition_helper_defaults_to_untracked_derived_output(acquire) -> None:
    args = acquire.build_parser().parse_args([])
    rel_parts = Path(args.out_dir).relative_to(ROOT).parts
    assert rel_parts[0] == "derived"
    assert args.update_manifest is False


def test_decision_verdict_applies_preregistered_line(analysis) -> None:
    assert "CAPABILITY LINE MET" in analysis.decision_verdict(0.66)
    assert "CAPABILITY LINE MET" in analysis.decision_verdict(0.65)
    assert "NOT met" in analysis.decision_verdict(0.5661)
    assert "degenerate" in analysis.decision_verdict(None)


def test_event_windows_fixed_a_priori(analysis) -> None:
    for fire_key in FIRE_KEYS:
        windows = analysis.fire_windows(fire_key)
        assert windows["event"] == (utc(2025, 1, 7, 0), utc(2025, 2, 1, 0))
        start, end = windows["first72h"]
        assert (end - start).total_seconds() == 72 * 3600
    assert analysis.IGNITION_UTC["palisades"] == utc(2025, 1, 7, 18, 30)
    assert analysis.IGNITION_UTC["eaton"] == utc(2025, 1, 8, 2, 15)


receipt_missing = not (RECEIPT_DIR / "receipt.json").exists()


@pytest.mark.skipif(receipt_missing, reason="LA smoke exposure receipt not generated")
def test_receipt_schema_and_attestations() -> None:
    receipt = json.loads((RECEIPT_DIR / "receipt.json").read_text(encoding="utf-8"))
    for key in (
        "schema_version",
        "analysis",
        "smoke_source",
        "hrrr_smoke_verification",
        "methodology",
        "leakage_attestation",
        "pre_registered_primary",
        "decision_line",
        "fires",
        "pooled",
        "data_hashes",
    ):
        assert key in receipt, f"receipt missing {key}"
    assert receipt["analysis"] == "smoke_exposure_la2025"
    assert set(receipt["fires"]) == set(FIRE_KEYS)
    for fire_key in FIRE_KEYS:
        sample = receipt["fires"][fire_key]["sample"]
        assert sample["n"] == (
            sample["positives_intermediate"] + sample["negatives_no_damage"]
        )
        assert "decision_line_verdict" in receipt["fires"][fire_key]["interpretation"]
    assert "no parameter" in receipt["methodology"]["no_fit_attestation"]

    verification = receipt["hrrr_smoke_verification"]
    assert verification is not None, "MASSDEN availability evidence must be recorded"
    controls = [p for p in verification["probes"] if "negative_control" in p["label"]]
    event_probes = [p for p in verification["probes"] if "negative_control" not in p["label"]]
    assert event_probes, "at least one event-window probe is required"
    for probe in event_probes:
        assert probe.get("massden_fields", 0) > 0, (
            f"{probe['label']} shows no MASSDEN; the premise of this analysis fails"
        )
    assert any(p.get("massden_fields") == 0 for p in controls), (
        "the 2018 negative control must show zero MASSDEN fields (probe specificity)"
    )


@pytest.mark.skipif(receipt_missing, reason="LA smoke exposure receipt not generated")
def test_receipt_metrics_recompute_from_tracked_features() -> None:
    # Builder rule: never hard-code a metric. The committed per-building CSVs
    # must reproduce the committed AUCs exactly.
    sklearn_metrics = pytest.importorskip("sklearn.metrics")
    roc_auc_score = sklearn_metrics.roc_auc_score

    receipt = json.loads((RECEIPT_DIR / "receipt.json").read_text(encoding="utf-8"))
    primary = receipt["pre_registered_primary"]
    for fire_key in FIRE_KEYS:
        df = pd.read_csv(RECEIPT_DIR / f"{fire_key}_per_building_features.csv")
        labels = df["is_intermediate"].astype(bool)
        metrics = receipt["fires"][fire_key]["metrics"]

        recomputed = roc_auc_score(labels, df[primary])
        recorded = metrics[f"{primary}_intermediate_vs_no_damage_auc"]["auc"]
        assert recorded == pytest.approx(recomputed, abs=1e-12)

        for column, key in (
            ("engine_intensity_score", "baseline_engine_intermediate_vs_no_damage_auc"),
            ("distance_score", "baseline_distance_intermediate_vs_no_damage_auc"),
        ):
            assert metrics[key]["auc"] == pytest.approx(
                roc_auc_score(labels, df[column]), abs=1e-12
            )


@pytest.mark.skipif(receipt_missing, reason="LA smoke exposure receipt not generated")
def test_receipt_uses_exact_sample_manifests() -> None:
    for fire_key in FIRE_KEYS:
        manifest = json.loads(
            (RECEIPT_DIR / f"{fire_key}_sample_manifest.json").read_text(encoding="utf-8")
        )
        expected_ids = sorted(row["building_id"] for row in manifest["labels"])
        df = pd.read_csv(RECEIPT_DIR / f"{fire_key}_per_building_features.csv")
        assert sorted(df["building_id"]) == expected_ids
        assert all(bid.startswith(f"{fire_key}-") for bid in expected_ids)


@pytest.mark.skipif(receipt_missing, reason="LA smoke exposure receipt not generated")
def test_samples_are_distance_matched_within_bands() -> None:
    # The matching discipline invariant: within every distance band, the number
    # of matched No Damage buildings equals the number of intermediates.
    for fire_key in FIRE_KEYS:
        manifest = json.loads(
            (RECEIPT_DIR / f"{fire_key}_sample_manifest.json").read_text(encoding="utf-8")
        )
        rows = pd.DataFrame(manifest["labels"])
        per_band = rows.groupby("distance_band")["is_intermediate"].agg(["sum", "count"])
        assert (per_band["sum"] * 2 == per_band["count"]).all(), (
            f"{fire_key}: distance bands are not 1:1 matched"
        )


hrrr_missing = not (HRRR_DIR / "acquisition_report.json").exists()
regen_enabled = os.environ.get("RUN_LA_SMOKE_REGEN") == "1"


@pytest.mark.skipif(
    receipt_missing or hrrr_missing or not regen_enabled,
    reason=(
        "full regeneration reruns the frozen engine on both fires (~minutes); "
        "set RUN_LA_SMOKE_REGEN=1 with HRRR fragments acquired locally"
    ),
)
def test_full_analysis_regenerates_receipt(tmp_path: Path) -> None:
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "attic" / "smoke-exposure" / "analyze_smoke_exposure_la2025.py"),
            "--output-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    regenerated = json.loads((tmp_path / "receipt.json").read_text(encoding="utf-8"))
    committed = json.loads((RECEIPT_DIR / "receipt.json").read_text(encoding="utf-8"))
    for fire_key in FIRE_KEYS:
        assert regenerated["fires"][fire_key]["metrics"] == committed["fires"][fire_key]["metrics"]
    assert regenerated["pooled"]["metrics"] == committed["pooled"]["metrics"]
