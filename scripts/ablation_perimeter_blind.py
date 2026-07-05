#!/usr/bin/env python3
"""Perimeter-blind Camp Fire ablation.

Evaluation-only script. It leaves the frozen engine, scoring code, and locked
data untouched. Blind legs reuse the same scoring surface but replace final
perimeter exposure with pre-event-knowable geometry: the ignition point and an
origin-centered wind spread cone.
"""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import math
import os
import platform
import shlex
import subprocess
import sys
from dataclasses import dataclass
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
from src.config import (  # noqa: E402
    CAMP_FIRE,
    FUEL_LOADS_KG_M2,
    FUEL_MODELS,
    HEAT_OF_COMBUSTION,
    HEAT_THRESHOLDS,
)
from src.data.fetch_fuel import get_fuel_model_at, load_fuel_raster  # noqa: E402
from src.data.fetch_terrain import load_dem  # noqa: E402
from src.data.fetch_vegetation import (  # noqa: E402
    get_canopy_at,
    get_ndvi_at,
    load_canopy_raster,
    load_ndvi_raster,
    vegetation_dryness_score,
)
from src.engine.ember import ember_probability_zones  # noqa: E402
from src.engine.intensity import adjust_ember_for_canopy, reconstruction_intensity_score  # noqa: E402
from src.engine.neighborhood import compute_neighborhood_features  # noqa: E402
from src.engine.physics import rothermel_rate_of_spread, stefan_boltzmann_heat_flux  # noqa: E402
from src.engine.reconstructor import (  # noqa: E402
    byram_flame_length,
    classify_fire_zone,
    compute_cascade_potential,
    reconstruct_fire_exposure,
)
from src.engine.terrain import (  # noqa: E402
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
)
from src.spatial.analysis import load_fire_perimeter  # noqa: E402
from src.spatial.distance import DEGREES_TO_METERS, distance_from_origin  # noqa: E402
from src.validation.ground_truth import load_ground_truth  # noqa: E402


DEFAULT_DATA_ROOT = Path(os.environ.get("DATA_ROOT", PROJECT_ROOT / "data"))
DEFAULT_RECEIPT = PROJECT_ROOT / "results/perimeter_blind_ablation_receipt.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "results/perimeter_blind_ablation_summary.md"
FINAL_PERIMETER_REL = Path("processed/camp_fire_final.geojson")
ORIGIN_DECAY_M = float(CAMP_FIRE["max_spotting_distance_km"]) * 1000.0
WIND_CONE_HALF_ANGLE_DEG = 45.0
NON_BURNABLE = {91, 92, 93, 98, 99}
FORBIDDEN_BLIND_SOURCE_TOKENS = {
    "signed_distance_to_perimeter",
    "compute_wind_exposure_perimeter",
    "load_fire_perimeter",
    "camp_fire_final.geojson",
}


@dataclass(frozen=True)
class RasterBundle:
    dem_path: Path | None
    fuel_path: Path | None
    canopy_path: Path | None
    ndvi_path: Path | None
    dem_data: Any
    dem_transform: Any
    dem_crs: Any
    terrain_grids: Any
    fuel_data: Any
    fuel_transform: Any
    fuel_crs: Any
    fuel_nodata: Any
    canopy_data: Any
    canopy_transform: Any
    canopy_crs: Any
    canopy_nodata: Any
    ndvi_data: Any
    ndvi_transform: Any
    ndvi_crs: Any
    ndvi_nodata: Any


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
    return result.stdout.strip() if result.returncode == 0 else None


def rel_project(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        return str(path.resolve())


def rel_data_path(data_root: Path, path: Path) -> str:
    try:
        return str(path.resolve().relative_to(data_root.resolve()))
    except ValueError:
        return str(path.resolve())


def parse_manifest(data_root: Path) -> dict[str, str]:
    manifest = data_root / "MANIFEST.sha256"
    if not manifest.exists():
        return {}

    entries: dict[str, str] = {}
    for line in manifest.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        digest, rel_path = line.split(maxsplit=1)
        entries[rel_path.removeprefix("data/")] = digest
    return entries


def data_hashes(data_root: Path, paths: list[Path]) -> dict[str, dict[str, Any]]:
    manifest = parse_manifest(data_root)
    rows = {}
    for path in paths:
        logical = rel_data_path(data_root, path)
        actual = sha256_file(path) if path.exists() and path.is_file() else None
        rows[logical] = {
            "path": str(path),
            "exists": path.exists(),
            "manifest_sha256": manifest.get(logical),
            "actual_sha256": actual,
            "matches_manifest": bool(actual and manifest.get(logical) == actual),
        }
    return rows


def assert_output_not_under_data_root(data_root: Path, output_paths: list[Path]) -> None:
    data_root_resolved = data_root.resolve()
    offenders = []
    for output in output_paths:
        resolved = output.resolve()
        if resolved == data_root_resolved or data_root_resolved in resolved.parents:
            offenders.append(str(output))
    if offenders:
        raise RuntimeError(
            "ablation outputs must not be written under the read-only data root: "
            + ", ".join(offenders)
        )


def assert_no_final_perimeter_in_blind_inputs(data_root: Path, paths: list[Path]) -> None:
    offenders = []
    for path in paths:
        logical = rel_data_path(data_root, path)
        if logical == FINAL_PERIMETER_REL.as_posix() or path.name == FINAL_PERIMETER_REL.name:
            offenders.append(str(path))
    if offenders:
        raise RuntimeError(
            "perimeter-blind scoring leg attempted to use the final perimeter: "
            + ", ".join(offenders)
        )


def assert_blind_scoring_source_is_perimeter_free() -> None:
    source = "\n".join(
        inspect.getsource(obj)
        for obj in (
            compute_blind_leg,
            origin_decay_score,
            wind_exposure_from_origin,
            bearing_from_origin,
        )
    )
    offenders = sorted(token for token in FORBIDDEN_BLIND_SOURCE_TOKENS if token in source)
    if offenders:
        raise RuntimeError(
            "perimeter-blind scoring source contains forbidden perimeter access: "
            + ", ".join(offenders)
        )


def load_camp_fire_points(data_root: Path) -> tuple[gpd.GeoDataFrame, pd.DataFrame, np.ndarray]:
    gt_path = data_root / "raw/camp_fire_full_with_addresses.csv"
    gt_df = load_ground_truth(gt_path)
    geometry = [Point(lon, lat) for lon, lat in zip(gt_df["lon"], gt_df["lat"], strict=True)]
    parcels = gpd.GeoDataFrame(gt_df, geometry=geometry, crs="EPSG:4326")
    labels = gt_df["is_destroyed"].to_numpy(dtype=float)
    return parcels, gt_df, labels


def raster_paths(data_root: Path) -> dict[str, Path | None]:
    candidates = {
        "dem": data_root / "external/dem/paradise_dem_3dep.tif",
        "fuel": data_root / "external/landfire/fbfm40.tif",
        "canopy": data_root / "external/nlcd/tree_canopy_cover.tif",
        "ndvi": data_root / "external/ndvi/camp_fire_ndvi_pre.tif",
    }
    return {key: path if path.exists() else None for key, path in candidates.items()}


def load_rasters(paths: dict[str, Path | None]) -> RasterBundle:
    dem_data = dem_transform = dem_crs = terrain_grids = None
    if paths["dem"] is not None:
        dem_data, dem_transform, dem_crs = load_dem(paths["dem"])
        terrain_grids = compute_terrain_grid(dem_data, dem_transform)

    fuel_data = fuel_transform = fuel_crs = fuel_nodata = None
    if paths["fuel"] is not None:
        fuel_data, fuel_transform, fuel_crs, fuel_nodata = load_fuel_raster(paths["fuel"])

    canopy_data = canopy_transform = canopy_crs = canopy_nodata = None
    if paths["canopy"] is not None:
        canopy_data, canopy_transform, canopy_crs, canopy_nodata = load_canopy_raster(
            paths["canopy"]
        )

    ndvi_data = ndvi_transform = ndvi_crs = ndvi_nodata = None
    if paths["ndvi"] is not None:
        ndvi_data, ndvi_transform, ndvi_crs, ndvi_nodata = load_ndvi_raster(paths["ndvi"])

    return RasterBundle(
        dem_path=paths["dem"],
        fuel_path=paths["fuel"],
        canopy_path=paths["canopy"],
        ndvi_path=paths["ndvi"],
        dem_data=dem_data,
        dem_transform=dem_transform,
        dem_crs=dem_crs,
        terrain_grids=terrain_grids,
        fuel_data=fuel_data,
        fuel_transform=fuel_transform,
        fuel_crs=fuel_crs,
        fuel_nodata=fuel_nodata,
        canopy_data=canopy_data,
        canopy_transform=canopy_transform,
        canopy_crs=canopy_crs,
        canopy_nodata=canopy_nodata,
        ndvi_data=ndvi_data,
        ndvi_transform=ndvi_transform,
        ndvi_crs=ndvi_crs,
        ndvi_nodata=ndvi_nodata,
    )


def bearing_from_origin(lon: float, lat: float) -> float:
    origin_lon, origin_lat = CAMP_FIRE["origin"]
    dx = (lon - origin_lon) * DEGREES_TO_METERS * math.cos(math.radians(lat))
    dy = (lat - origin_lat) * DEGREES_TO_METERS
    return math.degrees(math.atan2(dx, dy)) % 360.0


def angular_difference(a: float, b: float) -> float:
    diff = abs(a - b)
    return 360.0 - diff if diff > 180.0 else diff


def wind_exposure_from_origin(
    lon: float,
    lat: float,
    half_angle: float = WIND_CONE_HALF_ANGLE_DEG,
) -> float:
    wind_push_dir = (float(CAMP_FIRE["wind_direction_deg"]) + 180.0) % 360.0
    diff = angular_difference(bearing_from_origin(lon, lat), wind_push_dir)
    return float(max(0.0, 1.0 - diff / half_angle))


def origin_decay_score(distance_m: float, wind_exposure: float = 0.0) -> float:
    base = 0.5 * math.exp(-distance_m / ORIGIN_DECAY_M)
    wind_factor = 0.25 + 0.75 * wind_exposure if wind_exposure else 1.0
    return float(min(1.0, max(0.0, base * wind_factor)))


def compute_blind_leg(
    parcels_gdf: gpd.GeoDataFrame,
    rasters: RasterBundle,
    leg: str,
) -> pd.DataFrame:
    if leg not in {"ignition_point_only", "ignition_wind_cone"}:
        raise ValueError(f"unknown blind leg: {leg}")

    neighborhood = compute_neighborhood_features(parcels_gdf, fire_perimeter_geom=None)
    rows = []
    for idx in parcels_gdf.index:
        geom = parcels_gdf.loc[idx, "geometry"]
        centroid = geom.centroid
        lon, lat = centroid.x, centroid.y
        origin_distance_m = distance_from_origin(lon, lat, CAMP_FIRE["origin"])

        if leg == "ignition_point_only":
            wind_exp = 0.0
            is_downwind = False
        else:
            wind_exp = wind_exposure_from_origin(lon, lat)
            is_downwind = wind_exp > 0.0

        synthetic_distance_m = origin_distance_m
        distance_score = origin_decay_score(synthetic_distance_m, wind_exp)
        fire_zone = classify_fire_zone(synthetic_distance_m, wind_exp)

        slope_deg = 0.0
        aspect_deg = 0.0
        terrain_class = 4
        terrain_wind_mult = 1.0
        if rasters.terrain_grids is not None and rasters.dem_transform is not None:
            terrain = get_terrain_features_at_point(
                lat, lon, rasters.terrain_grids, rasters.dem_transform, rasters.dem_crs
            )
            if not np.isnan(terrain.get("slope", np.nan)):
                slope_deg = float(terrain["slope"])
                aspect_deg = float(terrain["aspect"])
                terrain_class = int(terrain["terrain_class"])
                terrain_wind_mult = wind_acceleration_factor(
                    terrain_class,
                    float(CAMP_FIRE["wind_direction_deg"]),
                    aspect_deg,
                )

        effective_wind = float(CAMP_FIRE["wind_speed_kmh"]) * terrain_wind_mult

        fuel_model = 9
        if rasters.fuel_data is not None and rasters.fuel_transform is not None:
            sampled = get_fuel_model_at(
                lat,
                lon,
                rasters.fuel_data,
                rasters.fuel_transform,
                rasters.fuel_crs,
                rasters.fuel_nodata,
            )
            if sampled in FUEL_MODELS:
                fuel_model = int(sampled)
        raw_fuel_model = fuel_model
        if fuel_model in NON_BURNABLE:
            fuel_model = 9

        spread_rate = rothermel_rate_of_spread(fuel_model, effective_wind, slope_deg)
        fuel_load = FUEL_LOADS_KG_M2.get(fuel_model, 0.16)
        fireline_intensity = HEAT_OF_COMBUSTION * fuel_load * (spread_rate / 60.0)
        flame_length = byram_flame_length(fireline_intensity)
        heat_flux = stefan_boltzmann_heat_flux(
            1000.0,
            max(synthetic_distance_m, 1.0),
            flame_length if flame_length > 0 else 10.0,
        )

        ember_exp = ember_probability_zones(
            synthetic_distance_m,
            float(CAMP_FIRE["wind_speed_kmh"]),
            is_downwind,
        )

        canopy_pct = 30.0
        if rasters.canopy_data is not None and rasters.canopy_transform is not None:
            canopy_pct = get_canopy_at(
                lat,
                lon,
                rasters.canopy_data,
                rasters.canopy_transform,
                rasters.canopy_crs,
                rasters.canopy_nodata,
            )

        ndvi_val = 0.3
        if rasters.ndvi_data is not None and rasters.ndvi_transform is not None:
            ndvi_val = get_ndvi_at(
                lat,
                lon,
                rasters.ndvi_data,
                rasters.ndvi_transform,
                rasters.ndvi_crs,
                rasters.ndvi_nodata,
            )

        n_10m = neighborhood.loc[idx, "n_within_10m"] if idx in neighborhood.index else 0
        n_30m = neighborhood.loc[idx, "n_within_30m"] if idx in neighborhood.index else 0
        spacing = (
            neighborhood.loc[idx, "building_spacing_score"] if idx in neighborhood.index else 0.0
        )
        n_10m = 0.0 if pd.isna(n_10m) else float(n_10m)
        n_30m = 0.0 if pd.isna(n_30m) else float(n_30m)
        spacing = 0.0 if pd.isna(spacing) else float(spacing)
        cascade_potential = compute_cascade_potential(n_10m, n_30m, spacing)

        norm_fireline = (
            min(1.0, math.log1p(fireline_intensity) / math.log1p(10000))
            if fireline_intensity > 0
            else 0.0
        )
        norm_heat = min(1.0, heat_flux / HEAT_THRESHOLDS["structural_failure"])
        ember_adjusted = adjust_ember_for_canopy(ember_exp, canopy_pct)
        canopy_score = canopy_pct / 100.0

        intensity_score = reconstruction_intensity_score(
            distance_to_edge_m=synthetic_distance_m,
            distance_score=distance_score,
            canopy_score=canopy_score,
            cascade_potential=cascade_potential,
            norm_fireline=norm_fireline,
            norm_heat=norm_heat,
            ember_adjusted=ember_adjusted,
            wind_exposure=wind_exp,
        )

        rows.append(
            {
                "distance_to_edge_m": synthetic_distance_m,
                "distance_score": distance_score,
                "origin_distance_m": origin_distance_m,
                "wind_cone_exposure": wind_exp,
                "fire_zone": fire_zone,
                "estimated_heat_flux_kw": heat_flux,
                "ember_exposure": ember_exp,
                "wind_exposure": wind_exp,
                "terrain_wind_multiplier": terrain_wind_mult,
                "effective_wind_speed": effective_wind,
                "spread_rate_m_min": spread_rate,
                "fireline_intensity_kw_m": fireline_intensity,
                "flame_length_m": flame_length,
                "fuel_model": fuel_model,
                "raw_fuel_model": raw_fuel_model,
                "fuel_load_kg_m2": fuel_load,
                "canopy_cover_pct": canopy_pct,
                "ndvi": ndvi_val,
                "vegetation_dryness": vegetation_dryness_score(ndvi_val),
                "n_within_10m": n_10m,
                "n_within_30m": n_30m,
                "building_spacing_score": spacing,
                "cascade_potential": cascade_potential,
                "intensity_score": intensity_score,
            }
        )
    return pd.DataFrame(rows, index=parcels_gdf.index)


def metric_block(
    scores: np.ndarray,
    labels: np.ndarray,
    edge_mask: np.ndarray,
    name: str,
) -> dict[str, Any]:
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
    data_root: Path,
    raster_path_map: dict[str, Path | None],
) -> tuple[pd.DataFrame, Any]:
    perimeter_path = data_root / FINAL_PERIMETER_REL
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


def format_metric(value: float | None, signed: bool = False) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.4f}" if signed else f"{value:.4f}"


def write_summary(path: Path, receipt: dict[str, Any]) -> None:
    lines = [
        "# Perimeter-Blind Ablation",
        "",
        "This result reframes the frozen Camp Fire benchmark as a hindcast conditional "
        "on the final fire perimeter. It does not invalidate the hindcast receipt.",
        "",
        "| Leg | Overall AUC | Edge AUC | Overall Delta | Edge Delta | Edge n |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in receipt["delta_table"]:
        lines.append(
            "| {leg} | {overall_auc} | {edge_auc} | {overall_delta} | {edge_delta} | "
            "{edge_n} |".format(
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
            "The final perimeter is used only for the hindcast reference and the "
            "benchmark edge-zone evaluation subset.",
            "",
            f"Data root used for this run: `{receipt['data_root']}`.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_receipt(args: argparse.Namespace) -> dict[str, Any]:
    data_root = args.data_root.resolve()
    receipt_path = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    summary_path = args.summary if args.summary.is_absolute() else PROJECT_ROOT / args.summary
    assert_output_not_under_data_root(data_root, [receipt_path, summary_path])
    assert_blind_scoring_source_is_perimeter_free()

    parcels_gdf, _gt_df, labels = load_camp_fire_points(data_root)
    paths = raster_paths(data_root)
    blind_input_paths = [data_root / "raw/camp_fire_full_with_addresses.csv"]
    blind_input_paths.extend(path for path in paths.values() if path is not None)
    assert_no_final_perimeter_in_blind_inputs(data_root, blind_input_paths)

    rasters = load_rasters(paths)
    ignition_only = compute_blind_leg(parcels_gdf, rasters, "ignition_point_only")
    wind_cone = compute_blind_leg(parcels_gdf, rasters, "ignition_wind_cone")

    hindcast, _perimeter = run_hindcast_reference(parcels_gdf, data_root, paths)
    edge_mask = (hindcast["distance_to_edge_m"] >= -1000) & (
        hindcast["distance_to_edge_m"] <= 500
    )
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

    input_paths = blind_input_paths + [data_root / FINAL_PERIMETER_REL]
    return {
        "schema_version": 1,
        "analysis": "perimeter_blind_ablation",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "data_root": str(data_root),
        "interpretation": {
            "headline": (
                "The frozen Camp Fire benchmark is a hindcast conditional on the final "
                "perimeter; the blind legs estimate pre-event geometry performance."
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
            "blind_scoring_input_paths": [
                rel_data_path(data_root, path) for path in blind_input_paths
            ],
            "final_perimeter_path": FINAL_PERIMETER_REL.as_posix(),
            "blind_legs_load_final_perimeter": False,
            "final_perimeter_used_for_edge_eval_and_hindcast_reference": True,
            "forbidden_blind_source_tokens": sorted(FORBIDDEN_BLIND_SOURCE_TOKENS),
        },
        "metrics": metrics,
        "delta_table": build_delta_table(metrics),
        "data_hashes": data_hashes(data_root, input_paths),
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-root",
        type=Path,
        default=DEFAULT_DATA_ROOT,
        help="Read-only benchmark data root. Defaults to DATA_ROOT or ./data.",
    )
    parser.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    parser.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    receipt_path = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    summary_path = args.summary if args.summary.is_absolute() else PROJECT_ROOT / args.summary
    receipt = build_receipt(args)

    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json_dumps(receipt) + "\n", encoding="utf-8")
    write_summary(summary_path, receipt)

    print(json_dumps({"metrics": receipt["metrics"], "delta_table": receipt["delta_table"]}))
    print(f"Receipt written: {receipt_path}")
    print(f"Summary written: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
