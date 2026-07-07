#!/usr/bin/env python3
"""Perimeter-blind Camp Fire ablation.

This is evaluation-only. It does not edit the frozen reconstruction engine or
locked data. The blind legs reuse the engine's physics/scoring components while
replacing final-perimeter exposure features with pre-event-knowable geometry:
the ignition point and an origin-centered wind cone.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import os
import platform
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.validate_reconstruction import compute_edge_metrics, compute_metrics  # noqa: E402
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.forecast import (  # noqa: E402
    ORIGIN_DECAY_M,
    WIND_CONE_HALF_ANGLE_DEG,
    RasterBundle,
    load_rasters,
    score_forecast_exposure,
)

# Re-exported for tests that import these from this module; the perimeter-blind
# geometry helpers and per-parcel forecast kernel now live in src.engine.forecast
# so the product engine (reconstruct_fire_exposure(mode="forecast")) and this
# ablation share one canonical code path.
from src.engine.forecast import origin_decay_score, wind_exposure_from_origin  # noqa: E402,F401

# Module handle for the blind-scoring source guard: it introspects the real
# forecast kernel and its geometry helpers (public + private) to prove the
# perimeter-blind code path never reaches for the final perimeter.
from src.engine import forecast as forecast_engine  # noqa: E402
from src.data_paths import legacy_relpath, resolve_data_path, resolve_manifest_path  # noqa: E402
from src.fetch.admission import assert_forecast_admissible  # noqa: E402
from src.receipts import parse_manifest as receipts_parse_manifest  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402
from src.validation.ground_truth import load_ground_truth  # noqa: E402


DEFAULT_DATA_DIR = Path(os.environ.get("DATA_DIR", PROJECT_ROOT / "data"))
DEFAULT_RECEIPT = PROJECT_ROOT / "receipts/reference/perimeter_blind_ablation_receipt.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "results/perimeter_blind_ablation_summary.md"
FINAL_PERIMETER_REL = Path("data/processed/camp_fire_final.geojson")

# Substrings that must never appear in the perimeter-blind scoring source. Each
# is a real final-perimeter access path in this codebase (the perimeter loader,
# the signed-distance-to-perimeter feature, the perimeter wind-exposure feature,
# and the final-perimeter file itself). If any leaks into the blind code path the
# static guard fails before a single parcel is scored.
FORBIDDEN_BLIND_SOURCE_TOKENS = {
    "signed_distance_to_perimeter",
    "compute_wind_exposure_perimeter",
    "load_fire_perimeter",
    "camp_fire_final.geojson",
}


def json_dumps(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, default=str)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git(args: list[str]) -> str | None:
    result = subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        return str(path.resolve())


def parse_manifest(data_dir: Path) -> dict[str, str]:
    # Camp manifest, dual-layout; keys normalized to legacy form so lookups by
    # the receipt's legacy-form logical paths work in both layouts. Parsing
    # goes through the canonical src.receipts.parse_manifest (ManifestEntry
    # already carries the legacy-form key).
    manifest = resolve_manifest_path("camp2018", root=data_dir)
    if not manifest.exists():
        return {}
    return {entry.legacy_path: entry.sha256 for entry in receipts_parse_manifest(manifest)}


def data_hashes(data_dir: Path, paths: list[Path]) -> dict[str, dict[str, Any]]:
    manifest = parse_manifest(data_dir)
    rows = {}
    for path in paths:
        logical = rel_logical_data_path(data_dir, path)
        actual = sha256_file(path) if path.exists() and path.is_file() else None
        rows[logical] = {
            "path": str(path),
            "exists": path.exists(),
            "manifest_sha256": manifest.get(logical),
            "actual_sha256": actual,
            "matches_manifest": bool(actual and manifest.get(logical) == actual),
        }
    return rows


def rel_logical_data_path(data_dir: Path, path: Path) -> str:
    """Legacy-form logical path (``data/...``) of a locked input, layout-independent.

    Lexical containment is tried before resolved containment so a symlink-farm
    data root (links pointing outside ``data_dir``) still yields the logical
    path; event-pack locations normalize back to their legacy form.
    """
    for candidate, base in ((path, data_dir), (path.resolve(), data_dir.resolve())):
        try:
            rel_under = candidate.relative_to(base)
        except ValueError:
            continue
        return str(Path("data") / legacy_relpath(rel_under.as_posix()))
    return rel(path)


def assert_no_final_perimeter_in_blind_inputs(data_dir: Path, paths: list[Path]) -> None:
    """Reject any blind-scoring input that resolves to the final fire perimeter.

    ``data_dir`` is the read-only data root the logical path is taken relative
    to, so the check no longer depends on each path's own parent directory.
    """
    forbidden = FINAL_PERIMETER_REL.as_posix()
    offenders = []
    for path in paths:
        logical = rel_logical_data_path(data_dir, Path(path))
        if logical == forbidden or logical.endswith(forbidden) or Path(path).name == FINAL_PERIMETER_REL.name:
            offenders.append(str(path))
    if offenders:
        raise RuntimeError(
            "perimeter-blind scoring leg attempted to use the final perimeter: "
            + ", ".join(offenders)
        )


def assert_output_not_under_data_root(data_dir: Path, output_paths: list[Path]) -> None:
    """Reject writing any ablation output under the read-only data root.

    The locked data root is an input contract; receipts and summaries belong in
    the worktree (results/, receipts/), never inside data/.
    """
    data_root_resolved = data_dir.resolve()
    offenders = []
    for output in output_paths:
        resolved = Path(output).resolve()
        if resolved == data_root_resolved or data_root_resolved in resolved.parents:
            offenders.append(str(output))
    if offenders:
        raise RuntimeError(
            "ablation outputs must not be written under the read-only data root: "
            + ", ".join(offenders)
        )


def _scan_forbidden_perimeter_tokens(source: str) -> list[str]:
    """Return the forbidden perimeter-access tokens present in ``source``."""
    return sorted(token for token in FORBIDDEN_BLIND_SOURCE_TOKENS if token in source)


def assert_blind_scoring_source_is_perimeter_free() -> None:
    """Static guard: the perimeter-blind scoring code path must not read the
    final perimeter.

    Introspects the exact functions the blind legs run -- ``compute_blind_leg``
    plus the ``score_forecast_exposure`` kernel and its geometry helpers -- and
    fails if any final-perimeter access token appears in their source.
    """
    functions = (
        compute_blind_leg,
        forecast_engine.score_forecast_exposure,
        forecast_engine.origin_decay_score,
        forecast_engine.wind_exposure_from_origin,
        forecast_engine.bearing_from_origin,
        forecast_engine._origin_decay,
        forecast_engine._wind_cone_exposure,
        forecast_engine._bearing_from_origin,
        forecast_engine.angular_difference,
    )
    source = "\n".join(inspect.getsource(func) for func in functions)
    offenders = _scan_forbidden_perimeter_tokens(source)
    if offenders:
        raise RuntimeError(
            "perimeter-blind scoring source contains forbidden perimeter access: "
            + ", ".join(offenders)
        )


def load_camp_fire_points(data_dir: Path) -> tuple[gpd.GeoDataFrame, pd.DataFrame, np.ndarray]:
    gt_path = resolve_data_path("raw/camp_fire_full_with_addresses.csv", root=data_dir)
    gt_df = load_ground_truth(gt_path)
    geometry = [Point(lon, lat) for lon, lat in zip(gt_df["lon"], gt_df["lat"], strict=True)]
    parcels = gpd.GeoDataFrame(gt_df, geometry=geometry, crs="EPSG:4326")
    labels = gt_df["is_destroyed"].to_numpy(dtype=float)
    return parcels, gt_df, labels


def raster_paths(data_dir: Path) -> dict[str, Path | None]:
    candidates = {
        "dem": resolve_data_path("external/dem/paradise_dem_3dep.tif", root=data_dir),
        "fuel": resolve_data_path("external/landfire/fbfm40.tif", root=data_dir),
        "canopy": resolve_data_path("external/nlcd/tree_canopy_cover.tif", root=data_dir),
        "ndvi": resolve_data_path("external/ndvi/camp_fire_ndvi_pre.tif", root=data_dir),
    }
    return {key: path if path.exists() else None for key, path in candidates.items()}


def compute_blind_leg(
    parcels_gdf: gpd.GeoDataFrame,
    rasters: RasterBundle,
    leg: str,
) -> pd.DataFrame:
    """Score a perimeter-blind leg via the shared canonical forecast kernel.

    Leg A ("ignition_point_only") is exactly the forecast path the product engine
    runs as reconstruct_fire_exposure(mode="forecast"); leg B adds the downwind
    wind cone. Both delegate to src.engine.forecast.score_forecast_exposure, so
    this ablation measures the same code the product ships.
    """
    if leg not in {"ignition_point_only", "ignition_wind_cone"}:
        raise ValueError(f"unknown blind leg: {leg}")
    return score_forecast_exposure(
        parcels_gdf,
        rasters,
        ignition_point=CAMP_FIRE["origin"],
        wind_dir_deg=float(CAMP_FIRE["wind_direction_deg"]),
        wind_speed_kmh=float(CAMP_FIRE["wind_speed_kmh"]),
        use_wind_cone=(leg == "ignition_wind_cone"),
    )


def metric_block(scores: np.ndarray, labels: np.ndarray, edge_mask: np.ndarray, name: str) -> dict[str, Any]:
    metrics = compute_metrics(scores, labels, name=name)
    edge_df = pd.DataFrame(
        {
            "score": scores,
            "is_destroyed": labels,
            "distance_to_edge_m": np.where(edge_mask, 0.0, 5001.0),
        }
    )
    edge = compute_edge_metrics(edge_df, "score")
    return {
        "overall": {
            "auc": metrics["auc"],
            "spearman": metrics["spearman"],
            "p_value": metrics.get("p_value"),
            "p10": metrics["p10"],
            "n": int(len(scores)),
        },
        "edge": edge,
    }


def run_hindcast_reference(
    parcels_gdf: gpd.GeoDataFrame,
    data_dir: Path,
    raster_path_map: dict[str, Path | None],
) -> tuple[pd.DataFrame, Any]:
    perimeter_path = resolve_data_path("processed/camp_fire_final.geojson", root=data_dir)
    perimeter = load_fire_perimeter(perimeter_path)
    result = reconstruct_fire_exposure(
        parcels_gdf=parcels_gdf,
        fire_perimeter=perimeter,
        wind_dir_deg=float(CAMP_FIRE["wind_direction_deg"]),
        wind_speed_kmh=float(CAMP_FIRE["wind_speed_kmh"]),
        dem_path=raster_path_map["dem"],
        fuel_path=raster_path_map["fuel"],
        canopy_path=raster_path_map["canopy"],
        ndvi_path=raster_path_map["ndvi"],
        mode="reconstruction",
    )
    return result, perimeter


def build_delta_table(metrics: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    reference = metrics["hindcast_final_perimeter"]
    rows = []
    for leg, block in metrics.items():
        rows.append(
            {
                "leg": leg,
                "overall_auc": block["overall"]["auc"],
                "edge_auc": block["edge"]["auc"],
                "overall_delta_vs_hindcast": (
                    None
                    if block["overall"]["auc"] is None or reference["overall"]["auc"] is None
                    else block["overall"]["auc"] - reference["overall"]["auc"]
                ),
                "edge_delta_vs_hindcast": (
                    None
                    if block["edge"]["auc"] is None or reference["edge"]["auc"] is None
                    else block["edge"]["auc"] - reference["edge"]["auc"]
                ),
                "edge_n": block["edge"]["n"],
            }
        )
    return rows


def write_summary(path: Path, receipt: dict[str, Any]) -> None:
    rows = receipt["delta_table"]
    lines = [
        "# Perimeter-Blind Ablation",
        "",
        "This result reframes the frozen Camp Fire benchmark as a hindcast conditional on the final fire perimeter. "
        "It does not invalidate the hindcast receipt.",
        "",
        "| Leg | Overall AUC | Edge AUC | Overall Delta | Edge Delta | Edge n |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {leg} | {overall_auc} | {edge_auc} | {overall_delta} | {edge_delta} | {edge_n} |".format(
                leg=row["leg"],
                overall_auc=format_metric(row["overall_auc"]),
                edge_auc=format_metric(row["edge_auc"]),
                overall_delta=format_metric(row["overall_delta_vs_hindcast"], signed=True),
                edge_delta=format_metric(row["edge_delta_vs_hindcast"], signed=True),
                edge_n=row["edge_n"],
            )
        )
    lines.extend(
        [
            "",
            "The ignition-only and wind-cone legs use no final perimeter for scoring. "
            "The final perimeter is used only for the hindcast reference and the benchmark edge-zone evaluation subset.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def format_metric(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.4f}" if signed else f"{value:.4f}"


def build_receipt(args: argparse.Namespace) -> dict[str, Any]:
    data_dir = args.data_dir.resolve()
    receipt_path = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    summary_path = args.summary if args.summary.is_absolute() else PROJECT_ROOT / args.summary
    assert_output_not_under_data_root(data_dir, [receipt_path, summary_path])
    assert_blind_scoring_source_is_perimeter_free()

    parcels_gdf, gt_df, labels = load_camp_fire_points(data_dir)
    paths = raster_paths(data_dir)
    blind_input_paths = [resolve_data_path("raw/camp_fire_full_with_addresses.csv", root=data_dir)]
    blind_input_paths.extend(path for path in paths.values() if path is not None)
    assert_no_final_perimeter_in_blind_inputs(data_dir, blind_input_paths)
    # Temporal admission (ADR-002 decision 3, second half): the blind legs are
    # forecast mode, so any receipt-classified non-forecast_clean fragment is
    # refused. camp2018 predates the receipt lane and is allowlisted in
    # src/fetch/admission.py (pre-receipt-lane data, temporal law enforced by
    # H7 review).
    assert_forecast_admissible(blind_input_paths, data_root=data_dir)

    rasters = load_rasters(paths)
    ignition_only = compute_blind_leg(parcels_gdf, rasters, "ignition_point_only")
    wind_cone = compute_blind_leg(parcels_gdf, rasters, "ignition_wind_cone")

    hindcast, _perimeter = run_hindcast_reference(parcels_gdf, data_dir, paths)
    edge_mask = (hindcast["distance_to_edge_m"] >= -1000) & (hindcast["distance_to_edge_m"] <= 500)
    edge_mask_array = edge_mask.to_numpy(dtype=bool)

    metrics = {
        "hindcast_final_perimeter": metric_block(
            hindcast["intensity_score"].to_numpy(dtype=float),
            labels,
            edge_mask_array,
            "Hindcast final perimeter",
        ),
        "ignition_point_only": metric_block(
            ignition_only["intensity_score"].to_numpy(dtype=float),
            labels,
            edge_mask_array,
            "Ignition point only",
        ),
        "ignition_wind_cone": metric_block(
            wind_cone["intensity_score"].to_numpy(dtype=float),
            labels,
            edge_mask_array,
            "Ignition point + wind cone",
        ),
    }
    input_paths = blind_input_paths + [
        resolve_data_path("processed/camp_fire_final.geojson", root=data_dir)
    ]
    receipt = {
        "schema_version": 1,
        "analysis": "perimeter_blind_ablation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "interpretation": {
            "headline": (
                "The frozen Camp Fire benchmark is a hindcast conditional on the final perimeter; "
                "the blind legs estimate pre-event geometry performance."
            ),
            "does_not_invalidate_hindcast": True,
        },
        "data": {
            "n": int(len(labels)),
            "destroyed": int(labels.sum()),
            "edge_n": int(edge_mask_array.sum()),
            "documented_exclusion": "load_ground_truth excludes 29 non-Camp Fire rows",
        },
        "geometry_legs": {
            "hindcast_final_perimeter": {
                "scoring_uses_final_perimeter": True,
                "purpose": "frozen benchmark reference and edge-zone subset",
            },
            "ignition_point_only": {
                "scoring_uses_final_perimeter": False,
                "geometry": "Camp Fire origin near Pulga only",
                "distance_decay_m": ORIGIN_DECAY_M,
            },
            "ignition_wind_cone": {
                "scoring_uses_final_perimeter": False,
                "geometry": "Camp Fire origin plus wind-push cone",
                "wind_direction_deg": CAMP_FIRE["wind_direction_deg"],
                "wind_speed_kmh": CAMP_FIRE["wind_speed_kmh"],
                "half_angle_deg": WIND_CONE_HALF_ANGLE_DEG,
                "distance_decay_m": ORIGIN_DECAY_M,
            },
        },
        "final_perimeter_access_assertion": {
            "blind_scoring_input_paths": [rel_logical_data_path(data_dir, path) for path in blind_input_paths],
            "final_perimeter_path": FINAL_PERIMETER_REL.as_posix(),
            "blind_legs_load_final_perimeter": False,
            "final_perimeter_used_for_edge_eval_and_hindcast_reference": True,
        },
        "metrics": metrics,
        "delta_table": build_delta_table(metrics),
        "data_hashes": data_hashes(data_dir, input_paths),
        "environment": {
            "python": sys.version,
            "platform": platform.platform(),
        },
        "provenance": {
            "git_commit": git(["rev-parse", "HEAD"]),
            "git_branch": git(["branch", "--show-current"]),
            "git_dirty": bool(git(["status", "--porcelain"])),
            "origin_main": git(["rev-parse", "origin/main"]),
            "command": " ".join(shlex.quote(part) for part in sys.argv),
        },
    }
    return receipt


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    receipt = build_receipt(args)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    args.receipt.write_text(json_dumps(receipt) + "\n", encoding="utf-8")
    write_summary(args.summary, receipt)
    print(json_dumps({"metrics": receipt["metrics"], "delta_table": receipt["delta_table"]}))
    print(f"Receipt written: {args.receipt}")
    print(f"Summary written: {args.summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
