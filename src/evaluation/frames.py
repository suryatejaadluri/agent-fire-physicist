"""Frozen eval-set construction — the buildings every result-claiming audit grades on.

Moved verbatim from scripts/validate_reconstruction.py (Camp Fire loaders),
scripts/validate_la_fires.py (LA 2025 point/raster loaders and the leakage
guard) and the model-validation-receipts audit (the per-fire FRAME_BUILDERS),
per ADR-001 decision 4: anything two experiments need is spine. The scripts
keep their public paths and re-export these names.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Callable

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import Point

from src.config import CAMP_FIRE, VEGETATION_PATHS
from src.data_paths import resolve_data_path
from src.engine.reconstructor import reconstruct_fire_exposure
from src.evaluation.fires import FIRES, LA_ROOT, POST_FIRE_FIELD_TOKENS
from src.evaluation.stats import distance_baseline
from src.spatial.analysis import load_fire_perimeter
from src.validation.ground_truth import load_ground_truth

PROJECT_ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------------------
# Camp Fire frozen benchmark loaders (from scripts/validate_reconstruction.py)
# ---------------------------------------------------------------------------


def _resolve_raster_path(rel_path: str) -> Path:
    """Resolve a data-relative raster path event-pack-first, legacy fallback."""
    p = Path(rel_path)
    if p.is_absolute():
        return p if p.exists() else None
    resolved = resolve_data_path(rel_path)
    return resolved if resolved.exists() else None


def _ensure_rasters_downloaded():
    """Download any missing rasters before running reconstruction."""
    raise RuntimeError(
        "March-era raster downloader helpers were never committed and are lost. "
        "Use scripts/acquire/ to prepare derived candidates; the benchmark gate "
        "uses manifest-locked local rasters with download=False."
    )


def _get_raster_paths(download=False):
    """Return dict of available raster paths, optionally downloading missing ones."""
    if download:
        _ensure_rasters_downloaded()

    dem_path = resolve_data_path("external/dem/paradise_dem_3dep.tif")
    fuel_path = _resolve_raster_path(VEGETATION_PATHS["fbfm40"])
    canopy_path = _resolve_raster_path(VEGETATION_PATHS["canopy_cover"])
    ndvi_path = _resolve_raster_path(VEGETATION_PATHS["ndvi"])

    paths = {
        "dem": dem_path if dem_path.exists() else None,
        "fuel": fuel_path,
        "canopy": canopy_path,
        "ndvi": ndvi_path,
    }

    available = [k for k, v in paths.items() if v is not None]
    missing = [k for k, v in paths.items() if v is None]
    print(f"Rasters available: {available}")
    if missing:
        print(f"Rasters missing (will use fallbacks): {missing}")

    return paths


def load_data():
    """Load ground truth and fire perimeter, return (parcels_gdf, labels, fire_perimeter)."""
    gt_path = resolve_data_path("raw/camp_fire_full_with_addresses.csv")
    perimeter_path = resolve_data_path("processed/camp_fire_final.geojson")

    if not gt_path.exists():
        print(f"ERROR: Ground truth file not found: {gt_path}")
        sys.exit(1)
    if not perimeter_path.exists():
        print(f"ERROR: Fire perimeter not found: {perimeter_path}")
        sys.exit(1)

    print("Loading ground truth...")
    gt_df = load_ground_truth(gt_path)

    print("Loading fire perimeter...")
    fire_perimeter = load_fire_perimeter(perimeter_path)

    # Convert GT to GeoDataFrame
    geometry = [Point(lon, lat) for lon, lat in zip(gt_df["lon"], gt_df["lat"])]
    parcels_gdf = gpd.GeoDataFrame(gt_df, geometry=geometry, crs="EPSG:4326")

    print(f"Parcels GeoDataFrame: {len(parcels_gdf)} rows")
    return parcels_gdf, gt_df, fire_perimeter


def run_reconstruction(parcels_gdf, fire_perimeter, raster_paths):
    """Run full reconstruction (Config D) and return result DataFrame."""
    print("\nRunning full reconstruction (Config D — all vegetation layers)...")
    result_df = reconstruct_fire_exposure(
        parcels_gdf=parcels_gdf,
        fire_perimeter=fire_perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=raster_paths["dem"],
        fuel_path=raster_paths["fuel"],
        canopy_path=raster_paths["canopy"],
        ndvi_path=raster_paths["ndvi"],
        mode="reconstruction",
    )
    return result_df


# ---------------------------------------------------------------------------
# LA 2025 eval-set loaders (from scripts/validate_la_fires.py)
# ---------------------------------------------------------------------------

SAFE_ENGINE_COLUMNS = {"fire", "source_objectid", "lon", "lat", "geometry"}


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


# ---------------------------------------------------------------------------
# Cross-fire eval-set frame builders (from the model-validation-receipts audit)
# -- match the frozen benchmark exactly
# ---------------------------------------------------------------------------


def _frame_from_arrays(
    lon: np.ndarray,
    lat: np.ndarray,
    labels: np.ndarray,
    engine: np.ndarray,
    dist: np.ndarray,
    dist_score: np.ndarray,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lon": np.asarray(lon, dtype=float),
            "lat": np.asarray(lat, dtype=float),
            "is_destroyed": np.asarray(labels, dtype=float),
            "engine": np.asarray(engine, dtype=float),
            "distance_to_edge_m": np.asarray(dist, dtype=float),
            "distance_only": np.asarray(dist_score, dtype=float),
        }
    )


def build_camp_frame() -> pd.DataFrame:
    """Frozen Camp Fire eval set: full DINS working set, Config D engine."""
    parcels_gdf, gt_df, fire_perimeter = load_data()
    rasters = _get_raster_paths()
    result_df = run_reconstruction(parcels_gdf, fire_perimeter, rasters)
    labels = gt_df["is_destroyed"].to_numpy(dtype=float)
    return _frame_from_arrays(
        lon=gt_df["lon"].to_numpy(dtype=float),
        lat=gt_df["lat"].to_numpy(dtype=float),
        labels=labels,
        engine=result_df["intensity_score"].to_numpy(dtype=float),
        dist=result_df["distance_to_edge_m"].to_numpy(dtype=float),
        dist_score=distance_baseline(result_df),
    )


def build_la_frame(fire_key: str) -> pd.DataFrame:
    """Frozen LA 2025 eval set for one fire, Config D engine, blind wind."""
    fire = FIRES[fire_key]
    points_path = LA_ROOT / fire_key / f"{fire_key}_dins_points.csv"
    perimeter_path = LA_ROOT / fire_key / f"{fire_key}_frap_perimeter.geojson"
    parcels, labels, _ = load_points(points_path, fire_key)
    perimeter = load_fire_perimeter(
        perimeter_path, expected_bounds=fire.bbox, expected_name=f"{fire.name} Fire"
    )
    rasters, _ = raster_paths(LA_ROOT, fire_key)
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
    return _frame_from_arrays(
        lon=parcels["lon"].to_numpy(dtype=float),
        lat=parcels["lat"].to_numpy(dtype=float),
        labels=np.asarray(labels, dtype=float),
        engine=result_df["intensity_score"].to_numpy(dtype=float),
        dist=result_df["distance_to_edge_m"].to_numpy(dtype=float),
        dist_score=distance_baseline(result_df),
    )


FRAME_BUILDERS: dict[str, Callable[[], pd.DataFrame]] = {
    "camp": build_camp_frame,
    "palisades": lambda: build_la_frame("palisades"),
    "eaton": lambda: build_la_frame("eaton"),
}
ALL_FIRES = ["camp", "palisades", "eaton"]


def point_extent(fire_key: str, buffer_deg: float = 0.02) -> tuple[float, float, float, float]:
    """Bounding box (wgs84) of the fire's eval-set points, plus a buffer."""
    if fire_key == "camp":
        gt = load_ground_truth()
        lon, lat = gt["lon"].to_numpy(), gt["lat"].to_numpy()
    else:
        fire = FIRES[fire_key]
        df = pd.read_csv(LA_ROOT / fire_key / f"{fire_key}_dins_points.csv")
        min_lon, min_lat, max_lon, max_lat = fire.bbox
        keep = (
            df["lon"].between(min_lon, max_lon)
            & df["lat"].between(min_lat, max_lat)
            & df["is_destroyed"].notna()
        )
        df = df.loc[keep]
        lon, lat = df["lon"].to_numpy(), df["lat"].to_numpy()
    return (
        float(lon.min()) - buffer_deg,
        float(lat.min()) - buffer_deg,
        float(lon.max()) + buffer_deg,
        float(lat.max()) + buffer_deg,
    )
