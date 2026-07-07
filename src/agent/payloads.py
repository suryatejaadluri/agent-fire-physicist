"""Leak-free per-building payload generation for the R4 product layer."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from shapely.geometry import Point

from src.agent.v12 import code_era, deterministic_v12_prior, structural_vulnerability
from src.config import CAMP_FIRE
from src.data_paths import resolve_data_path
from src.data.fetch_fuel import get_fuel_model_at, load_fuel_raster
from src.data.fetch_terrain import load_dem
from src.data.fetch_vegetation import (
    get_canopy_at,
    get_ndvi_at,
    load_canopy_raster,
    load_ndvi_raster,
    vegetation_dryness_score,
)
from src.engine.ember import ember_probability_zones
from src.engine.neighborhood import compute_neighborhood_features
from src.engine.physics import rothermel_rate_of_spread
from src.engine.reconstructor import (
    classify_fire_zone,
    compute_cascade_potential,
    radiant_heat_chain,
)
from src.engine.terrain import compute_terrain_grid, get_terrain_features_at_point, wind_acceleration_factor
from src.engine.wind import compute_wind_exposure_perimeter
from src.spatial.analysis import load_fire_perimeter
from src.spatial.distance import signed_distance_to_perimeter


FORBIDDEN_FIELD_PATTERNS = (
    "damage",
    "damage_score",
    "is_destroyed",
    "destroyed",
    "destruction",
    "inspect",
    "dins",
    "defense_actions",
    "roof",
    "eaves",
    "vent_screen",
    "siding",
    "window",
    "deck",
    "fence",
    "secondary_fire",
    "vulnerability_score",
    "neighbors_destroyed",
    "any_adjacent_destroyed",
    "actual",
    "ground_truth",
    "label",
)

SAFE_INPUT_COLUMNS = {
    "objectid",
    "scenario_num",
    "scenario",
    "scenario_why",
    "lat",
    "lon",
    "year_built",
    "structure_type",
    "site_address",
    "address",
    "street_number",
    "street_name",
    "street_type",
    "street_suffix",
    "city",
    "state",
    "zip_code",
}

WILDLAND_FUEL_CODES = set(range(101, 110)) | set(range(121, 125)) | set(range(141, 150))


@dataclass
class RasterBundle:
    dem_data: Any = None
    dem_transform: Any = None
    dem_crs: Any = None
    terrain_grids: dict[str, Any] | None = None
    fuel_data: Any = None
    fuel_transform: Any = None
    fuel_crs: Any = None
    fuel_nodata: Any = None
    canopy_data: Any = None
    canopy_transform: Any = None
    canopy_crs: Any = None
    canopy_nodata: Any = None
    ndvi_data: Any = None
    ndvi_transform: Any = None
    ndvi_crs: Any = None
    ndvi_nodata: Any = None


def _finite(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    if isinstance(value, np.generic):
        return _finite(value.item())
    return value


def _round(value: Any, digits: int = 4) -> Any:
    value = _finite(value)
    if isinstance(value, float):
        return round(value, digits)
    return value


def payload_fingerprint(payload: dict[str, Any]) -> str:
    clean = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def load_rasters() -> RasterBundle:
    bundle = RasterBundle()

    dem_path = resolve_data_path("external/dem/paradise_dem_3dep.tif")
    if dem_path.exists():
        bundle.dem_data, bundle.dem_transform, bundle.dem_crs = load_dem(dem_path)
        bundle.terrain_grids = compute_terrain_grid(bundle.dem_data, bundle.dem_transform)

    fuel_path = resolve_data_path("external/landfire/fbfm40.tif")
    if fuel_path.exists():
        bundle.fuel_data, bundle.fuel_transform, bundle.fuel_crs, bundle.fuel_nodata = (
            load_fuel_raster(fuel_path)
        )

    canopy_path = resolve_data_path("external/nlcd/tree_canopy_cover.tif")
    if canopy_path.exists():
        (
            bundle.canopy_data,
            bundle.canopy_transform,
            bundle.canopy_crs,
            bundle.canopy_nodata,
        ) = load_canopy_raster(canopy_path)

    ndvi_path = resolve_data_path("external/ndvi/camp_fire_ndvi_pre.tif")
    if ndvi_path.exists():
        bundle.ndvi_data, bundle.ndvi_transform, bundle.ndvi_crs, bundle.ndvi_nodata = (
            load_ndvi_raster(ndvi_path)
        )

    return bundle


def _read_building_csv(path: Path, limit: int | None = None) -> pd.DataFrame:
    df = pd.read_csv(path)
    if limit is not None:
        df = df.head(limit)
    if "lat" not in df.columns or "lon" not in df.columns:
        raise ValueError(f"{path} must contain lat and lon columns")
    return df.reset_index(drop=True)


def _address(row: pd.Series) -> str | None:
    direct = row.get("site_address") or row.get("address")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    parts = [
        row.get("street_number"),
        row.get("street_name"),
        row.get("street_type"),
        row.get("street_suffix"),
        row.get("city"),
        row.get("state"),
    ]
    text = " ".join(str(p).strip() for p in parts if pd.notna(p) and str(p).strip())
    return text or None


def _load_geometry_context(targets: pd.DataFrame) -> tuple[gpd.GeoDataFrame, list[int]]:
    ms_path = resolve_data_path("external/microsoft_buildings/camp_fire_buildings.geojson")
    if ms_path.exists():
        buildings = gpd.read_file(ms_path)[["geometry"]].copy()
        buildings = buildings.set_crs("EPSG:4326", allow_override=True)
    else:
        buildings = gpd.GeoDataFrame({"geometry": []}, crs="EPSG:4326")

    target_gdf = gpd.GeoDataFrame(
        {"_target_index": list(range(len(targets)))},
        geometry=[Point(float(row.lon), float(row.lat)) for row in targets.itertuples()],
        crs="EPSG:4326",
    )
    combined = pd.concat([buildings, target_gdf], ignore_index=True)
    combined = gpd.GeoDataFrame(combined, geometry="geometry", crs="EPSG:4326")
    target_indices = list(range(len(buildings), len(buildings) + len(targets)))
    return combined, target_indices


def _load_nsi_index() -> tuple[pd.DataFrame | None, cKDTree | None]:
    nsi_path = resolve_data_path("external/nsi/camp_fire_nsi.csv")
    if not nsi_path.exists():
        return None, None
    nsi = pd.read_csv(nsi_path)
    if "longitude" not in nsi.columns or "latitude" not in nsi.columns:
        return None, None
    coords = nsi[["longitude", "latitude"]].astype(float).to_numpy()
    return nsi, cKDTree(coords)


def _nsi_for_point(lat: float, lon: float, nsi: pd.DataFrame | None, tree: cKDTree | None) -> dict:
    if nsi is None or tree is None:
        return {"foundation_type_known": False}
    distance_deg, idx = tree.query([lon, lat], k=1)
    # Roughly 0.00045 degrees is 50 m at Camp Fire latitude.
    if not np.isfinite(distance_deg) or distance_deg > 0.00045:
        return {"foundation_type_known": False, "match_distance_m": None}
    row = nsi.iloc[int(idx)]
    found_type = _finite(row.get("found_type"))
    return {
        "foundation_type": str(found_type) if found_type is not None else None,
        "foundation_type_known": found_type is not None,
        "match_distance_m": round(float(distance_deg) * 111_000.0, 1),
        "num_stories": _finite(row.get("num_story")),
        "sqft": _finite(row.get("sqft")),
        "source": "NSI",
    }


def _terrain(lat: float, lon: float, rasters: RasterBundle) -> dict:
    if rasters.terrain_grids is None:
        return {
            "slope_degrees": 0.0,
            "aspect_degrees": 0.0,
            "terrain_class": "open_flat",
            "wind_acceleration_factor": 1.0,
            "data_source": "fallback",
        }
    tf = get_terrain_features_at_point(
        lat, lon, rasters.terrain_grids, rasters.dem_transform, rasters.dem_crs
    )
    slope = 0.0 if pd.isna(tf.get("slope")) else float(tf.get("slope"))
    aspect = 0.0 if pd.isna(tf.get("aspect")) else float(tf.get("aspect"))
    terrain_class = 4 if pd.isna(tf.get("terrain_class")) else int(tf.get("terrain_class"))
    wind_mult = wind_acceleration_factor(
        terrain_class, CAMP_FIRE["wind_direction_deg"], aspect
    )
    return {
        "slope_degrees": round(slope, 2),
        "aspect_degrees": round(aspect, 2),
        "terrain_class": tf.get("terrain_class_name") or "open_flat",
        "wind_acceleration_factor": round(wind_mult, 3),
        "data_source": "DEM",
    }


def _vegetation(lat: float, lon: float, dist: float, wind_exp: float, terrain: dict, rasters: RasterBundle) -> dict:
    fuel_model = 9
    raw_fuel_model = 9
    if rasters.fuel_data is not None:
        raw_fuel_model = get_fuel_model_at(
            lat,
            lon,
            rasters.fuel_data,
            rasters.fuel_transform,
            rasters.fuel_crs,
            rasters.fuel_nodata,
        )
        fuel_model = 9 if raw_fuel_model in {91, 92, 93, 98, 99} else raw_fuel_model

    canopy = 30.0
    if rasters.canopy_data is not None:
        canopy = get_canopy_at(
            lat,
            lon,
            rasters.canopy_data,
            rasters.canopy_transform,
            rasters.canopy_crs,
            rasters.canopy_nodata,
        )

    ndvi = 0.3
    if rasters.ndvi_data is not None:
        ndvi = get_ndvi_at(
            lat,
            lon,
            rasters.ndvi_data,
            rasters.ndvi_transform,
            rasters.ndvi_crs,
            rasters.ndvi_nodata,
        )

    effective_wind = CAMP_FIRE["wind_speed_kmh"] * float(terrain["wind_acceleration_factor"])
    spread = rothermel_rate_of_spread(fuel_model, effective_wind, float(terrain["slope_degrees"]))
    # Shared radiant-heat chain -- the same code the scoring lanes run, with the
    # M2 monotone stand-off (engulfed buildings at the 1 m floor, not a fixed
    # 10 m). The agent payload cannot drift from the engine's heat physics.
    heat = radiant_heat_chain(fuel_model, spread, dist)
    ember = ember_probability_zones(dist, CAMP_FIRE["wind_speed_kmh"], wind_exp > 0.3)
    return {
        "fuel_model": int(fuel_model),
        "raw_fuel_model": int(raw_fuel_model),
        "is_wildland_fuel": int(raw_fuel_model) in WILDLAND_FUEL_CODES,
        "spread_rate_m_per_min": round(spread, 4),
        "fireline_intensity_kw_m": round(heat["fireline_intensity_kw_m"], 4),
        "flame_length_m": round(heat["flame_length_m"], 4),
        "estimated_heat_flux_kw_m2": round(heat["estimated_heat_flux_kw"], 4),
        "normalized_heat": round(heat["norm_heat"], 4),
        "ember_exposure": round(ember, 4),
        "canopy_cover_pct": round(float(canopy), 2),
        "ndvi": round(float(ndvi), 4),
        "vegetation_dryness": round(vegetation_dryness_score(float(ndvi)), 4),
        "data_sources": ["LANDFIRE", "NLCD", "Sentinel-2"],
    }


def _neighborhood(row: pd.Series, neighborhood_df: pd.DataFrame) -> dict:
    n_10 = float(row.get("n_within_10m", 0) or 0)
    n_30 = float(row.get("n_within_30m", 0) or 0)
    n_100 = float(row.get("n_within_100m", 0) or 0)
    mean_5 = float(row.get("mean_dist_5nn", 999) or 999)
    density = float(row.get("cluster_density", 0) or 0)
    spacing = float(row.get("building_spacing_score", 0) or 0)
    for name, value in {
        "n_10": n_10,
        "n_30": n_30,
        "n_100": n_100,
        "mean_5": mean_5,
        "density": density,
        "spacing": spacing,
    }.items():
        if math.isnan(value):
            locals()[name] = 0.0
    return {
        "neighbors_within_10m": int(0 if math.isnan(n_10) else n_10),
        "neighbors_within_30m": int(0 if math.isnan(n_30) else n_30),
        "neighbors_within_100m": int(0 if math.isnan(n_100) else n_100),
        "mean_distance_5_nearest_m": round(999.0 if math.isnan(mean_5) else mean_5, 2),
        "cluster_density_per_hectare": round(0.0 if math.isnan(density) else density, 4),
        "building_spacing_score": round(0.0 if math.isnan(spacing) else spacing, 4),
        "cascade_potential": round(
            compute_cascade_potential(
                0.0 if math.isnan(n_10) else n_10,
                0.0 if math.isnan(n_30) else n_30,
                0.0 if math.isnan(spacing) else spacing,
            ),
            4,
        ),
        "data_source": "Microsoft building geometry",
    }


def build_payloads(buildings_path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    """Build leak-free payloads from a validation CSV."""
    buildings = _read_building_csv(buildings_path, limit=limit)
    rasters = load_rasters()
    perimeter = load_fire_perimeter(resolve_data_path("processed/camp_fire_final.geojson"))
    combined_gdf, target_indices = _load_geometry_context(buildings)
    neighborhood_df = compute_neighborhood_features(combined_gdf, fire_perimeter_geom=None)
    nsi, nsi_tree = _load_nsi_index()

    payloads = []
    for building_idx, row in buildings.iterrows():
        lat = float(row["lat"])
        lon = float(row["lon"])
        dist = signed_distance_to_perimeter(lon, lat, perimeter)
        wind_exp = compute_wind_exposure_perimeter(
            lon, lat, perimeter, CAMP_FIRE["wind_direction_deg"]
        )
        terrain = _terrain(lat, lon, rasters)
        vegetation = _vegetation(lat, lon, dist, wind_exp, terrain, rasters)
        neighborhood = _neighborhood(neighborhood_df.loc[target_indices[building_idx]], neighborhood_df)
        year_built = _finite(row.get("year_built"))
        structure_type = _finite(row.get("structure_type"))
        building_id = str(_finite(row.get("objectid")) or building_idx)
        pre_fire_building = {
            "year_built": year_built,
            "code_era": code_era(year_built),
            "structure_type": structure_type,
            "structural_vulnerability": structural_vulnerability(
                str(structure_type or ""), year_built
            ),
            "nsi": _nsi_for_point(lat, lon, nsi, nsi_tree),
        }
        payload = {
            "building_id": building_id,
            "source_row_index": int(building_idx),
            "location": {
                "latitude": round(lat, 8),
                "longitude": round(lon, 8),
                "address": _address(row),
            },
            "fire_event": {
                "name": CAMP_FIRE["name"],
                "wind_direction_deg": CAMP_FIRE["wind_direction_deg"],
                "wind_speed_kmh": CAMP_FIRE["wind_speed_kmh"],
                "start_date": CAMP_FIRE["start_date"],
            },
            "pre_fire_building": pre_fire_building,
            "tool_outputs": {
                "exposure": {
                    "distance_to_perimeter_m": round(dist, 2),
                    "inside_perimeter": dist < 0,
                    "fire_zone": classify_fire_zone(dist, wind_exp),
                },
                "terrain": terrain,
                "vegetation_fuel": vegetation,
                "wind": {
                    "wind_exposure": round(wind_exp, 4),
                    "is_downwind": wind_exp > 0.3,
                    "wind_direction_deg": CAMP_FIRE["wind_direction_deg"],
                    "wind_speed_kmh": CAMP_FIRE["wind_speed_kmh"],
                },
                "neighborhood_structure": neighborhood,
                "fuel_connectivity": {
                    "fuel_continuity_pct": None,
                    "road_crossings": None,
                    "status": "unknown_not_inferred_from_post_fire_data",
                },
            },
        }
        payload["v12_prior"] = deterministic_v12_prior(payload)
        payload["input_fingerprint"] = payload_fingerprint(payload)
        payloads.append(payload)

    return payloads


def find_forbidden_payload_keys(payload: Any, path: str = "") -> list[str]:
    """Return forbidden key paths found in a nested payload."""
    offenders: list[str] = []
    if isinstance(payload, dict):
        for key, value in payload.items():
            lowered = str(key).lower()
            if any(pattern in lowered for pattern in FORBIDDEN_FIELD_PATTERNS):
                offenders.append(f"{path}.{key}" if path else str(key))
            offenders.extend(find_forbidden_payload_keys(value, f"{path}.{key}" if path else str(key)))
    elif isinstance(payload, list):
        for idx, value in enumerate(payload):
            offenders.extend(find_forbidden_payload_keys(value, f"{path}[{idx}]"))
    return offenders
