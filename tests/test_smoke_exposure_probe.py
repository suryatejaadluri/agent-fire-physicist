from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
RECEIPT_DIR = ROOT / "receipts" / "runs" / "smoke_exposure_probe"
SAMPLE_DIR = ROOT / "receipts" / "blind_spot_agent_probe"
HMS_DIR = ROOT / "derived" / "external" / "hms"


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
        ROOT / "attic" / "smoke-exposure" / "analyze_smoke_exposure.py",
        "analyze_smoke_exposure_for_test",
    )


def utc(*args: int) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def test_parse_hms_time_day_of_year(analysis) -> None:
    assert analysis.parse_hms_time("2018312 1400") == utc(2018, 11, 8, 14, 0)
    assert analysis.parse_hms_time("2018313 0100") == utc(2018, 11, 9, 1, 0)
    with pytest.raises(ValueError):
        analysis.parse_hms_time("not a time")


def test_density_mapping_fixed_a_priori(analysis) -> None:
    assert analysis.density_to_ugm3("Light") == 5.0
    assert analysis.density_to_ugm3(" heavy ") == 27.0
    assert analysis.density_to_ugm3("16.000") == 16.0
    assert analysis.density_to_ugm3("Unknown") is None
    assert analysis.density_to_ugm3(float("nan")) is None
    assert analysis.density_to_ugm3(None) is None


def test_integrate_max_density_no_double_count(analysis) -> None:
    # Nested Light/Medium/Heavy plumes over the same two hours must integrate
    # the MAX density, not the sum of all three.
    intervals = [
        (utc(2018, 11, 8, 14), utc(2018, 11, 8, 16), 5.0),
        (utc(2018, 11, 8, 14), utc(2018, 11, 8, 16), 16.0),
        (utc(2018, 11, 8, 14), utc(2018, 11, 8, 16), 27.0),
    ]
    result = analysis.integrate_max_density(intervals, utc(2018, 11, 8), utc(2018, 11, 9))
    assert result["smoke_hours_weighted"] == pytest.approx(27.0 * 2)
    assert result["smoke_hours_any"] == pytest.approx(2.0)
    assert result["smoke_hours_heavy"] == pytest.approx(2.0)
    assert result["smoke_peak_ugm3"] == 27.0
    assert result["smoke_days"] == 1.0


def test_integrate_max_density_disjoint_and_clipping(analysis) -> None:
    intervals = [
        (utc(2018, 11, 8, 22), utc(2018, 11, 9, 2), 16.0),  # crosses midnight
        (utc(2018, 11, 10, 10), utc(2018, 11, 10, 12), 5.0),
        (utc(2018, 11, 20, 0), utc(2018, 11, 20, 4), 27.0),  # outside window
    ]
    window_start, window_end = utc(2018, 11, 8), utc(2018, 11, 12)
    result = analysis.integrate_max_density(intervals, window_start, window_end)
    assert result["smoke_hours_weighted"] == pytest.approx(16.0 * 4 + 5.0 * 2)
    assert result["smoke_hours_any"] == pytest.approx(6.0)
    assert result["smoke_hours_heavy"] == 0.0
    assert result["smoke_peak_ugm3"] == 16.0
    assert result["smoke_days"] == 3.0  # Nov 8, 9, 10


def test_integrate_max_density_empty(analysis) -> None:
    result = analysis.integrate_max_density([], utc(2018, 11, 8), utc(2018, 11, 9))
    assert result["smoke_hours_weighted"] == 0.0
    assert result["smoke_hours_any"] == 0.0
    assert result["smoke_peak_ugm3"] == 0.0
    assert result["smoke_days"] == 0.0


def test_feature_input_rejects_damage_columns(analysis) -> None:
    # Leakage guard: the feature path accepts locations only. Any DINS field
    # reaching it must raise, per docs/DATA_STANDARD.md.
    points = pd.DataFrame(
        {
            "building_id": ["b1"],
            "lat": [39.76],
            "lon": [-121.62],
            "damage_ordinal": [1],
        }
    )
    with pytest.raises(ValueError, match="forbidden columns"):
        analysis.build_features(points, plumes=None)


def test_build_features_on_synthetic_plumes(analysis) -> None:
    gpd = pytest.importorskip("geopandas")
    from shapely.geometry import box

    plumes = gpd.GeoDataFrame(
        {
            "start_utc": [utc(2018, 11, 8, 14), utc(2018, 11, 8, 16)],
            "end_utc": [utc(2018, 11, 8, 16), utc(2018, 11, 8, 18)],
            "density_ugm3": [27.0, 5.0],
            "geometry": [box(-122.0, 39.0, -121.0, 40.0), box(-122.0, 39.0, -121.0, 40.0)],
        },
        crs="EPSG:4326",
    )
    points = pd.DataFrame(
        {
            "building_id": ["inside", "outside"],
            "lat": [39.76, 45.0],
            "lon": [-121.62, -100.0],
        }
    )
    features = analysis.build_features(points, plumes)
    inside = features[features["building_id"] == "inside"].iloc[0]
    outside = features[features["building_id"] == "outside"].iloc[0]
    assert inside["event_smoke_hours_weighted"] == pytest.approx(27.0 * 2 + 5.0 * 2)
    assert inside["event_smoke_peak_ugm3"] == 27.0
    assert outside["event_smoke_hours_weighted"] == 0.0
    assert outside["event_smoke_peak_ugm3"] == 0.0


def test_acquisition_helper_defaults_to_untracked_derived_output() -> None:
    module = load_module(
        ROOT / "attic" / "smoke-exposure" / "fetch_hms_smoke.py", "fetch_hms_smoke_for_test"
    )
    args = module.build_parser().parse_args([])
    rel_parts = Path(args.out_dir).relative_to(ROOT).parts
    assert rel_parts[0] == "derived"
    assert args.update_manifest is False


receipt_missing = not (RECEIPT_DIR / "receipt.json").exists()


@pytest.mark.skipif(receipt_missing, reason="smoke exposure receipt not generated")
def test_receipt_schema_and_attestations() -> None:
    receipt = json.loads((RECEIPT_DIR / "receipt.json").read_text(encoding="utf-8"))
    for key in (
        "schema_version",
        "analysis",
        "sample",
        "smoke_source",
        "hrrr_smoke_verification",
        "methodology",
        "leakage_attestation",
        "pre_registered_primary",
        "metrics",
        "interpretation",
        "data_hashes",
    ):
        assert key in receipt, f"receipt missing {key}"
    assert receipt["analysis"] == "smoke_exposure_probe"
    assert receipt["sample"]["n"] == (
        receipt["sample"]["positives_intermediate"] + receipt["sample"]["negatives_no_damage"]
    )
    assert "no parameter" in receipt["methodology"]["no_fit_attestation"]

    verification = receipt["hrrr_smoke_verification"]
    assert verification is not None, "HRRR availability evidence must be recorded"
    control = [p for p in verification["probes"] if "control" in p["label"]]
    event_probes = [p for p in verification["probes"] if "control" not in p["label"]]
    assert any(p.get("massden_fields", 0) > 0 for p in control), (
        "positive control must prove the probe finds MASSDEN where it exists"
    )
    for probe in event_probes:
        if "massden_fields" in probe:
            assert probe["massden_fields"] == 0, (
                f"{probe['label']} unexpectedly contains MASSDEN; the substitution "
                "rationale would be invalid"
            )


@pytest.mark.skipif(receipt_missing, reason="smoke exposure receipt not generated")
def test_receipt_metrics_recompute_from_tracked_features() -> None:
    # Builder rule: never hard-code a metric. The committed per-building CSV
    # must reproduce the committed AUCs exactly. AUC uses the eval-only
    # sklearn.metrics exemption; sklearn is deliberately absent from CI, so skip
    # there like the other dependency-gated tests rather than weakening the guard.
    pytest.importorskip("sklearn.metrics")
    from sklearn.metrics import roc_auc_score

    receipt = json.loads((RECEIPT_DIR / "receipt.json").read_text(encoding="utf-8"))
    df = pd.read_csv(RECEIPT_DIR / "per_building_features.csv")
    labels = df["is_intermediate"].astype(bool)

    primary = receipt["pre_registered_primary"]
    recomputed = roc_auc_score(labels, df[primary])
    recorded = receipt["metrics"][f"{primary}_intermediate_vs_no_damage_auc"]["auc"]
    assert recorded == pytest.approx(recomputed, abs=1e-12)

    for column, key in (
        ("engine_intensity_score", "baseline_engine_intermediate_vs_no_damage_auc"),
        ("distance_score", "baseline_distance_intermediate_vs_no_damage_auc"),
    ):
        assert receipt["metrics"][key]["auc"] == pytest.approx(
            roc_auc_score(labels, df[column]), abs=1e-12
        )


@pytest.mark.skipif(receipt_missing, reason="smoke exposure receipt not generated")
def test_receipt_uses_exact_probe_sample() -> None:
    manifest = json.loads((SAMPLE_DIR / "sample_manifest.json").read_text(encoding="utf-8"))
    expected_ids = sorted(row["building_id"] for row in manifest["labels"])
    df = pd.read_csv(RECEIPT_DIR / "per_building_features.csv")
    assert sorted(df["building_id"]) == expected_ids


hms_missing = not any(HMS_DIR.glob("hms_smoke*.shp"))


@pytest.mark.skipif(
    receipt_missing or hms_missing, reason="HMS smoke shapefiles not acquired locally"
)
def test_full_analysis_regenerates_receipt(tmp_path: Path) -> None:
    import subprocess

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "attic" / "smoke-exposure" / "analyze_smoke_exposure.py"),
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
    assert regenerated["metrics"] == committed["metrics"]
