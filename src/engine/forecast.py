"""
Forecast (perimeter-blind) fire-exposure scoring.

This is the DEFAULT product lane. It scores each building from data knowable
before or during the fire only: an ignition point, the event wind, and pre-event
landscape/structure layers. It never reads the final fire perimeter, so it
cannot condition on where the fire actually burned.

It is the single canonical forecast path: `reconstruct_fire_exposure(mode=
"forecast", ...)` and the perimeter-blind ablation (`scripts/ablation_perimeter_
blind.py`, leg A "ignition_point_only") both call `score_forecast_exposure` here,
so the product API and the measured forecast receipt cannot drift apart. On the
2018 Camp Fire the ignition-only forecast scores AUC 0.6708 overall / 0.7424 edge
(receipt: `forecast_receipt.json`), versus the 0.7104 / 0.8141 the
perimeter-conditioned hindcast produces (`reconstruction_receipt.json`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd

from src.config import (
    CAMP_FIRE,
    FUEL_LOADS_KG_M2,
    FUEL_MODELS,
    HEAT_OF_COMBUSTION,
    HEAT_THRESHOLDS,
)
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
from src.engine.intensity import adjust_ember_for_canopy, reconstruction_intensity_score
from src.engine.neighborhood import compute_neighborhood_features
from src.engine.physics import rothermel_rate_of_spread, stefan_boltzmann_heat_flux
from src.engine.reconstructor import (
    byram_flame_length,
    classify_fire_zone,
    compute_cascade_potential,
)
from src.engine.terrain import (
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
)
from src.spatial.distance import DEGREES_TO_METERS, distance_from_origin

# Camp Fire origin-decay length and wind-cone geometry. These are the canonical
# perimeter-blind defaults; callers scoring another fire pass their own.
ORIGIN_DECAY_M = float(CAMP_FIRE["max_spotting_distance_km"]) * 1000.0
WIND_CONE_HALF_ANGLE_DEG = 45.0
NON_BURNABLE = {91, 92, 93, 98, 99}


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
        canopy_data, canopy_transform, canopy_crs, canopy_nodata = load_canopy_raster(paths["canopy"])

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


def load_rasters_from_paths(
    dem_path: Path | None = None,
    fuel_path: Path | None = None,
    canopy_path: Path | None = None,
    ndvi_path: Path | None = None,
) -> RasterBundle:
    """Convenience wrapper: build a RasterBundle from individual raster paths."""
    return load_rasters(
        {"dem": dem_path, "fuel": fuel_path, "canopy": canopy_path, "ndvi": ndvi_path}
    )


def _bearing_from_origin(lon: float, lat: float, origin: tuple[float, float]) -> float:
    origin_lon, origin_lat = origin
    dx = (lon - origin_lon) * DEGREES_TO_METERS * math.cos(math.radians(lat))
    dy = (lat - origin_lat) * DEGREES_TO_METERS
    return math.degrees(math.atan2(dx, dy)) % 360


def angular_difference(a: float, b: float) -> float:
    diff = abs(a - b)
    return 360.0 - diff if diff > 180.0 else diff


def _wind_cone_exposure(
    lon: float,
    lat: float,
    origin: tuple[float, float],
    wind_dir_deg: float,
    half_angle: float,
) -> float:
    wind_push_dir = (float(wind_dir_deg) + 180.0) % 360.0
    diff = angular_difference(_bearing_from_origin(lon, lat, origin), wind_push_dir)
    return max(0.0, 1.0 - diff / half_angle)


def _origin_decay(distance_m: float, wind_exposure: float, decay_m: float) -> float:
    base = 0.5 * math.exp(-distance_m / decay_m)
    return float(min(1.0, max(0.0, base * (0.25 + 0.75 * wind_exposure if wind_exposure else 1.0))))


def bearing_from_origin(lon: float, lat: float) -> float:
    """Bearing (deg) of (lon, lat) from the Camp Fire origin. Camp Fire convenience."""
    return _bearing_from_origin(lon, lat, CAMP_FIRE["origin"])


def wind_exposure_from_origin(
    lon: float, lat: float, half_angle: float = WIND_CONE_HALF_ANGLE_DEG
) -> float:
    """Wind-cone exposure from the Camp Fire origin/wind. Camp Fire convenience."""
    return _wind_cone_exposure(
        lon, lat, CAMP_FIRE["origin"], float(CAMP_FIRE["wind_direction_deg"]), half_angle
    )


def origin_decay_score(distance_m: float, wind_exposure: float = 0.0) -> float:
    """Origin distance-decay score with the Camp Fire decay length. Convenience."""
    return _origin_decay(distance_m, wind_exposure, ORIGIN_DECAY_M)


def score_forecast_exposure(
    parcels_gdf: gpd.GeoDataFrame,
    rasters: RasterBundle,
    *,
    ignition_point: tuple[float, float],
    wind_dir_deg: float,
    wind_speed_kmh: float,
    use_wind_cone: bool,
    origin_decay_m: float = ORIGIN_DECAY_M,
    wind_cone_half_angle: float = WIND_CONE_HALF_ANGLE_DEG,
) -> pd.DataFrame:
    """Score perimeter-blind fire exposure per parcel from ignition point + wind.

    Geometry comes from the ``ignition_point`` and (optionally) a wind-push cone
    around it -- never the final fire perimeter. When ``use_wind_cone`` is False
    (the canonical forecast, leg A), exposure decays purely with distance from
    ignition; the event wind still enters spread and ember transport. When True
    (leg B), a downwind cone modulates the decay.
    """
    wind_dir_deg = float(wind_dir_deg)
    wind_speed_kmh = float(wind_speed_kmh)
    neighborhood = compute_neighborhood_features(parcels_gdf, fire_perimeter_geom=None)
    rows = []
    for idx in parcels_gdf.index:
        geom = parcels_gdf.loc[idx, "geometry"]
        centroid = geom.centroid
        lon, lat = centroid.x, centroid.y
        origin_distance_m = distance_from_origin(lon, lat, ignition_point)

        if use_wind_cone:
            wind_exp = _wind_cone_exposure(
                lon, lat, ignition_point, wind_dir_deg, wind_cone_half_angle
            )
            is_downwind = wind_exp > 0.0
        else:
            wind_exp = 0.0
            is_downwind = False

        synthetic_distance_m = origin_distance_m
        distance_score = _origin_decay(synthetic_distance_m, wind_exp, origin_decay_m)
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
                    wind_dir_deg,
                    aspect_deg,
                )

        effective_wind = wind_speed_kmh * terrain_wind_mult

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
        fireline_intensity = HEAT_OF_COMBUSTION * FUEL_LOADS_KG_M2.get(fuel_model, 0.16) * (spread_rate / 60.0)
        flame_length = byram_flame_length(fireline_intensity)
        heat_flux = stefan_boltzmann_heat_flux(
            1000.0,
            max(synthetic_distance_m, 1.0),
            flame_length if flame_length > 0 else 10.0,
        )

        ember_exp = ember_probability_zones(synthetic_distance_m, wind_speed_kmh, is_downwind)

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
        spacing = neighborhood.loc[idx, "building_spacing_score"] if idx in neighborhood.index else 0.0
        n_10m = 0 if pd.isna(n_10m) else float(n_10m)
        n_30m = 0 if pd.isna(n_30m) else float(n_30m)
        spacing = 0.0 if pd.isna(spacing) else float(spacing)
        cascade_potential = compute_cascade_potential(n_10m, n_30m, spacing)

        norm_fireline = min(1.0, math.log1p(fireline_intensity) / math.log1p(10000)) if fireline_intensity > 0 else 0.0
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
                "fuel_load_kg_m2": FUEL_LOADS_KG_M2.get(fuel_model, 0.16),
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
