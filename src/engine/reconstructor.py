"""
Core fire exposure engine -- two explicit lanes.

`reconstruct_fire_exposure` scores fire-intensity exposure per building in one of
two modes, and the mode is never implicit:

  - mode="forecast" (DEFAULT): the product lane. Scores from an ignition point,
    the event wind, and pre-event landscape/structure layers only. It REFUSES a
    final fire perimeter -- passing one raises -- so it is structurally
    impossible to condition on where the fire actually burned. It delegates to
    `src.engine.forecast.score_forecast_exposure` (the same code the
    perimeter-blind ablation measures). Camp Fire: AUC 0.6708 / 0.7424 edge.

  - mode="reconstruction": the HINDCAST lane. Requires the observed final fire
    perimeter and conditions on it, so its output is an after-the-fact estimate
    given where the fire burned, useful for post-event analysis -- never a
    forecast. Camp Fire: AUC 0.7104 / 0.8141 edge.

Neither lane trains on destruction labels or reads post-fire damage/inspection
fields. All DEFAULT capability claims quote the forecast numbers; reconstruction
numbers always carry the hindcast label.

Physics basis:
  - Byram's fireline intensity (I = H * w * R)
  - Rothermel spread rate
  - Stefan-Boltzmann radiant heat
  - Zone-based ember transport
  - Cascade potential from pre-event structure spacing
"""

import math
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd

from src.config import (
    HEAT_OF_COMBUSTION,
    FUEL_LOADS_KG_M2,
    FUEL_MODELS,
    HEAT_THRESHOLDS,
)
from src.spatial.distance import signed_distance_to_perimeter
from src.engine.physics import (
    rothermel_rate_of_spread,
    stefan_boltzmann_heat_flux,
)
from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones
from src.engine.intensity import (
    adjust_ember_for_canopy,
    reconstruction_intensity_score,
)
from src.engine.terrain import (
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
)
from src.engine.neighborhood import compute_neighborhood_features
from src.data.fetch_fuel import load_fuel_raster, get_fuel_model_at
from src.data.fetch_vegetation import (
    load_canopy_raster,
    get_canopy_at,
    load_ndvi_raster,
    get_ndvi_at,
    vegetation_dryness_score,
)
from src.data.fetch_terrain import load_dem

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Fire zone classification
# ---------------------------------------------------------------------------

FIRE_ZONES = {
    1: "DIRECT_FLAME",
    2: "EMBER_ASSAULT",
    3: "RADIANT_HEAT",
    4: "LONG_RANGE_SPOTTING",
    5: "MINIMAL_EXPOSURE",
}


def classify_fire_zone(
    distance_to_edge_m: float,
    wind_exposure: float,
) -> int:
    """
    Classify a building into a fire zone based on signed distance and wind.

    Args:
        distance_to_edge_m: Signed distance (negative = inside perimeter).
        wind_exposure: 0-1 score (1 = directly downwind).

    Returns:
        Zone integer 1-5.
    """
    is_downwind = wind_exposure > 0.3

    if distance_to_edge_m < 0:
        return 1  # Inside perimeter -- direct flame

    if distance_to_edge_m <= 500 and is_downwind:
        return 2  # Ember assault zone

    if distance_to_edge_m <= 100:
        return 3  # Radiant heat zone (any direction)

    if distance_to_edge_m <= 6000 and is_downwind:
        return 4  # Long-range spotting

    return 5  # Minimal exposure


# ---------------------------------------------------------------------------
# Byram's fireline intensity
# ---------------------------------------------------------------------------

def byram_fireline_intensity(
    fuel_model: int,
    spread_rate_m_min: float,
) -> float:
    """
    Byram's fireline intensity: I = H * w * R

    Args:
        fuel_model: Anderson 13 fuel model code.
        spread_rate_m_min: Rate of spread in m/min.

    Returns:
        Fireline intensity in kW/m.
    """
    H = HEAT_OF_COMBUSTION  # kJ/kg
    w = FUEL_LOADS_KG_M2.get(fuel_model, 0.34)  # kg/m^2
    R = spread_rate_m_min / 60.0  # convert m/min to m/s
    return H * w * R  # kW/m


def byram_flame_length(intensity_kw_m: float) -> float:
    """
    Flame length from Byram (1959): L = 0.0775 * I^0.46

    Args:
        intensity_kw_m: Fireline intensity in kW/m.

    Returns:
        Flame length in meters.
    """
    if intensity_kw_m <= 0:
        return 0.0
    return 0.0775 * (intensity_kw_m ** 0.46)


# ---------------------------------------------------------------------------
# Cascade potential (pre-event only)
# ---------------------------------------------------------------------------

def compute_cascade_potential(
    n_within_10m: float,
    n_within_30m: float,
    building_spacing_score: float,
) -> float:
    """
    Estimate cascade ignition potential from pre-event structure spacing.

    For each building, we estimate what fraction of its nearby neighbors
    could ignite it via radiant heat from a fully-involved structure fire.

    Uses Stefan-Boltzmann heat flux with assumptions:
      - Neighbor structure fire: T=1200K, flame_height=8m
      - Ignition threshold: 12.5 kW/m^2

    Since we already have n_within_10m and n_within_30m from the
    neighborhood module, we use those counts plus spacing score.

    Buildings within 10m almost certainly exceed the 12.5 kW/m^2 threshold
    (heat flux at 10m from 1200K, 8m flame ~ 43.5 kW/m^2).
    Buildings at 30m get ~ 4.8 kW/m^2 (below threshold).

    So cascade_potential = n_within_10m / max(n_within_30m, 1)
    weighted by the building_spacing_score.

    Args:
        n_within_10m: Count of neighbors within 10m.
        n_within_30m: Count of neighbors within 30m.
        building_spacing_score: 0-1 from neighborhood module.

    Returns:
        Cascade potential 0-1.
    """
    if np.isnan(n_within_30m) or n_within_30m == 0:
        return 0.0

    # Fraction of near neighbors that can ignite via radiant heat
    ignitable_fraction = n_within_10m / max(n_within_30m, 1)

    # Weight by spacing score (tighter spacing = higher cascade)
    cascade = ignitable_fraction * 0.6 + building_spacing_score * 0.4

    return float(min(1.0, max(0.0, cascade)))


# ---------------------------------------------------------------------------
# Main reconstruction engine
# ---------------------------------------------------------------------------

def reconstruct_fire_exposure(
    parcels_gdf: gpd.GeoDataFrame,
    fire_perimeter=None,
    wind_dir_deg: float = None,
    wind_speed_kmh: float = None,
    dem_path: Path = None,
    fuel_path: Path = None,
    canopy_path: Path = None,
    ndvi_path: Path = None,
    *,
    mode: str = "forecast",
    ignition_point: tuple[float, float] = None,
) -> pd.DataFrame:
    """
    Score fire-intensity exposure per building in an explicit mode.

    mode="forecast" (DEFAULT): the product lane. Refuses ``fire_perimeter`` and
    scores from ``ignition_point`` + event wind + pre-event layers only, by
    delegating to ``src.engine.forecast.score_forecast_exposure``. This is the
    canonical forecast path; it cannot condition on where the fire burned.

    mode="reconstruction": the hindcast lane. Requires the observed final
    ``fire_perimeter`` and conditions on it. For post-event analysis only; its
    numbers must always carry the hindcast label.

    Args:
        parcels_gdf: GeoDataFrame with building/parcel locations (EPSG:4326 geometry).
        fire_perimeter: Observed final fire perimeter geometry. Required for
            mode="reconstruction"; must be None for mode="forecast".
        wind_dir_deg: Wind direction during fire (meteorological, degrees).
        wind_speed_kmh: Wind speed during fire (km/h).
        dem_path: Optional path to DEM GeoTIFF.
        fuel_path: Optional path to fuel model raster.
        canopy_path: Optional path to canopy cover raster.
        ndvi_path: Optional path to NDVI raster.
        mode: "forecast" (default) or "reconstruction". No silent third path.
        ignition_point: (lon, lat) ignition location. Required for
            mode="forecast".

    Returns:
        DataFrame indexed like parcels_gdf with fire exposure columns.

    Raises:
        ValueError: for an unknown mode, a perimeter passed to forecast mode, a
            perimeter missing in reconstruction mode, or a missing ignition point
            in forecast mode.
    """
    if mode == "forecast":
        if fire_perimeter is not None:
            raise ValueError(
                "mode='forecast' refuses a fire_perimeter: the forecast lane must "
                "not condition on the observed perimeter. Use mode='reconstruction' "
                "for the hindcast lane."
            )
        if ignition_point is None:
            raise ValueError("mode='forecast' requires ignition_point=(lon, lat)")
        if wind_dir_deg is None or wind_speed_kmh is None:
            raise ValueError("mode='forecast' requires wind_dir_deg and wind_speed_kmh")
        # Lazy import avoids an import cycle: forecast imports physics helpers
        # defined in this module.
        from src.engine.forecast import load_rasters_from_paths, score_forecast_exposure

        rasters = load_rasters_from_paths(
            dem_path=dem_path,
            fuel_path=fuel_path,
            canopy_path=canopy_path,
            ndvi_path=ndvi_path,
        )
        logger.info("Forecasting fire exposure for %d parcels (perimeter-blind)", len(parcels_gdf))
        return score_forecast_exposure(
            parcels_gdf,
            rasters,
            ignition_point=ignition_point,
            wind_dir_deg=wind_dir_deg,
            wind_speed_kmh=wind_speed_kmh,
            use_wind_cone=False,
        )

    if mode != "reconstruction":
        raise ValueError(f"unknown mode {mode!r}; expected 'forecast' or 'reconstruction'")

    if fire_perimeter is None:
        raise ValueError("mode='reconstruction' requires the observed final fire_perimeter")

    n_parcels = len(parcels_gdf)
    logger.info(f"Reconstructing fire exposure for {n_parcels} parcels")

    # ------------------------------------------------------------------
    # Load optional raster data with graceful fallbacks
    # ------------------------------------------------------------------
    dem_data, dem_transform, dem_crs, terrain_grids = None, None, None, None
    if dem_path is not None:
        try:
            dem_data, dem_transform, dem_crs = load_dem(dem_path)
            terrain_grids = compute_terrain_grid(dem_data, dem_transform)
            logger.info("DEM and terrain grids loaded (CRS: %s)", dem_crs)
        except Exception as e:
            logger.warning(f"Could not load DEM: {e}. Using flat terrain fallback.")

    fuel_data, fuel_transform, fuel_crs, fuel_nodata = None, None, None, None
    if fuel_path is not None:
        try:
            fuel_data, fuel_transform, fuel_crs, fuel_nodata = load_fuel_raster(fuel_path)
            logger.info("Fuel model raster loaded (CRS: %s)", fuel_crs)
        except Exception as e:
            logger.warning(f"Could not load fuel raster: {e}. Using default fuel model 9.")

    canopy_data, canopy_transform, canopy_crs, canopy_nodata = None, None, None, None
    if canopy_path is not None:
        try:
            canopy_data, canopy_transform, canopy_crs, canopy_nodata = load_canopy_raster(
                canopy_path
            )
            logger.info("Canopy cover raster loaded (CRS: %s)", canopy_crs)
        except Exception as e:
            logger.warning(f"Could not load canopy raster: {e}. Using default 30%.")

    ndvi_data, ndvi_transform, ndvi_crs, ndvi_nodata = None, None, None, None
    if ndvi_path is not None:
        try:
            ndvi_data, ndvi_transform, ndvi_crs, ndvi_nodata = load_ndvi_raster(ndvi_path)
            logger.info("NDVI raster loaded (CRS: %s)", ndvi_crs)
        except Exception as e:
            logger.warning(f"Could not load NDVI raster: {e}. Using default 0.3.")

    # ------------------------------------------------------------------
    # Compute neighborhood features (pre-event, structure spacing)
    # ------------------------------------------------------------------
    logger.info("Computing neighborhood features...")
    neighborhood_df = compute_neighborhood_features(
        parcels_gdf, fire_perimeter_geom=fire_perimeter
    )

    # ------------------------------------------------------------------
    # Per-parcel feature computation
    # ------------------------------------------------------------------
    results = []

    for idx in parcels_gdf.index:
        geom = parcels_gdf.loc[idx, "geometry"]
        centroid = geom.centroid
        lon, lat = centroid.x, centroid.y

        # --- Distance to perimeter edge ---
        dist_to_edge = signed_distance_to_perimeter(lon, lat, fire_perimeter)

        # --- Wind exposure (perimeter-relative) ---
        wind_exp = compute_wind_exposure_perimeter(
            lon, lat, fire_perimeter, wind_dir_deg
        )

        # --- Fire zone ---
        fire_zone = classify_fire_zone(dist_to_edge, wind_exp)

        # --- Terrain features ---
        slope_deg = 0.0
        aspect_deg = 0.0
        terrain_class = 4  # open_flat default
        terrain_wind_mult = 1.0

        if terrain_grids is not None and dem_transform is not None:
            tf = get_terrain_features_at_point(
                lat, lon, terrain_grids, dem_transform, dem_crs
            )
            if not np.isnan(tf.get("slope", np.nan)):
                slope_deg = tf["slope"]
                aspect_deg = tf["aspect"]
                terrain_class = tf["terrain_class"]
                terrain_wind_mult = wind_acceleration_factor(
                    terrain_class, wind_dir_deg, aspect_deg
                )

        # --- Effective wind speed ---
        effective_wind = wind_speed_kmh * terrain_wind_mult

        # --- Fuel model ---
        fuel_model = 9  # default: hardwood litter (Paradise)
        if fuel_data is not None and fuel_transform is not None:
            fm = get_fuel_model_at(
                lat, lon, fuel_data, fuel_transform, fuel_crs, fuel_nodata
            )
            if fm in FUEL_MODELS:
                fuel_model = fm

        # WUI adjustment: non-burnable/urban fuel models underrepresent
        # actual fire exposure in developed areas where structural fuels
        # (buildings, landscaping) drive fire spread. Use timber litter
        # equivalent for urban parcels.
        NON_BURNABLE = {91, 92, 93, 98, 99}
        raw_fuel_model = fuel_model
        if fuel_model in NON_BURNABLE:
            fuel_model = 9  # Fall back to hardwood litter for intensity calc

        fuel_load = FUEL_LOADS_KG_M2.get(fuel_model, 0.16)

        # --- Rate of spread (Rothermel) ---
        spread_rate = rothermel_rate_of_spread(fuel_model, effective_wind, slope_deg)

        # --- Byram's fireline intensity ---
        fireline_int = byram_fireline_intensity(fuel_model, spread_rate)
        flame_len = byram_flame_length(fireline_int)

        # --- Radiant heat flux at building distance ---
        heat_dist = max(abs(dist_to_edge), 1.0) if dist_to_edge > 0 else 10.0
        heat_flux = stefan_boltzmann_heat_flux(1000.0, heat_dist, flame_len if flame_len > 0 else 10.0)

        # --- Ember exposure (zone-based) ---
        is_downwind = wind_exp > 0.3
        ember_exp = ember_probability_zones(dist_to_edge, wind_speed_kmh, is_downwind)

        # --- Vegetation ---
        canopy_pct = 30.0  # default
        if canopy_data is not None and canopy_transform is not None:
            canopy_pct = get_canopy_at(
                lat, lon, canopy_data, canopy_transform, canopy_crs, canopy_nodata
            )

        ndvi_val = 0.3  # default
        if ndvi_data is not None and ndvi_transform is not None:
            ndvi_val = get_ndvi_at(
                lat, lon, ndvi_data, ndvi_transform, ndvi_crs, ndvi_nodata
            )

        veg_dryness = vegetation_dryness_score(ndvi_val)

        # --- Neighborhood features ---
        n_10m = neighborhood_df.loc[idx, "n_within_10m"] if idx in neighborhood_df.index else 0
        n_30m = neighborhood_df.loc[idx, "n_within_30m"] if idx in neighborhood_df.index else 0
        bss = neighborhood_df.loc[idx, "building_spacing_score"] if idx in neighborhood_df.index else 0.0

        if np.isnan(n_10m):
            n_10m = 0
        if np.isnan(n_30m):
            n_30m = 0
        if np.isnan(bss):
            bss = 0.0

        # --- Cascade potential (pre-event only) ---
        cascade_pot = compute_cascade_potential(n_10m, n_30m, bss)

        # --- Normalizations for scoring ---
        # Fireline intensity: normalize to [0,1] using log scale
        # Reference: 10000 kW/m is extreme (crown fire)
        if fireline_int > 0:
            norm_fireline = min(1.0, math.log1p(fireline_int) / math.log1p(10000))
        else:
            norm_fireline = 0.0

        # Heat flux: normalize against structural failure threshold
        norm_heat = min(1.0, heat_flux / HEAT_THRESHOLDS["structural_failure"])

        # Vegetation-adjusted ember exposure
        ember_adjusted = adjust_ember_for_canopy(ember_exp, canopy_pct)

        # Canopy vulnerability: high canopy = ember interception, crown fire
        # Normalized to 0-1 (0% canopy → 0, 100% canopy → 1)
        canopy_score = canopy_pct / 100.0

        # Distance-based exposure score (strongest single predictor)
        # Use different scaling inside vs outside to maximize discrimination
        if dist_to_edge < 0:
            # Inside: log scale spreads deep-interior vs near-edge
            # 0m→0.50, -10m→0.55, -100m→0.67, -1000m→0.83, -5000m→0.95
            depth = abs(dist_to_edge)
            distance_score = 0.5 + 0.5 * min(1.0, math.log1p(depth) / math.log1p(10000))
        else:
            # Outside: steep exponential decay (half-life 100m)
            # 0m→0.50, 50m→0.30, 100m→0.18, 200m→0.07, 500m→0.003
            distance_score = 0.5 * math.exp(-dist_to_edge / 100.0)

        # --- Intensity score ---
        # Inside perimeter: distance remains primary, with explicit wind and
        # ember assault terms for wind-driven conflagration physics.
        # Outside perimeter: distance decay primary, canopy/ember differentiate
        # downwind vs upwind parcels at same distance.
        intensity_score = reconstruction_intensity_score(
            distance_to_edge_m=dist_to_edge,
            distance_score=distance_score,
            canopy_score=canopy_score,
            cascade_potential=cascade_pot,
            norm_fireline=norm_fireline,
            norm_heat=norm_heat,
            ember_adjusted=ember_adjusted,
            wind_exposure=wind_exp,
        )

        results.append({
            "distance_to_edge_m": dist_to_edge,
            "distance_score": distance_score,
            "fire_zone": fire_zone,
            "estimated_heat_flux_kw": heat_flux,
            "ember_exposure": ember_exp,
            "wind_exposure": wind_exp,
            "terrain_wind_multiplier": terrain_wind_mult,
            "effective_wind_speed": effective_wind,
            "spread_rate_m_min": spread_rate,
            "fireline_intensity_kw_m": fireline_int,
            "flame_length_m": flame_len,
            "fuel_model": fuel_model,
            "raw_fuel_model": raw_fuel_model,
            "fuel_load_kg_m2": fuel_load,
            "canopy_cover_pct": canopy_pct,
            "ndvi": ndvi_val,
            "vegetation_dryness": veg_dryness,
            "n_within_30m": n_30m,
            "building_spacing_score": bss,
            "cascade_potential": cascade_pot,
            "intensity_score": intensity_score,
        })

    result_df = pd.DataFrame(results, index=parcels_gdf.index)
    logger.info(
        f"Reconstruction complete. Score range: "
        f"[{result_df['intensity_score'].min():.3f}, {result_df['intensity_score'].max():.3f}]"
    )
    return result_df
