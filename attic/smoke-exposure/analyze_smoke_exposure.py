#!/usr/bin/env python3
"""Per-building cumulative smoke exposure vs DINS intermediate damage classes.

Hypothesis under test: per-building cumulative smoke exposure predicts the DINS
intermediate damage classes (Affected/Minor/Major on standing homes) better
than the existing signals, which all failed at this on the distance-matched
blind-spot probe sample (engine 0.565, distance 0.507, LLM agents ~0.55).

This is result-claiming evaluation code only. It fits no models, learns no
weights, and uses DINS damage labels only to compute evaluation metrics.

Smoke source substitution (documented honestly): HRRR near-surface smoke
(MASSDEN) does not exist in the public archive for November 2018 — it entered
operational HRRR with v4 in December 2020. The acquisition report records the
GRIB-index probes proving this. The fallback observational product is the NOAA
NESDIS Hazard Mapping System (HMS) smoke polygons: analyst-drawn, GOES-derived
plume extents with Light/Medium/Heavy density classes and per-observation UTC
time windows, published operationally during the event. HMS describes COLUMN
smoke extent, not surface concentration, so the feature is a density-weighted
plume-hours integral, not true surface concentration-hours.

Exposure feature: for each building point, integrate over time the maximum
density class of any containing plume polygon (sweep line over the polygon
observation windows), clipped to a fixed analysis window. All parameters
(density mapping, windows, 50/50 rank blend) are fixed a priori; nothing is
tuned against labels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.analyze_feature_attribution import rank_average_blend  # noqa: E402
from scripts.analyze_intermediate_damage import auc_metric, spearman_metric  # noqa: E402

SCHEMA_VERSION = 1
ANALYSIS_NAME = "smoke_exposure_probe"

DEFAULT_SAMPLE_DIR = PROJECT_ROOT / "receipts" / "blind_spot_agent_probe"
DEFAULT_HMS_DIR = PROJECT_ROOT / "derived" / "external" / "hms"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "receipts" / "runs" / "smoke_exposure_probe"

# NOAA HMS density convention, fixed a priori (micrograms per cubic meter).
DENSITY_UGM3 = {"Light": 5.0, "Medium": 16.0, "Heavy": 27.0}
HEAVY_UGM3 = DENSITY_UGM3["Heavy"]

# Analysis windows, fixed a priori (UTC). The event window covers ignition
# (2018-11-08) through full containment (2018-11-25). The first-72h window
# starts at the documented ignition time (~06:33 PST = 14:33 UTC, rounded to
# 14:30 UTC) and covers the period in which nearly all structure damage
# occurred.
EVENT_WINDOW = (
    datetime(2018, 11, 8, 0, 0, tzinfo=timezone.utc),
    datetime(2018, 11, 26, 0, 0, tzinfo=timezone.utc),
)
FIRST72H_WINDOW = (
    datetime(2018, 11, 8, 14, 30, tzinfo=timezone.utc),
    datetime(2018, 11, 11, 14, 30, tzinfo=timezone.utc),
)
WINDOWS = {"event": EVENT_WINDOW, "first72h": FIRST72H_WINDOW}

# Pre-registered primary metric, declared before any result was computed.
PRE_REGISTERED_PRIMARY = "event_smoke_hours_weighted"

# Paired bootstrap over sample rows for AUC deltas (fixed procedure, fixed seed;
# quantifies sampling noise only — nothing is estimated from labels).
BOOTSTRAP_SEED = 20260706
BOOTSTRAP_RESAMPLES = 10_000

FEATURE_COLUMNS = [
    f"{prefix}_{name}"
    for prefix in WINDOWS
    for name in (
        "smoke_hours_weighted",
        "smoke_hours_any",
        "smoke_hours_heavy",
        "smoke_peak_ugm3",
        "smoke_days",
    )
]

# Feature construction may see only these columns; every DINS field is
# evaluation-only and must never reach the feature path.
ALLOWED_FEATURE_INPUT_COLUMNS = {"building_id", "lat", "lon"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def parse_hms_time(value: str) -> datetime:
    """Parse an HMS timestamp like '2018312 1400' (YYYYDDD HHMM, UTC)."""

    text = str(value).strip()
    return datetime.strptime(text, "%Y%j %H%M").replace(tzinfo=timezone.utc)


def density_to_ugm3(value: Any) -> float | None:
    """Map an HMS density attribute to micrograms per cubic meter, else None."""

    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = str(value).strip().title()
    if text in DENSITY_UGM3:
        return DENSITY_UGM3[text]
    try:
        numeric = float(text)
    except ValueError:
        return None
    return numeric if numeric in DENSITY_UGM3.values() else None


def load_hms_plumes(hms_dir: Path) -> tuple[Any, dict[str, Any]]:
    """Load all HMS smoke shapefiles into one GeoDataFrame with parsed fields."""

    import geopandas as gpd

    shp_paths = sorted(hms_dir.glob("hms_smoke*.shp"))
    if not shp_paths:
        raise FileNotFoundError(
            f"no HMS smoke shapefiles under {hms_dir}; run "
            "attic/smoke-exposure/fetch_hms_smoke.py first"
        )

    frames = []
    dropped = {"unparseable_time": 0, "unknown_density": 0, "empty_geometry": 0}
    for path in shp_paths:
        gdf = gpd.read_file(path)
        if gdf.crs is None:
            gdf = gdf.set_crs("EPSG:4326")
        else:
            gdf = gdf.to_crs("EPSG:4326")
        rows = []
        for _, row in gdf.iterrows():
            if row.geometry is None or row.geometry.is_empty:
                dropped["empty_geometry"] += 1
                continue
            density = density_to_ugm3(row.get("Density"))
            if density is None:
                dropped["unknown_density"] += 1
                continue
            try:
                start = parse_hms_time(row["Start"])
                end = parse_hms_time(row["End"])
            except (ValueError, TypeError, KeyError):
                dropped["unparseable_time"] += 1
                continue
            if end <= start:
                dropped["unparseable_time"] += 1
                continue
            rows.append(
                {
                    "source_file": path.name,
                    "start_utc": start,
                    "end_utc": end,
                    "density_ugm3": density,
                    "geometry": row.geometry,
                }
            )
        if rows:
            frames.append(gpd.GeoDataFrame(rows, crs="EPSG:4326"))

    if not frames:
        raise ValueError(f"all HMS polygons under {hms_dir} were dropped during parsing")
    plumes = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs="EPSG:4326")
    summary = {
        "files_loaded": [p.name for p in shp_paths],
        "polygons_used": int(len(plumes)),
        "polygons_dropped": dropped,
    }
    return plumes, summary


def integrate_max_density(
    intervals: list[tuple[datetime, datetime, float]],
    window_start: datetime,
    window_end: datetime,
) -> dict[str, float]:
    """Integrate the max plume density over time within a window (sweep line).

    Overlapping observation windows (e.g. nested Light/Medium/Heavy polygons or
    two satellites covering the same hours) never double count: at every moment
    the exposure rate is the MAXIMUM density among covering plumes.
    """

    clipped = []
    for start, end, density in intervals:
        lo = max(start, window_start)
        hi = min(end, window_end)
        if hi > lo:
            clipped.append((lo, hi, density))

    weighted = 0.0
    any_hours = 0.0
    heavy_hours = 0.0
    peak = 0.0
    covered_days: set[str] = set()
    bounds = sorted({t for lo, hi, _ in clipped for t in (lo, hi)})
    for seg_start, seg_end in zip(bounds, bounds[1:], strict=False):
        cover = [d for lo, hi, d in clipped if lo <= seg_start and hi >= seg_end]
        if not cover:
            continue
        duration_h = (seg_end - seg_start).total_seconds() / 3600.0
        max_density = max(cover)
        weighted += max_density * duration_h
        any_hours += duration_h
        if max_density >= HEAVY_UGM3:
            heavy_hours += duration_h
        peak = max(peak, max_density)
        cursor = seg_start
        while cursor < seg_end:
            covered_days.add(cursor.date().isoformat())
            cursor = datetime(
                cursor.year, cursor.month, cursor.day, tzinfo=timezone.utc
            ) + timedelta(days=1)

    return {
        "smoke_hours_weighted": weighted,
        "smoke_hours_any": any_hours,
        "smoke_hours_heavy": heavy_hours,
        "smoke_peak_ugm3": peak,
        "smoke_days": float(len(covered_days)),
    }


def build_features(points: pd.DataFrame, plumes: Any) -> pd.DataFrame:
    """Compute per-building smoke exposure features from locations and plumes only."""

    import geopandas as gpd
    from shapely.geometry import Point

    forbidden = set(points.columns) - ALLOWED_FEATURE_INPUT_COLUMNS
    if forbidden:
        raise ValueError(
            f"feature input may contain only {sorted(ALLOWED_FEATURE_INPUT_COLUMNS)}; "
            f"got forbidden columns {sorted(forbidden)}"
        )

    buildings = gpd.GeoDataFrame(
        points.copy(),
        geometry=[Point(lon, lat) for lon, lat in zip(points["lon"], points["lat"], strict=True)],
        crs="EPSG:4326",
    )
    joined = gpd.sjoin(buildings, plumes, how="left", predicate="within")

    records = []
    for building_id, group in joined.groupby("building_id", sort=True):
        hits = group.dropna(subset=["density_ugm3"])
        intervals = [
            (row["start_utc"], row["end_utc"], float(row["density_ugm3"]))
            for _, row in hits.iterrows()
        ]
        record: dict[str, Any] = {"building_id": building_id}
        for prefix, (window_start, window_end) in WINDOWS.items():
            values = integrate_max_density(intervals, window_start, window_end)
            for name, value in values.items():
                record[f"{prefix}_{name}"] = value
        records.append(record)
    return pd.DataFrame(records)


def load_sample(sample_dir: Path) -> pd.DataFrame:
    """Load the exact distance-matched 300-building blind-spot probe sample."""

    manifest_path = sample_dir / "sample_manifest.json"
    csv_path = sample_dir / "sample_agent_input.csv"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    labels = pd.DataFrame(manifest["labels"])
    coords = pd.read_csv(csv_path).rename(columns={"objectid": "building_id"})

    sample = labels.merge(coords[["building_id", "lat", "lon"]], on="building_id", how="inner")
    if len(sample) != len(labels):
        raise ValueError(
            f"sample join lost rows: {len(labels)} labels vs {len(sample)} joined"
        )
    n_positive = int(sample["is_intermediate"].sum())
    n_negative = int((~sample["is_intermediate"]).sum())
    if n_positive == 0 or n_negative == 0:
        raise ValueError("sample must contain both intermediate and no-damage buildings")
    return sample.sort_values("probe_sample_index").reset_index(drop=True)


def evaluate(sample: pd.DataFrame) -> dict[str, Any]:
    """Compute all metrics at runtime from the joined sample + feature frame."""

    intermediates = sample[sample["is_intermediate"]]
    metrics: dict[str, Any] = {
        "baseline_engine_intermediate_vs_no_damage_auc": auc_metric(
            sample["engine_intensity_score"], sample["is_intermediate"]
        ),
        "baseline_distance_intermediate_vs_no_damage_auc": auc_metric(
            sample["distance_score"], sample["is_intermediate"]
        ),
        "baseline_engine_spearman_intermediate_severity": spearman_metric(
            intermediates["engine_intensity_score"], intermediates["damage_ordinal"]
        ),
        "baseline_distance_spearman_intermediate_severity": spearman_metric(
            intermediates["distance_score"], intermediates["damage_ordinal"]
        ),
    }
    for column in FEATURE_COLUMNS:
        metrics[f"{column}_intermediate_vs_no_damage_auc"] = auc_metric(
            sample[column], sample["is_intermediate"]
        )
        metrics[f"{column}_spearman_intermediate_severity"] = spearman_metric(
            intermediates[column], intermediates["damage_ordinal"]
        )
        blend = rank_average_blend(
            sample["distance_score"].to_numpy(dtype=float),
            sample[column].to_numpy(dtype=float),
        )
        blend_auc = auc_metric(pd.Series(blend, index=sample.index), sample["is_intermediate"])
        metrics[f"{column}_rank_blend_with_distance_auc"] = blend_auc
        distance_auc = metrics["baseline_distance_intermediate_vs_no_damage_auc"]["auc"]
        if blend_auc["auc"] is not None and distance_auc is not None:
            metrics[f"{column}_rank_blend_delta_vs_distance"] = blend_auc["auc"] - distance_auc

    labels = sample["is_intermediate"].astype(int)
    metrics["bootstrap_primary_auc_minus_engine_auc"] = bootstrap_auc_delta(
        labels, sample[PRE_REGISTERED_PRIMARY], sample["engine_intensity_score"]
    )
    metrics["bootstrap_primary_auc_minus_distance_auc"] = bootstrap_auc_delta(
        labels, sample[PRE_REGISTERED_PRIMARY], sample["distance_score"]
    )
    return metrics


def bootstrap_auc_delta(
    labels: pd.Series,
    scores_a: pd.Series,
    scores_b: pd.Series,
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> dict[str, Any]:
    """Paired bootstrap CI for AUC(scores_a) - AUC(scores_b) on fixed scores."""

    from sklearn.metrics import roc_auc_score

    label_values = labels.to_numpy(dtype=int)
    a_values = scores_a.to_numpy(dtype=float)
    b_values = scores_b.to_numpy(dtype=float)
    rng = np.random.default_rng(seed)
    n = len(label_values)
    deltas = []
    for _ in range(resamples):
        idx = rng.integers(0, n, size=n)
        resampled = label_values[idx]
        if resampled.min() == resampled.max():
            continue
        deltas.append(
            roc_auc_score(resampled, a_values[idx]) - roc_auc_score(resampled, b_values[idx])
        )
    deltas_array = np.asarray(deltas)
    return {
        "point_delta": float(roc_auc_score(label_values, a_values))
        - float(roc_auc_score(label_values, b_values)),
        "ci_2_5": float(np.percentile(deltas_array, 2.5)),
        "ci_97_5": float(np.percentile(deltas_array, 97.5)),
        "fraction_positive": float((deltas_array > 0).mean()),
        "resamples_used": int(len(deltas_array)),
        "seed": seed,
    }


def feature_distributions(sample: pd.DataFrame) -> dict[str, Any]:
    """Summarize each feature so degenerate (near-constant) features are visible."""

    summary = {}
    for column in FEATURE_COLUMNS:
        values = sample[column].astype(float)
        summary[column] = {
            "n_distinct": int(values.nunique()),
            "n_nonzero": int((values != 0).sum()),
            "min": float(values.min()),
            "max": float(values.max()),
            "median": float(values.median()),
        }
    return summary


def interpretation(metrics: dict[str, Any]) -> dict[str, Any]:
    """Derive the honest verdict by comparison — never by assertion."""

    primary = metrics[f"{PRE_REGISTERED_PRIMARY}_intermediate_vs_no_damage_auc"]["auc"]
    engine = metrics["baseline_engine_intermediate_vs_no_damage_auc"]["auc"]
    distance = metrics["baseline_distance_intermediate_vs_no_damage_auc"]["auc"]
    blend_delta = metrics.get(f"{PRE_REGISTERED_PRIMARY}_rank_blend_delta_vs_distance")
    vs_engine = metrics.get("bootstrap_primary_auc_minus_engine_auc")
    vs_distance = metrics.get("bootstrap_primary_auc_minus_distance_auc")

    notes = {
        "pre_registered_primary": PRE_REGISTERED_PRIMARY,
        "primary_auc": primary,
        "best_existing_signal_auc": engine,
        "distance_auc": distance,
        "primary_rank_blend_delta_vs_distance": blend_delta,
        "primary_vs_engine_bootstrap": vs_engine,
        "primary_vs_distance_bootstrap": vs_distance,
    }
    if primary is None:
        notes["verdict"] = "primary feature degenerate (no valid AUC)"
        return notes

    def ci_verdict(comparison: dict[str, Any] | None, name: str) -> str:
        if comparison is None:
            return f"vs {name}: no bootstrap available"
        if comparison["ci_2_5"] > 0:
            return f"vs {name}: better (95% CI excludes zero)"
        if comparison["ci_97_5"] < 0:
            return f"vs {name}: worse (95% CI excludes zero)"
        return (
            f"vs {name}: statistically indistinguishable "
            f"(delta {comparison['point_delta']:+.4f}, 95% CI "
            f"[{comparison['ci_2_5']:+.4f}, {comparison['ci_97_5']:+.4f}])"
        )

    notes["verdict"] = "; ".join(
        [ci_verdict(vs_engine, "engine (best existing signal)"), ci_verdict(vs_distance, "distance")]
    )
    return notes


def data_hash_records(paths: list[Path]) -> dict[str, dict[str, Any]]:
    records = {}
    for path in paths:
        rel = str(path.relative_to(PROJECT_ROOT)) if path.is_relative_to(PROJECT_ROOT) else str(
            path
        )
        records[rel] = {
            "path": str(path),
            "exists": path.exists(),
            "bytes": path.stat().st_size if path.exists() else None,
            "sha256": sha256_file(path) if path.exists() else None,
        }
    return records


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample-dir", type=Path, default=DEFAULT_SAMPLE_DIR)
    parser.add_argument("--hms-dir", type=Path, default=DEFAULT_HMS_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    sample = load_sample(args.sample_dir)
    plumes, plume_summary = load_hms_plumes(args.hms_dir)
    features = build_features(sample[["building_id", "lat", "lon"]].copy(), plumes)
    joined = sample.merge(features, on="building_id", how="inner")
    if len(joined) != len(sample):
        raise ValueError("feature join lost buildings")

    metrics = evaluate(joined)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    features_csv = args.output_dir / "per_building_features.csv"
    output_columns = [
        "building_id",
        "probe_sample_index",
        "damage_class",
        "damage_ordinal",
        "is_intermediate",
        "distance_score",
        "engine_intensity_score",
        *FEATURE_COLUMNS,
    ]
    joined[output_columns].to_csv(features_csv, index=False)

    hashed_inputs = [
        args.sample_dir / "sample_manifest.json",
        args.sample_dir / "sample_agent_input.csv",
        args.hms_dir / "acquisition_report.json",
        *sorted(args.hms_dir.glob("hms_smoke*.shp")),
        *sorted(args.hms_dir.glob("hms_smoke*.dbf")),
    ]
    acquisition_report_path = args.hms_dir / "acquisition_report.json"
    hrrr_verification = None
    if acquisition_report_path.exists():
        acquisition_report = json.loads(acquisition_report_path.read_text(encoding="utf-8"))
        hrrr_verification = acquisition_report.get("hrrr_smoke_verification")

    receipt = {
        "schema_version": SCHEMA_VERSION,
        "analysis": ANALYSIS_NAME,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_commit(),
        "command": "python attic/smoke-exposure/analyze_smoke_exposure.py",
        "sample": {
            "source": "receipts/blind_spot_agent_probe (exact distance-matched probe sample)",
            "n": int(len(joined)),
            "positives_intermediate": int(joined["is_intermediate"].sum()),
            "negatives_no_damage": int((~joined["is_intermediate"]).sum()),
        },
        "smoke_source": {
            "product": "NOAA NESDIS HMS smoke polygons (GOES-derived, analyst-drawn)",
            "substitution_note": (
                "HRRR near-surface smoke (MASSDEN) is absent from the public archive for "
                "November 2018 (entered operational HRRR with v4, December 2020); see "
                "hrrr_smoke_verification. HMS is the available observational fallback. "
                "HMS maps COLUMN smoke plume extent with density classes, not surface "
                "concentration, so features are density-weighted plume-hours, not true "
                "surface concentration-hours."
            ),
            "as_of_availability": (
                "HMS smoke products are produced operationally in near-real-time during "
                "the event from GOES imagery; the archived daily files are those "
                "operational products. Temporally valid as real-time observational data "
                "(H7)."
            ),
            "merra2_exclusion": (
                "MERRA-2 aerosol fields (0.5 x 0.625 degree, ~50 km cells) were not used: "
                "the entire 300-building sample falls inside a single grid cell, so the "
                "per-building score is constant by construction and cannot discriminate."
            ),
            **plume_summary,
        },
        "hrrr_smoke_verification": hrrr_verification,
        "methodology": {
            "density_mapping_ugm3": DENSITY_UGM3,
            "windows_utc": {
                name: [window[0].isoformat(), window[1].isoformat()]
                for name, window in WINDOWS.items()
            },
            "exposure_integral": (
                "sweep-line integral over time of the maximum density class among "
                "containing plume polygons, clipped to the analysis window; overlapping "
                "observation windows never double count"
            ),
            "rank_blend": "fixed 50/50 average-rank blend with distance_score (no fitting)",
            "no_fit_attestation": (
                "no parameter anywhere in this analysis is estimated from damage labels; "
                "density mapping, windows, and blend weights are fixed a priori"
            ),
        },
        "leakage_attestation": (
            "features are built from building lat/lon and observational smoke polygons "
            "only; DINS damage fields are used exclusively as evaluation labels after "
            "scoring"
        ),
        "pre_registered_primary": PRE_REGISTERED_PRIMARY,
        "metrics": metrics,
        "feature_distributions": feature_distributions(joined),
        "interpretation": interpretation(metrics),
        "data_hashes": data_hash_records(hashed_inputs),
        "outputs": {"per_building_features_csv": str(features_csv)},
    }
    receipt_path = args.output_dir / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")

    print(f"receipt -> {receipt_path}")
    for key in sorted(metrics):
        value = metrics[key]
        if isinstance(value, dict) and "auc" in value:
            print(f"  {key}: {value['auc']}")
        elif isinstance(value, dict) and "spearman" in value:
            print(f"  {key}: {value['spearman']} (p={value['p_value']})")
        elif isinstance(value, float):
            print(f"  {key}: {value}")
    print(json.dumps(receipt["interpretation"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
