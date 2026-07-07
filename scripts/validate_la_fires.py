#!/usr/bin/env python3
"""Run frozen Config D reconstruction on LA 2025 fire DINS points."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src import receipts  # noqa: E402
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.evaluation.fires import FIRES, LA_MANIFEST, LA_ROOT  # noqa: E402

# Shared evaluation substrate (src/evaluation, ADR-001 d4/d10 harvest). The
# names below moved there verbatim; this script keeps its public path and
# re-exports them for existing consumers.
from src.evaluation.frames import (  # noqa: E402, F401
    forbidden_engine_columns,
    load_points,
    raster_paths,
    rel,
)
from src.evaluation.stats import (  # noqa: E402
    compute_edge_metrics,
    compute_metrics,
    distance_baseline,
)
from src.spatial.analysis import load_fire_perimeter  # noqa: E402

# Shared receipt plumbing (src/receipts.py, ADR-001 decision 7b).
sha256_file = receipts.sha256_file


def parse_manifest(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    return receipts.manifest_hashes(path)


# rel / load_points / forbidden_engine_columns / raster_paths (and the
# SAFE_ENGINE_COLUMNS guard) live in src/evaluation/frames.py; re-exported above.


def git_commit() -> str | None:
    return receipts.git_commit(PROJECT_ROOT)


def data_hashes(paths: list[Path], manifest: Path) -> dict[str, str]:
    manifest_entries = parse_manifest(manifest)
    hashes: dict[str, str] = {}
    for path in paths:
        if path.exists():
            rel_path = rel(path)
            hashes[rel_path] = manifest_entries.get(rel_path) or sha256_file(path)
    if manifest.exists():
        hashes[rel(manifest)] = sha256_file(manifest)
    return hashes


def run_fire(fire_key: str, data_dir: Path, manifest: Path, receipt: Path) -> dict[str, Any]:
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
        mode="reconstruction",
    )

    scores = result_df["intensity_score"].to_numpy(dtype=float)
    merged = result_df.copy()
    merged["config_score"] = scores
    merged["is_destroyed"] = labels
    metrics = compute_metrics(scores, labels, name=f"{fire.name} Config D")
    edge = compute_edge_metrics(merged, "config_score")

    distance_scores = distance_baseline(result_df)
    merged["score_distance"] = distance_scores
    distance_metrics = compute_metrics(
        distance_scores,
        labels,
        name=f"{fire.name} distance-only baseline",
    )
    distance_edge = compute_edge_metrics(merged, "score_distance")

    input_paths = [points_path, perimeter_path, *[path for path in rasters.values() if path]]
    receipt_data = {
        "study": "LA 2025 Palisades/Eaton generalization backtest",
        "condition": (
            "HINDCAST: final public fire perimeter is supplied as an input, matching the "
            "Camp Fire frozen benchmark condition. Perimeter-blind ablation is a separate "
            "Camp Fire experiment."
        ),
        "fire": fire_key,
        "fire_name": fire.name,
        "config": "D",
        "engine": "src.engine.reconstructor.reconstruct_fire_exposure",
        "engine_commit": git_commit(),
        "frozen_wind_assumption": {
            "source": "Camp Fire receipt constants reused for blind generalization",
            "wind_direction_deg": CAMP_FIRE["wind_direction_deg"],
            "wind_speed_kmh": CAMP_FIRE["wind_speed_kmh"],
        },
        "command": receipts.command_line(),
        "environment": receipts.environment_fingerprint(),
        "n_buildings": int(len(labels)),
        "n_destroyed": int(labels.sum()),
        "n_not_destroyed": int(len(labels) - labels.sum()),
        "auc": metrics["auc"],
        "edge_auc": edge["auc"],
        "edge_zone": edge,
        "baselines": {
            "distance_only": {
                "description": "Same-sample perimeter-distance shortcut; evaluation-only baseline.",
                "all_parcels": {
                    "auc": distance_metrics["auc"],
                    "spearman": distance_metrics["spearman"],
                    "p10": distance_metrics["p10"],
                },
                "edge_zone": distance_edge,
            }
        },
        "data_hashes": data_hashes(input_paths, manifest),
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
        "leakage_statement": (
            "DINS damage/post-fire fields are loaded only into labels after scoring. "
            "The engine input GeoDataFrame contains only fire, source_objectid, lon, lat, "
            "and geometry."
        ),
    }
    receipts.write_receipt(receipt, receipt_data, trailing_newline=False)
    print(json.dumps(receipt_data, indent=2, sort_keys=True))
    return receipt_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fire", required=True, choices=sorted(FIRES))
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=LA_ROOT,
        help="LA acquisition directory. Defaults to data/external/la2025.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=LA_MANIFEST,
        help="LA data manifest. Defaults to data/MANIFEST-la2025.sha256.",
    )
    parser.add_argument("--receipt", required=True, type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    data_dir = args.data_dir if args.data_dir.is_absolute() else PROJECT_ROOT / args.data_dir
    manifest = args.manifest if args.manifest.is_absolute() else PROJECT_ROOT / args.manifest
    receipt = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    run_fire(args.fire, data_dir, manifest, receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
