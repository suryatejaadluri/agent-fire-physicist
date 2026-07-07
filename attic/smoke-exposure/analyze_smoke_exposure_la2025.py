#!/usr/bin/env python3
"""HRRR-smoke concentration-hours vs DINS intermediate classes, LA 2025 fires.

Decisive follow-up to the Camp Fire smoke probe (receipts/smoke_exposure_probe):
that probe could only use coarse HMS column-smoke polygons because HRRR-smoke
does not exist in the public archive for November 2018, and it tied the best
existing signal at the ~0.56 wall. Its receipt pre-registered this follow-up:
run the same probe on the January 2025 Palisades/Eaton fires, where true 3 km
near-surface smoke concentration (HRRR MASSDEN) exists as an operational
real-time product.

Hypothesis under test: per-building integrated near-surface smoke
concentration-hours predicts the DINS intermediate damage classes
(Affected/Minor/Major on standing homes) better than the existing signals.

Decision line (fixed a priori, from the Camp probe receipt): >= 0.65
intermediate-vs-no-damage AUC = a damaged-standing capability that
satellite-visible-damage vendors cannot match; a stall at ~0.56 = intermediate
classes plausibly inspection-noise-dominated.

This is result-claiming evaluation code only. It fits no models, learns no
weights, and uses DINS damage labels only as evaluation labels after scoring.
Samples are built per fire with the exact distance-matched discipline of the
Camp blind-spot probe (same builder function, same seed, same 150/150 targets,
same 10 distance bands). Engine and distance baselines are recomputed on the
same samples. All windows, the unit conversion, and the 50/50 rank blend are
fixed a priori; nothing is tuned against labels.

Temporal validity (H7): HRRR f00 analyses are produced operationally in
near-real-time during the event; the archived files are those operational
products. MASSDEN is real-time observational/analysis data, not reanalysis.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.acquire.la_fires import FIRES, LA_MANIFEST, LA_ROOT  # noqa: E402
from scripts.analyze_feature_attribution import rank_average_blend  # noqa: E402
from scripts.analyze_intermediate_damage import (  # noqa: E402
    CLASS_NAMES,
    INTERMEDIATE_ORDINALS,
    auc_metric,
    damage_ordinal,
    spearman_metric,
)
from scripts.run_blind_spot_agent_probe import (  # noqa: E402
    DISTANCE_BANDS,
    INTERMEDIATE_TARGET,
    NO_DAMAGE_TARGET,
    RANDOM_SEED,
    build_probe_sample,
)
from scripts.validate_la_fires import forbidden_engine_columns, raster_paths  # noqa: E402
from src.config import CAMP_FIRE  # noqa: E402

SCHEMA_VERSION = 1
ANALYSIS_NAME = "smoke_exposure_la2025"

DEFAULT_HRRR_DIR = PROJECT_ROOT / "derived" / "external" / "hrrr_smoke_la2025"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "receipts" / "runs" / "smoke_exposure_la2025"

# Analysis windows, fixed a priori (UTC). The shared event window covers both
# ignitions (2025-01-07) through full containment of both fires (2025-01-31).
# First-72h windows start at each fire's documented ignition time: Palisades
# ~10:30 PST 2025-01-07 = 18:30 UTC; Eaton ~18:15 PST 2025-01-07 = 02:15 UTC
# 2025-01-08.
EVENT_WINDOW = (
    datetime(2025, 1, 7, 0, 0, tzinfo=timezone.utc),
    datetime(2025, 2, 1, 0, 0, tzinfo=timezone.utc),
)
IGNITION_UTC = {
    "palisades": datetime(2025, 1, 7, 18, 30, tzinfo=timezone.utc),
    "eaton": datetime(2025, 1, 8, 2, 15, tzinfo=timezone.utc),
}


def fire_windows(fire_key: str) -> dict[str, tuple[datetime, datetime]]:
    ignition = IGNITION_UTC[fire_key]
    return {
        "event": EVENT_WINDOW,
        "first72h": (ignition, ignition + pd.Timedelta(hours=72)),
    }


# MASSDEN is kg/m3; features are reported in micrograms per cubic meter.
KGM3_TO_UGM3 = 1e9

# Each hourly f00 analysis represents one hour of exposure; an analysis at
# HH:00 is counted when HH:00 falls inside [window_start, window_end).
FEATURE_COLUMNS = [
    "event_conc_hours_ugm3h",
    "event_conc_peak_ugm3",
    "first72h_conc_hours_ugm3h",
    "first72h_conc_peak_ugm3",
]

# Pre-registered primary metric, declared before any result was computed:
# integrated near-surface concentration-hours over the full event window.
PRE_REGISTERED_PRIMARY = "event_conc_hours_ugm3h"

# Decision line fixed a priori in the Camp probe receipt (PR #31).
DECISION_LINE = {
    "capability_threshold_auc": 0.65,
    "stall_reference_auc": 0.56,
    "source": (
        "receipts/smoke_exposure_probe (Camp probe): >= 0.65 intermediate-class "
        "AUC = damaged-standing capability satellite-visible-damage vendors "
        "cannot match; a stall at ~0.56 = intermediate classes plausibly "
        "inspection-noise-dominated"
    ),
}

BOOTSTRAP_SEED = 20260706
BOOTSTRAP_RESAMPLES = 10_000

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


# ---------------------------------------------------------------------------
# Scoring: frozen engine + distance baselines, exactly as the LA backtest ran


def load_labeled_points(fire_key: str, data_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load one fire's DINS points with the LA-backtest bbox filter applied.

    Mirrors scripts/validate_la_fires.load_points, but keeps the damage label
    alongside so it can be attached AFTER scoring. The engine input frame is
    still restricted to safe columns and checked for forbidden fields.
    """

    fire = FIRES[fire_key]
    path = data_dir / fire_key / f"{fire_key}_dins_points.csv"
    df = pd.read_csv(path)
    if "fire" not in df.columns:
        raise ValueError(f"{path} lacks fire column")
    wrong_fire = df[df["fire"].astype(str) != fire_key]
    if len(wrong_fire):
        raise ValueError(f"{path} contains {len(wrong_fire)} records not labeled {fire_key}")

    min_lon, min_lat, max_lon, max_lat = fire.bbox
    in_bounds = (
        df["lon"].between(min_lon, max_lon)
        & df["lat"].between(min_lat, max_lat)
        & df["is_destroyed"].notna()
    )
    excluded_bbox = int((~in_bounds).sum())
    df = df.loc[in_bounds].reset_index(drop=True)

    df["damage_ordinal"] = df["damage_label"].map(lambda value: damage_ordinal(str(value)))
    unrecognized = df[df["damage_ordinal"].isna()]
    unrecognized_counts = (
        unrecognized["damage_label"].value_counts().astype(int).to_dict()
    )
    df = df[df["damage_ordinal"].notna()].reset_index(drop=True)
    df["damage_ordinal"] = df["damage_ordinal"].astype(int)

    exclusions = {
        "outside_bbox_or_missing_label": excluded_bbox,
        "unrecognized_damage_labels": unrecognized_counts,
        "reason": (
            "bbox/label filter mirrors validate_la_fires.load_points; rows whose "
            "DINS damage label has no ordinal (e.g. Inaccessible) cannot enter "
            "label metrics"
        ),
    }
    return df, exclusions


def score_fire(fire_key: str, data_dir: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run the frozen engine on one LA fire and attach labels after scoring."""

    import geopandas as gpd
    from shapely.geometry import Point

    from src.engine.reconstructor import reconstruct_fire_exposure
    from src.spatial.analysis import load_fire_perimeter

    fire = FIRES[fire_key]
    labeled, exclusions = load_labeled_points(fire_key, data_dir)

    engine_df = labeled[["fire", "source_objectid", "lon", "lat"]].copy()
    forbidden = forbidden_engine_columns(engine_df.columns)
    if forbidden:
        raise ValueError(f"Forbidden post-fire columns in engine input: {forbidden}")
    parcels = gpd.GeoDataFrame(
        engine_df,
        geometry=[Point(lon, lat) for lon, lat in zip(engine_df["lon"], engine_df["lat"], strict=True)],
        crs="EPSG:4326",
    )
    perimeter = load_fire_perimeter(
        data_dir / fire_key / f"{fire_key}_frap_perimeter.geojson",
        expected_bounds=fire.bbox,
        expected_name=f"{fire.name} Fire",
    )
    rasters, raster_exclusions = raster_paths(data_dir, fire_key)
    result_df = reconstruct_fire_exposure(
        parcels_gdf=parcels,
        fire_perimeter=perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
    )

    scored = pd.concat(
        [labeled.reset_index(drop=True), result_df.reset_index(drop=True)], axis=1
    )
    scored = scored.loc[:, ~scored.columns.duplicated()]
    scored["building_id"] = [
        f"{fire_key}-{int(objectid)}" for objectid in scored["source_objectid"]
    ]
    scored["damage_class"] = scored["damage_ordinal"].map(CLASS_NAMES)
    scored["is_intermediate"] = scored["damage_ordinal"].isin(INTERMEDIATE_ORDINALS)
    scored["is_destroyed_ordinal"] = scored["damage_ordinal"] == 4

    context = {
        "exclusions": {**exclusions, "raster_inputs": raster_exclusions},
        "frozen_wind_assumption": {
            "source": "Camp Fire receipt constants reused for blind generalization",
            "wind_direction_deg": CAMP_FIRE["wind_direction_deg"],
            "wind_speed_kmh": CAMP_FIRE["wind_speed_kmh"],
        },
        "n_scored": int(len(scored)),
    }
    return scored, context


# ---------------------------------------------------------------------------
# HRRR MASSDEN loading and per-building sampling


def load_acquisition(hrrr_dir: Path) -> tuple[list[tuple[datetime, Path]], dict[str, Any]]:
    """Load the acquisition report, verify fragment integrity, list cycles."""

    report_path = hrrr_dir / "acquisition_report.json"
    if not report_path.exists():
        raise FileNotFoundError(
            f"no acquisition report under {hrrr_dir}; run "
            "attic/smoke-exposure/fetch_hrrr_smoke_la2025.py first"
        )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report["summary"]["cycles_failed"]:
        raise ValueError(
            f"acquisition reports {report['summary']['cycles_failed']} failed cycles; "
            "re-run acquisition before claiming results"
        )

    fragments: list[tuple[datetime, Path]] = []
    for record in report["cycles"]:
        path = Path(record["fragment_path"])
        if not path.is_absolute():
            path = hrrr_dir / path.name
        if not path.exists():
            path = hrrr_dir / Path(record["fragment_path"]).name
        actual = sha256_file(path)
        if actual != record["fragment_sha256"]:
            raise ValueError(
                f"fragment {path.name} sha256 {actual} does not match acquisition "
                f"report {record['fragment_sha256']}"
            )
        cycle = datetime.fromisoformat(record["cycle_utc"])
        fragments.append((cycle, path))
    fragments.sort(key=lambda item: item[0])

    summary = {
        "report_path": str(report_path),
        "cycles": len(fragments),
        "window": report["window"],
        "total_fragment_bytes": report["summary"]["total_fragment_bytes"],
        "integrity": "sha256 of every fragment re-verified against the acquisition report",
    }
    return fragments, summary


def _read_massden_message(path: Path, expected_cycle: datetime | None = None):
    import eccodes

    with path.open("rb") as handle:
        gid = eccodes.codes_grib_new_from_file(handle)
    if gid is None:
        raise ValueError(f"{path} contains no GRIB message")
    try:
        level = int(eccodes.codes_get(gid, "level"))
        type_of_level = eccodes.codes_get(gid, "typeOfLevel")
        if level != 8 or type_of_level != "heightAboveGround":
            raise ValueError(
                f"{path} is not the 8 m above ground field ({type_of_level} {level})"
            )
        if expected_cycle is not None:
            data_date = int(eccodes.codes_get(gid, "dataDate"))
            data_time = int(eccodes.codes_get(gid, "dataTime"))
            expected_date = int(expected_cycle.strftime("%Y%m%d"))
            expected_time = expected_cycle.hour * 100
            if data_date != expected_date or data_time != expected_time:
                raise ValueError(
                    f"{path} timestamps d={data_date} t={data_time} do not match "
                    f"cycle {expected_cycle.isoformat()}"
                )
        values = eccodes.codes_get_values(gid)
        return gid, values
    except Exception:
        eccodes.codes_release(gid)
        raise


def grid_coordinates(path: Path) -> tuple[np.ndarray, np.ndarray]:
    import eccodes

    gid, _ = _read_massden_message(path)
    try:
        lats = eccodes.codes_get_array(gid, "latitudes")
        lons = eccodes.codes_get_array(gid, "longitudes")
    finally:
        eccodes.codes_release(gid)
    return np.asarray(lats, dtype=float), np.asarray(lons, dtype=float)


def nearest_grid_indices(
    grid_lats: np.ndarray,
    grid_lons: np.ndarray,
    point_lats: np.ndarray,
    point_lons: np.ndarray,
    *,
    margin_deg: float = 0.5,
) -> np.ndarray:
    """Nearest HRRR grid cell per building (cos-latitude-scaled Euclidean).

    The grid is restricted to the buildings' bounding box plus a margin before
    the KD-tree is built, so the search stays local and cheap.
    """

    from scipy.spatial import cKDTree

    point_lons360 = np.mod(point_lons, 360.0)
    lat_lo, lat_hi = point_lats.min() - margin_deg, point_lats.max() + margin_deg
    lon_lo, lon_hi = point_lons360.min() - margin_deg, point_lons360.max() + margin_deg
    subset = np.flatnonzero(
        (grid_lats >= lat_lo)
        & (grid_lats <= lat_hi)
        & (grid_lons >= lon_lo)
        & (grid_lons <= lon_hi)
    )
    if subset.size == 0:
        raise ValueError("no HRRR grid cells inside the building bounding box")
    scale = np.cos(np.deg2rad(float(np.mean(point_lats))))
    tree = cKDTree(
        np.column_stack([grid_lats[subset], grid_lons[subset] * scale])
    )
    _, nearest = tree.query(np.column_stack([point_lats, point_lons360 * scale]))
    return subset[nearest]


def sample_hourly_concentrations(
    points: pd.DataFrame, fragments: list[tuple[datetime, Path]]
) -> pd.DataFrame:
    """Per-building hourly near-surface concentrations (micrograms per m3).

    Returns a frame indexed by cycle time with one column per building_id.
    The leakage guard applies here: the feature path may see building
    locations only, never any DINS field.
    """

    forbidden = set(points.columns) - ALLOWED_FEATURE_INPUT_COLUMNS
    if forbidden:
        raise ValueError(
            f"feature input may contain only {sorted(ALLOWED_FEATURE_INPUT_COLUMNS)}; "
            f"got forbidden columns {sorted(forbidden)}"
        )
    if not fragments:
        raise ValueError("no HRRR fragments supplied")

    import eccodes

    grid_lats, grid_lons = grid_coordinates(fragments[0][1])
    flat_indices = nearest_grid_indices(
        grid_lats,
        grid_lons,
        points["lat"].to_numpy(dtype=float),
        points["lon"].to_numpy(dtype=float),
    )

    rows = []
    times = []
    expected_size = grid_lats.size
    for cycle, path in fragments:
        gid, values = _read_massden_message(path, expected_cycle=cycle)
        try:
            if values.size != expected_size:
                raise ValueError(
                    f"{path} grid size {values.size} != expected {expected_size}"
                )
            rows.append(values[flat_indices] * KGM3_TO_UGM3)
            times.append(cycle)
        finally:
            eccodes.codes_release(gid)

    return pd.DataFrame(
        np.vstack(rows), index=pd.DatetimeIndex(times), columns=list(points["building_id"])
    )


def build_features(
    points: pd.DataFrame,
    hourly_ugm3: pd.DataFrame,
    windows: dict[str, tuple[datetime, datetime]],
) -> pd.DataFrame:
    """Windowed integrated concentration-hours and peak concentration.

    An hourly analysis at time t contributes one hour of exposure when
    window_start <= t < window_end.
    """

    forbidden = set(points.columns) - ALLOWED_FEATURE_INPUT_COLUMNS
    if forbidden:
        raise ValueError(
            f"feature input may contain only {sorted(ALLOWED_FEATURE_INPUT_COLUMNS)}; "
            f"got forbidden columns {sorted(forbidden)}"
        )

    records = []
    for building_id in points["building_id"]:
        series = hourly_ugm3[building_id]
        record: dict[str, Any] = {"building_id": building_id}
        for prefix, (window_start, window_end) in windows.items():
            in_window = series[
                (series.index >= window_start) & (series.index < window_end)
            ]
            record[f"{prefix}_conc_hours_ugm3h"] = float(in_window.sum())
            record[f"{prefix}_conc_peak_ugm3"] = (
                float(in_window.max()) if len(in_window) else 0.0
            )
            record[f"{prefix}_hours_available"] = int(len(in_window))
        records.append(record)
    return pd.DataFrame(records)


# ---------------------------------------------------------------------------
# Evaluation (identical methodology to receipts/smoke_exposure_probe)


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


def decision_verdict(primary_auc: float | None) -> str:
    """Apply the pre-registered decision line by comparison, never assertion."""

    if primary_auc is None:
        return "primary feature degenerate (no valid AUC)"
    if primary_auc >= DECISION_LINE["capability_threshold_auc"]:
        return (
            f"CAPABILITY LINE MET: primary AUC {primary_auc:.4f} >= "
            f"{DECISION_LINE['capability_threshold_auc']} - damaged-standing "
            "capability satellite-visible-damage vendors cannot match"
        )
    return (
        f"capability line NOT met: primary AUC {primary_auc:.4f} < "
        f"{DECISION_LINE['capability_threshold_auc']} "
        f"(stall reference ~{DECISION_LINE['stall_reference_auc']}: at or near it, "
        "intermediate classes are plausibly inspection-noise-dominated)"
    )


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
        "decision_line_verdict": decision_verdict(primary),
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


# ---------------------------------------------------------------------------
# Receipt assembly


def sample_manifest_rows(sample: pd.DataFrame) -> list[dict[str, Any]]:
    rows = []
    for row in sample.to_dict(orient="records"):
        rows.append(
            {
                "probe_sample_index": int(row["probe_sample_index"]),
                "building_id": row["building_id"],
                "damage_class": row["damage_class"],
                "damage_ordinal": int(row["damage_ordinal"]),
                "is_intermediate": bool(row["is_intermediate"]),
                "distance_band": int(row["distance_band"]),
                "engine_intensity_score": float(row["intensity_score"]),
                "distance_score": float(row["distance_score"]),
                "distance_to_edge_m": float(row["distance_to_edge_m"]),
                "lat": float(row["lat"]),
                "lon": float(row["lon"]),
            }
        )
    return rows


def data_hash_records(paths: list[Path]) -> dict[str, dict[str, Any]]:
    records = {}
    for path in paths:
        rel = (
            str(path.relative_to(PROJECT_ROOT))
            if path.is_relative_to(PROJECT_ROOT)
            else str(path)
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
    parser.add_argument("--data-dir", type=Path, default=LA_ROOT)
    parser.add_argument("--hrrr-dir", type=Path, default=DEFAULT_HRRR_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    fragments, acquisition_summary = load_acquisition(args.hrrr_dir)

    fires_block: dict[str, Any] = {}
    pooled_frames: list[pd.DataFrame] = []
    csv_paths: dict[str, str] = {}
    for fire_key in sorted(FIRES):
        scored, context = score_fire(fire_key, args.data_dir)
        sample, sample_summary = build_probe_sample(scored, seed=RANDOM_SEED)

        windows = fire_windows(fire_key)
        points = sample[["building_id", "lat", "lon"]].copy()
        hourly = sample_hourly_concentrations(points, fragments)
        features = build_features(points, hourly, windows)
        joined = sample.merge(features, on="building_id", how="inner")
        if len(joined) != len(sample):
            raise ValueError(f"{fire_key}: feature join lost buildings")
        joined = joined.rename(columns={"intensity_score": "engine_intensity_score"})

        metrics = evaluate(joined)

        features_csv = args.output_dir / f"{fire_key}_per_building_features.csv"
        output_columns = [
            "building_id",
            "probe_sample_index",
            "damage_class",
            "damage_ordinal",
            "is_intermediate",
            "distance_score",
            "engine_intensity_score",
            *FEATURE_COLUMNS,
            "event_hours_available",
            "first72h_hours_available",
        ]
        joined[output_columns].to_csv(features_csv, index=False)
        csv_paths[fire_key] = str(features_csv)

        manifest_path = args.output_dir / f"{fire_key}_sample_manifest.json"
        manifest_path.write_text(
            json.dumps(
                {
                    "fire": fire_key,
                    "sample_summary": sample_summary,
                    "labels": sample_manifest_rows(
                        joined.rename(
                            columns={"engine_intensity_score": "intensity_score"}
                        )
                    ),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

        fires_block[fire_key] = {
            "sample": {
                "methodology": (
                    "exact blind-spot probe discipline: 150 intermediate targets "
                    "allocated across Affected/Minor/Major by availability, 150 "
                    "No Damage matched per distance band (10 rank-quantile bands "
                    "of engine distance_score over non-destroyed), fixed seed"
                ),
                "builder": "scripts.run_blind_spot_agent_probe.build_probe_sample",
                "seed": RANDOM_SEED,
                "distance_bands": DISTANCE_BANDS,
                "intermediate_target": INTERMEDIATE_TARGET,
                "no_damage_target": NO_DAMAGE_TARGET,
                "n": int(len(joined)),
                "positives_intermediate": int(joined["is_intermediate"].sum()),
                "negatives_no_damage": int((~joined["is_intermediate"]).sum()),
                "summary": sample_summary,
            },
            "windows_utc": {
                name: [window[0].isoformat(), window[1].isoformat()]
                for name, window in windows.items()
            },
            "scoring_context": context,
            "metrics": metrics,
            "feature_distributions": feature_distributions(joined),
            "interpretation": interpretation(metrics),
        }
        pooled_frames.append(joined)
        print(f"[{fire_key}] {fires_block[fire_key]['interpretation']['decision_line_verdict']}")

    pooled = pd.concat(pooled_frames, ignore_index=True)
    pooled_metrics = evaluate(pooled)
    pooled_block = {
        "note": (
            "secondary pooled view over both per-fire matched samples; the "
            "pre-registered decision line applies per fire"
        ),
        "n": int(len(pooled)),
        "metrics": pooled_metrics,
        "interpretation": interpretation(pooled_metrics),
    }

    hashed_inputs = [
        Path(acquisition_summary["report_path"]),
        LA_MANIFEST,
        *[
            args.data_dir / fire_key / name
            for fire_key in sorted(FIRES)
            for name in (
                f"{fire_key}_dins_points.csv",
                f"{fire_key}_frap_perimeter.geojson",
            )
        ],
    ]
    acquisition_report = json.loads(
        Path(acquisition_summary["report_path"]).read_text(encoding="utf-8")
    )

    receipt = {
        "schema_version": SCHEMA_VERSION,
        "analysis": ANALYSIS_NAME,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "git_commit": git_commit(),
        "command": "python attic/smoke-exposure/analyze_smoke_exposure_la2025.py",
        "smoke_source": {
            "product": (
                "NOAA HRRR-smoke near-surface mass density (MASSDEN, 8 m above "
                "ground, kg/m3), 3 km CONUS grid, hourly f00 analyses"
            ),
            "acquisition": acquisition_summary,
            "unit_conversion": "kg/m3 * 1e9 = micrograms/m3, fixed a priori",
            "as_of_availability": (
                "HRRR f00 analyses are produced operationally in near-real-time "
                "during the event; the archived files are those operational "
                "products. Temporally valid as real-time analysis data (H7)."
            ),
            "grid_sampling": (
                "nearest 3 km grid cell per building (cos-latitude-scaled "
                "Euclidean KD-tree over the local grid subset)"
            ),
        },
        "hrrr_smoke_verification": acquisition_report.get(
            "massden_availability_verification"
        ),
        "methodology": {
            "windows_utc": {
                fire_key: {
                    name: [window[0].isoformat(), window[1].isoformat()]
                    for name, window in fire_windows(fire_key).items()
                }
                for fire_key in sorted(FIRES)
            },
            "exposure_integral": (
                "integrated concentration-hours: sum of hourly near-surface "
                "concentrations (micrograms/m3) over analyses whose timestamp t "
                "satisfies window_start <= t < window_end, each contributing one "
                "hour; peak = max hourly concentration in the window"
            ),
            "rank_blend": "fixed 50/50 average-rank blend with distance_score (no fitting)",
            "no_fit_attestation": (
                "no parameter anywhere in this analysis is estimated from damage "
                "labels; windows, unit conversion, sample seed, and blend weights "
                "are fixed a priori"
            ),
        },
        "leakage_attestation": (
            "features are built from building lat/lon and HRRR smoke analyses "
            "only; the engine input frame contains only fire, source_objectid, "
            "lon, lat, geometry; DINS damage fields are used exclusively as "
            "evaluation labels after scoring"
        ),
        "pre_registered_primary": PRE_REGISTERED_PRIMARY,
        "decision_line": DECISION_LINE,
        "fires": fires_block,
        "pooled": pooled_block,
        "data_hashes": data_hash_records(hashed_inputs),
        "outputs": {
            "per_building_features_csv": csv_paths,
            "sample_manifests": {
                fire_key: str(args.output_dir / f"{fire_key}_sample_manifest.json")
                for fire_key in sorted(FIRES)
            },
        },
    }
    receipt_path = args.output_dir / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")

    print(f"receipt -> {receipt_path}")
    for fire_key in sorted(FIRES):
        block = fires_block[fire_key]
        print(f"\n[{fire_key}]")
        for key in sorted(block["metrics"]):
            value = block["metrics"][key]
            if isinstance(value, dict) and "auc" in value:
                print(f"  {key}: {value['auc']}")
        print(json.dumps(block["interpretation"], indent=2, sort_keys=True))
    print("\n[pooled]")
    print(json.dumps(pooled_block["interpretation"], indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
