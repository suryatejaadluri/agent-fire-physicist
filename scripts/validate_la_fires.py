#!/usr/bin/env python3
"""Run frozen Config D reconstruction on LA 2025 fire DINS points."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.acquire.la_fires import FIRES, LA_MANIFEST, LA_ROOT, POST_FIRE_FIELD_TOKENS  # noqa: E402
from scripts.validate_reconstruction import (  # noqa: E402
    compute_edge_metrics,
    compute_metrics,
    distance_baseline,
)
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402


SAFE_ENGINE_COLUMNS = {"fire", "source_objectid", "lon", "lat", "geometry"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_manifest(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    if not path.exists():
        return entries
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip():
            continue
        digest, rel_path = raw_line.split(maxsplit=1)
        entries[rel_path] = digest
    return entries


def rel(path: Path) -> str:
    """Return a logical repo path even when LA data is symlinked externally."""

    absolute = path if path.is_absolute() else PROJECT_ROOT / path
    try:
        return str(absolute.absolute().relative_to(PROJECT_ROOT.absolute()))
    except ValueError:
        real = absolute.resolve()
        try:
            return str((LA_ROOT / real.relative_to(LA_ROOT.resolve())).relative_to(PROJECT_ROOT))
        except ValueError:
            raise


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


def load_points(path: Path, fire_key: str) -> tuple[gpd.GeoDataFrame, np.ndarray, list[dict[str, Any]]]:
    df = pd.read_csv(path)
    fire = FIRES[fire_key]
    exclusions: list[dict[str, Any]] = []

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
    for _, row in df.loc[~in_bounds].iterrows():
        exclusions.append(
            {
                "source_objectid": row.get("source_objectid"),
                "reason": "outside per-fire bbox or missing label",
                "lon": None if pd.isna(row.get("lon")) else float(row["lon"]),
                "lat": None if pd.isna(row.get("lat")) else float(row["lat"]),
            }
        )
    df = df.loc[in_bounds].copy()
    labels = df["is_destroyed"].astype(float).to_numpy()
    if len(set(labels.tolist())) < 2:
        raise ValueError(f"{path} labels have only one class; AUC is undefined")

    engine_df = df[["fire", "source_objectid", "lon", "lat"]].copy()
    forbidden = forbidden_engine_columns(engine_df.columns)
    if forbidden:
        raise ValueError(f"Forbidden post-fire columns in engine input: {forbidden}")

    geometry = [Point(lon, lat) for lon, lat in zip(engine_df["lon"], engine_df["lat"])]
    parcels = gpd.GeoDataFrame(engine_df, geometry=geometry, crs="EPSG:4326")
    return parcels, labels, exclusions


def forbidden_engine_columns(columns) -> list[str]:
    offenders: list[str] = []
    for column in columns:
        text = str(column).lower()
        if column not in SAFE_ENGINE_COLUMNS and (
            str(column).upper() == "STRUCTURETYPE"
            or any(token in text for token in POST_FIRE_FIELD_TOKENS)
        ):
            offenders.append(str(column))
    return offenders


def raster_paths(data_dir: Path, fire_key: str) -> tuple[dict[str, Path | None], list[dict[str, str]]]:
    raster_dir = data_dir / fire_key / "rasters"
    candidates = {
        "dem": raster_dir / f"{fire_key}_dem_3dep.tif",
        "fuel": raster_dir / f"{fire_key}_fbfm40.tif",
        "canopy": raster_dir / f"{fire_key}_tree_canopy_cover.tif",
        "ndvi": raster_dir / f"{fire_key}_ndvi_pre.tif",
    }
    paths: dict[str, Path | None] = {}
    exclusions: list[dict[str, str]] = []
    for key, path in candidates.items():
        if path.exists():
            paths[key] = path
        else:
            paths[key] = None
            exclusions.append({"input": key, "reason": f"missing raster {rel(path)}"})
    return paths, exclusions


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
        "command": " ".join(sys.argv),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "cwd": os.getcwd(),
        },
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
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(receipt_data, indent=2, sort_keys=True), encoding="utf-8")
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
