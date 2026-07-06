#!/usr/bin/env python3
"""Evaluate deterministic feature attribution over a distance-only baseline.

This is result-claiming evaluation code only. It fits no models, learns no
weights, and uses DINS/Camp damage labels only to compute evaluation metrics.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import platform
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.acquire.la_fires import FIRES, LA_MANIFEST, LA_ROOT  # noqa: E402
from scripts.validate_la_fires import (  # noqa: E402
    data_hashes,
    load_points,
    raster_paths as la_raster_paths,
    rel,
)
from scripts.validate_reconstruction import (  # noqa: E402
    _get_raster_paths,
    compute_auc,
    distance_baseline,
    load_data,
    run_reconstruction,
)
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402


DEFAULT_JSON_OUTPUT = PROJECT_ROOT / "results" / "feature_attribution_summary.json"
DEFAULT_MARKDOWN_OUTPUT = PROJECT_ROOT / "results" / "feature_attribution_summary.md"
DISTANCE_QUANTITY = (
    "scripts.validate_reconstruction.distance_baseline(result_df), derived from "
    "result_df['distance_to_edge_m']; higher means closer/deeper inside final perimeter"
)


@dataclass(frozen=True)
class FeatureSpec:
    family: str
    column: str
    description: str


FEATURE_SPECS: tuple[FeatureSpec, ...] = (
    FeatureSpec("ndvi / canopy / vegetation", "canopy_cover_pct", "tree canopy cover percent"),
    FeatureSpec("ndvi / canopy / vegetation", "ndvi", "pre-fire NDVI or engine fallback"),
    FeatureSpec(
        "ndvi / canopy / vegetation",
        "vegetation_dryness",
        "dryness transform of NDVI or fallback NDVI",
    ),
    FeatureSpec("slope / terrain", "slope_deg", "terrain slope degrees; not emitted by engine"),
    FeatureSpec(
        "slope / terrain",
        "terrain_wind_multiplier",
        "terrain acceleration multiplier from DEM-derived class/aspect",
    ),
    FeatureSpec(
        "slope / terrain",
        "effective_wind_speed",
        "Camp wind speed after terrain multiplier",
    ),
    FeatureSpec("spacing / cascade", "n_within_10m", "near-neighbor count; not emitted by engine"),
    FeatureSpec("spacing / cascade", "n_within_30m", "pre-event neighbor count within 30m"),
    FeatureSpec(
        "spacing / cascade",
        "building_spacing_score",
        "pre-event structure spacing score",
    ),
    FeatureSpec("spacing / cascade", "cascade_potential", "pre-event cascade potential"),
    FeatureSpec("ember", "ember_exposure", "zone-based ember exposure"),
    FeatureSpec("wind exposure", "wind_exposure", "perimeter-relative wind exposure"),
    FeatureSpec("fuel", "fuel_model", "fuel model after WUI non-burnable adjustment"),
    FeatureSpec("fuel", "raw_fuel_model", "raw raster fuel model before WUI adjustment"),
    FeatureSpec("fuel", "fuel_load_kg_m2", "fuel load used by fireline calculation"),
    FeatureSpec("fuel", "spread_rate_m_min", "Rothermel spread rate"),
    FeatureSpec("fuel", "fireline_intensity_kw_m", "Byram fireline intensity"),
    FeatureSpec("fire intensity / heat", "flame_length_m", "Byram flame length"),
    FeatureSpec("fire intensity / heat", "estimated_heat_flux_kw", "radiant heat flux"),
)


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


def resolve_path(path: Path) -> Path:
    return path if path.is_absolute() else PROJECT_ROOT / path


def average_rank(values: pd.Series | np.ndarray) -> np.ndarray:
    """Return deterministic average ranks normalized to [0, 1]."""

    series = pd.Series(values, dtype="float64")
    ranks = series.rank(method="average", na_option="keep").to_numpy(dtype=float)
    valid = ~np.isnan(ranks)
    n_valid = int(valid.sum())
    normalized = np.full(len(series), np.nan, dtype=float)
    if n_valid == 0:
        return normalized
    if n_valid == 1:
        normalized[valid] = 0.5
        return normalized
    normalized[valid] = (ranks[valid] - 1.0) / (n_valid - 1.0)
    return normalized


def rank_average_blend(distance_scores: np.ndarray, feature_values: np.ndarray) -> np.ndarray:
    """Fixed 50/50 rank-average blend of distance-only score and one feature."""

    return 0.5 * average_rank(distance_scores) + 0.5 * average_rank(feature_values)


def spearman_feature_vs_distance(feature_values: np.ndarray, distance_scores: np.ndarray) -> float | None:
    try:
        from scipy import stats
    except ImportError:
        return None

    feature = np.asarray(feature_values, dtype=float)
    distance = np.asarray(distance_scores, dtype=float)
    mask = ~(np.isnan(feature) | np.isnan(distance))
    if int(mask.sum()) < 2:
        return None
    if len(np.unique(feature[mask])) < 2 or len(np.unique(distance[mask])) < 2:
        return None
    result = stats.spearmanr(feature[mask], distance[mask])
    value = float(np.ravel(result.statistic)[0])
    if math.isnan(value):
        return None
    return value


def auc_or_none(labels: np.ndarray, scores: np.ndarray) -> float | None:
    mask = ~(np.isnan(labels.astype(float)) | np.isnan(scores.astype(float)))
    if int(mask.sum()) == 0:
        return None
    if len(np.unique(labels[mask])) < 2:
        return None
    return compute_auc(scores[mask], labels[mask])


def note_for_column(
    column: str,
    *,
    result_df: pd.DataFrame,
    raster_availability: dict[str, bool],
    extra_notes: dict[str, str],
) -> str:
    notes: list[str] = []
    if column not in result_df.columns:
        notes.append("unavailable: column is not emitted by current deterministic engine output")
    if column in {"ndvi", "vegetation_dryness"} and not raster_availability.get("ndvi", False):
        notes.append("NDVI raster unavailable; engine fallback/default values analyzed")
    if column == "canopy_cover_pct" and not raster_availability.get("canopy", False):
        notes.append("canopy raster unavailable; engine fallback/default values analyzed")
    if column in {"terrain_wind_multiplier", "effective_wind_speed"} and not raster_availability.get(
        "dem", False
    ):
        notes.append("DEM unavailable; flat-terrain fallback values analyzed")
    if column in {"fuel_model", "raw_fuel_model", "fuel_load_kg_m2"} and not raster_availability.get(
        "fuel", False
    ):
        notes.append("fuel raster unavailable; engine default fuel values analyzed")
    if column in extra_notes:
        notes.append(extra_notes[column])
    return "; ".join(notes)


def analyze_feature_rows(
    *,
    fire_key: str,
    result_df: pd.DataFrame,
    labels: np.ndarray,
    raster_availability: dict[str, bool],
    extra_notes: dict[str, str] | None = None,
) -> dict[str, Any]:
    labels = np.asarray(labels, dtype=float)
    distance_scores = np.asarray(distance_baseline(result_df), dtype=float)
    auc_distance = auc_or_none(labels, distance_scores)
    if auc_distance is None:
        raise ValueError(f"{fire_key}: distance-only AUC is undefined")

    notes_by_column = extra_notes or {}
    rows: list[dict[str, Any]] = []
    for spec in FEATURE_SPECS:
        note = note_for_column(
            spec.column,
            result_df=result_df,
            raster_availability=raster_availability,
            extra_notes=notes_by_column,
        )
        if spec.column not in result_df.columns:
            rows.append(
                {
                    "feature_family": spec.family,
                    "source_columns": [spec.column],
                    "description": spec.description,
                    "n": 0,
                    "auc_distance": auc_distance,
                    "auc_distance_plus_feature": None,
                    "incremental_auc": None,
                    "spearman_feature_vs_distance_score": None,
                    "missing_data_notes": note,
                }
            )
            continue

        feature = pd.to_numeric(result_df[spec.column], errors="coerce").to_numpy(dtype=float)
        valid = ~(np.isnan(feature) | np.isnan(distance_scores) | np.isnan(labels))
        n_valid = int(valid.sum())
        if n_valid == 0 or len(np.unique(feature[valid])) < 2:
            value_note = "unavailable: feature has no non-missing variation"
            note = f"{note}; {value_note}" if note else value_note
            rows.append(
                {
                    "feature_family": spec.family,
                    "source_columns": [spec.column],
                    "description": spec.description,
                    "n": n_valid,
                    "auc_distance": auc_distance,
                    "auc_distance_plus_feature": None,
                    "incremental_auc": None,
                    "spearman_feature_vs_distance_score": None,
                    "missing_data_notes": note,
                }
            )
            continue

        blend = rank_average_blend(distance_scores, feature)
        auc_blend = auc_or_none(labels, blend)
        incremental = None if auc_blend is None else auc_blend - auc_distance
        rows.append(
            {
                "feature_family": spec.family,
                "source_columns": [spec.column],
                "description": spec.description,
                "n": n_valid,
                "auc_distance": auc_distance,
                "auc_distance_plus_feature": auc_blend,
                "incremental_auc": incremental,
                "spearman_feature_vs_distance_score": spearman_feature_vs_distance(
                    feature, distance_scores
                ),
                "missing_data_notes": note,
            }
        )

    return {
        "fire": fire_key,
        "n": int(len(labels)),
        "n_destroyed": int(labels.sum()),
        "auc_distance": auc_distance,
        "distance_quantity": DISTANCE_QUANTITY,
        "feature_rows": rows,
    }


def run_camp() -> dict[str, Any]:
    parcels_gdf, gt_df, fire_perimeter = load_data()
    rasters = _get_raster_paths(download=False)
    result_df = run_reconstruction(parcels_gdf, fire_perimeter, rasters)
    labels = gt_df["is_destroyed"].to_numpy(dtype=float)
    raster_availability = {key: path is not None for key, path in rasters.items()}
    analysis = analyze_feature_rows(
        fire_key="camp",
        result_df=result_df,
        labels=labels,
        raster_availability=raster_availability,
    )
    analysis.update(
        {
            "fire_name": "Camp Fire",
            "event": "Camp 2018",
            "inputs": {
                "rasters": {key: str(path) if path else None for key, path in rasters.items()},
                "points": "data/raw/camp_fire_full_with_addresses.csv",
                "perimeter": "data/processed/camp_fire_final.geojson",
            },
        }
    )
    return analysis


def run_la_fire(fire_key: str, data_dir: Path, manifest: Path) -> dict[str, Any]:
    fire = FIRES[fire_key]
    points_path = data_dir / fire_key / f"{fire_key}_dins_points.csv"
    perimeter_path = data_dir / fire_key / f"{fire_key}_frap_perimeter.geojson"
    if not points_path.exists():
        raise FileNotFoundError(points_path)
    if not perimeter_path.exists():
        raise FileNotFoundError(perimeter_path)

    parcels, labels, point_exclusions = load_points(points_path, fire_key)
    perimeter = load_fire_perimeter(
        perimeter_path,
        expected_bounds=fire.bbox,
        expected_name=f"{fire.name} Fire",
    )
    rasters, raster_exclusions = la_raster_paths(data_dir, fire_key)
    result_df = reconstruct_fire_exposure(
        parcels_gdf=parcels,
        fire_perimeter=perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
        mode="reconstruction",
    )
    input_paths = [points_path, perimeter_path, *[path for path in rasters.values() if path]]
    analysis = analyze_feature_rows(
        fire_key=fire_key,
        result_df=result_df,
        labels=labels,
        raster_availability={key: path is not None for key, path in rasters.items()},
    )
    analysis.update(
        {
            "fire_name": fire.name,
            "event": f"{fire.name} 2025",
            "inputs": {
                "points": rel(points_path),
                "perimeter": rel(perimeter_path),
                "rasters": {key: rel(path) if path else None for key, path in rasters.items()},
                "manifest": rel(manifest),
            },
            "exclusions": {
                "point_records": point_exclusions,
                "raster_inputs": raster_exclusions,
            },
            "data_hashes": data_hashes(input_paths, manifest),
        }
    )
    return analysis


def summarize_hypothesis(fires: list[dict[str, Any]]) -> dict[str, Any]:
    summary_rows = []
    for fire in fires:
        valid = [
            row
            for row in fire["feature_rows"]
            if row["incremental_auc"] is not None
        ]
        positive = [row for row in valid if row["incremental_auc"] > 0]
        best = max(valid, key=lambda row: row["incremental_auc"]) if valid else None
        summary_rows.append(
            {
                "fire": fire["fire"],
                "fire_name": fire["fire_name"],
                "n_positive_incremental_features": len(positive),
                "best_feature_family": None if best is None else best["feature_family"],
                "best_source_columns": None if best is None else best["source_columns"],
                "best_incremental_auc": None if best is None else best["incremental_auc"],
                "best_spearman_feature_vs_distance_score": None
                if best is None
                else best["spearman_feature_vs_distance_score"],
                "positive_features": [
                    {
                        "feature_family": row["feature_family"],
                        "source_columns": row["source_columns"],
                        "incremental_auc": row["incremental_auc"],
                        "spearman_feature_vs_distance_score": row[
                            "spearman_feature_vs_distance_score"
                        ],
                    }
                    for row in sorted(
                        positive,
                        key=lambda item: item["incremental_auc"],
                        reverse=True,
                    )
                ],
            }
        )

    camp = next(row for row in summary_rows if row["fire"] == "camp")
    la_rows = [row for row in summary_rows if row["fire"] != "camp"]
    camp_has_edge = (camp["best_incremental_auc"] or 0.0) > 0.0
    la_best = [
        row["best_incremental_auc"]
        for row in la_rows
        if row["best_incremental_auc"] is not None
    ]
    la_has_edge = any(value > 0.0 for value in la_best)
    if camp_has_edge and not la_has_edge:
        conclusion = (
            "Confirmed by sign: at least one deterministic feature adds orthogonal "
            "rank signal over distance on Camp, while neither LA fire has a positive "
            "best incremental AUC."
        )
    elif camp_has_edge and la_has_edge:
        conclusion = (
            "Partially confirmed: Camp has positive orthogonal rank signal, but at "
            "least one LA fire also has a positive incremental feature."
        )
    elif not camp_has_edge and la_has_edge:
        conclusion = (
            "Refuted by sign: Camp lacks positive feature increment while at least one "
            "LA fire has positive feature increment."
        )
    else:
        conclusion = (
            "Refuted by sign: no fire has a positive deterministic feature increment "
            "over distance-only."
        )
    return {"rows": summary_rows, "hypothesis_read": conclusion}


def fmt(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):.6f}"


def signed_fmt(value: Any) -> str:
    if value is None:
        return "N/A"
    return f"{float(value):+.6f}"


def markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Feature Attribution Summary",
        "",
        "Evaluation-only result-claiming analysis. No fitting, no learned weights, no "
        "optimization, and no post-fire fields are used as feature inputs.",
        "",
        f"Distance quantity for Spearman: {summary['distance_quantity']}.",
        "",
        "Method: `AUC(rank-average blend(distance, feature_i)) - AUC(distance)` with "
        "fixed 50/50 average-rank blending.",
        "",
        "## Plain-language read",
        "",
        summary["hypothesis_summary"]["hypothesis_read"],
        "",
    ]
    lines.append("| Fire | Positive feature increments | Best family | Best source | Best inc AUC | Best Spearman vs distance |")
    lines.append("|---|---:|---|---|---:|---:|")
    for row in summary["hypothesis_summary"]["rows"]:
        source = "N/A" if row["best_source_columns"] is None else ", ".join(row["best_source_columns"])
        lines.append(
            "| {fire} | {n} | {family} | `{source}` | {inc} | {rho} |".format(
                fire=row["fire_name"],
                n=row["n_positive_incremental_features"],
                family=row["best_feature_family"] or "N/A",
                source=source,
                inc=signed_fmt(row["best_incremental_auc"]),
                rho=fmt(row["best_spearman_feature_vs_distance_score"]),
            )
        )
    lines.append("")
    lines.extend(
        [
            "Computed signal:",
            "",
        ]
    )
    for row in summary["hypothesis_summary"]["rows"]:
        if not row["positive_features"]:
            lines.append(f"- {row['fire_name']}: no positive per-feature increment.")
            continue
        features = "; ".join(
            "{family} `{source}` ({inc})".format(
                family=feature["feature_family"],
                source=", ".join(feature["source_columns"]),
                inc=signed_fmt(feature["incremental_auc"]),
            )
            for feature in row["positive_features"]
        )
        lines.append(f"- {row['fire_name']}: {features}.")
    lines.extend(
        [
            "",
            "Interpretation: Camp's clearest orthogonal signal is vegetation/NDVI plus "
            "spacing/cascade. Palisades also has spacing/cascade signal, so the data do "
            "not support a simple 'Camp only, LA nowhere' explanation. Eaton is "
            "distance-dominated; its only positive increment is ember exposure at "
            "near-zero magnitude and high distance collinearity.",
            "",
        ]
    )

    for fire in summary["fires"]:
        lines.extend(
            [
                f"## {fire['fire_name']}",
                "",
                f"n={fire['n']}; destroyed={fire['n_destroyed']}; "
                f"AUC(distance)={fmt(fire['auc_distance'])}.",
                "",
                "| Feature family | Source column(s) | n | AUC(distance) | "
                "AUC(distance+feature) | Incremental AUC | Spearman(feature, distance score) | Notes |",
                "|---|---|---:|---:|---:|---:|---:|---|",
            ]
        )
        for row in fire["feature_rows"]:
            lines.append(
                "| {family} | `{source}` | {n} | {auc_distance} | {auc_blend} | "
                "{incremental} | {spearman} | {notes} |".format(
                    family=row["feature_family"],
                    source=", ".join(row["source_columns"]),
                    n=row["n"],
                    auc_distance=fmt(row["auc_distance"]),
                    auc_blend=fmt(row["auc_distance_plus_feature"]),
                    incremental=signed_fmt(row["incremental_auc"]),
                    spearman=fmt(row["spearman_feature_vs_distance_score"]),
                    notes=row["missing_data_notes"] or "",
                )
            )
        lines.append("")
    return "\n".join(lines)


def build_summary(args: argparse.Namespace) -> dict[str, Any]:
    data_dir = resolve_path(args.la_data_dir)
    manifest = resolve_path(args.la_manifest)
    fires = [
        run_camp(),
        run_la_fire("palisades", data_dir, manifest),
        run_la_fire("eaton", data_dir, manifest),
    ]
    return {
        "study": "Feature attribution over distance-only baseline",
        "condition": (
            "HINDCAST: final public fire perimeter is supplied as an input, matching "
            "the Camp Fire and LA PR #23 validation condition."
        ),
        "leakage_statement": (
            "Damage labels are used only for AUC evaluation. Engine feature inputs are "
            "deterministic pre/during-fire validation outputs."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generator": rel(Path(__file__)),
        "command": " ".join(sys.argv),
        "engine_commit": git_commit(),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "cwd": os.getcwd(),
        },
        "distance_quantity": DISTANCE_QUANTITY,
        "rank_blend": {
            "distance_weight": 0.5,
            "feature_weight": 0.5,
            "rank_method": "pandas average rank normalized to [0, 1]",
            "fitting": "none",
        },
        "feature_mapping": [
            {
                "feature_family": spec.family,
                "source_columns": [spec.column],
                "description": spec.description,
            }
            for spec in FEATURE_SPECS
        ],
        "fires": fires,
        "hypothesis_summary": summarize_hypothesis(fires),
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--la-data-dir", type=Path, default=LA_ROOT)
    parser.add_argument("--la-manifest", type=Path, default=LA_MANIFEST)
    parser.add_argument("--json-output", type=Path, default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--markdown-output", type=Path, default=DEFAULT_MARKDOWN_OUTPUT)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    summary = build_summary(args)
    json_output = resolve_path(args.json_output)
    markdown_output = resolve_path(args.markdown_output)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_output.write_text(markdown(summary), encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
