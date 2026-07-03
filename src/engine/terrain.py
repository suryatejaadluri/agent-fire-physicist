"""
Terrain feature extraction for wildfire damage prediction.

Key insight from FBAN domain expertise: "Terrain is NOT slope -- terrain is AIRFLOW."
Slope angle is ~10% of the terrain story. What actually matters:
  - Canyons funneling wind
  - Ridge saddles creating venturi effects
  - Lee-slope turbulence
  - Chimney effects in narrow drainages

This module computes terrain morphology features (TPI, TRI, curvature) from a DEM,
classifies each cell into landform types (canyon, ridge, saddle, etc.), and provides
a wind acceleration factor based on terrain class and wind-aspect alignment.
"""

import math

import numpy as np
from scipy.ndimage import uniform_filter

from src.data.raster_utils import lonlat_to_raster_xy


def compute_terrain_grid(dem_data: np.ndarray, dem_transform, cell_size_m: float = 30.0) -> dict:
    """
    Precompute all terrain feature grids from a DEM array.

    Parameters
    ----------
    dem_data : np.ndarray
        2D elevation array (meters).
    dem_transform : affine.Affine
        Rasterio-style affine transform for the DEM.
    cell_size_m : float
        Approximate ground resolution in meters. Default 30m (1 arcsec ~ 30m).

    Returns
    -------
    dict with keys:
        tpi_fine, tpi_coarse, tri, profile_curvature, slope, aspect,
        terrain_class (int-coded)
    """
    dem = dem_data.astype(np.float64)

    # --- Slope & Aspect (central differences) ---
    # dz/dx and dz/dy in meters
    dzdx = np.gradient(dem, cell_size_m, axis=1)
    dzdy = np.gradient(dem, cell_size_m, axis=0)

    slope_rad = np.arctan(np.sqrt(dzdx**2 + dzdy**2))
    slope_deg = np.degrees(slope_rad)

    # Aspect: 0=N, 90=E, 180=S, 270=W
    aspect_deg = np.degrees(np.arctan2(-dzdx, dzdy)) % 360

    # --- TPI (Topographic Position Index) ---
    # Fine scale: ~100m radius -> window size in pixels
    fine_radius_px = max(3, int(round(100.0 / cell_size_m)))
    fine_win = 2 * fine_radius_px + 1
    mean_fine = uniform_filter(dem, size=fine_win, mode='reflect')
    tpi_fine = dem - mean_fine

    # Coarse scale: ~500m radius
    coarse_radius_px = max(5, int(round(500.0 / cell_size_m)))
    coarse_win = 2 * coarse_radius_px + 1
    mean_coarse = uniform_filter(dem, size=coarse_win, mode='reflect')
    tpi_coarse = dem - mean_coarse

    # --- TRI (Terrain Ruggedness Index) ---
    # Standard deviation of elevation in neighborhood (~150m)
    tri_radius_px = max(3, int(round(150.0 / cell_size_m)))
    tri_win = 2 * tri_radius_px + 1
    mean_sq = uniform_filter(dem**2, size=tri_win, mode='reflect')
    mean_val = uniform_filter(dem, size=tri_win, mode='reflect')
    tri = np.sqrt(np.maximum(mean_sq - mean_val**2, 0))

    # --- Profile Curvature ---
    # Second derivative along the slope direction.
    # Approximate with Laplacian of elevation.
    d2zdx2 = np.gradient(dzdx, cell_size_m, axis=1)
    d2zdy2 = np.gradient(dzdy, cell_size_m, axis=0)
    d2zdxdy = np.gradient(dzdx, cell_size_m, axis=0)

    p = dzdx**2 + dzdy**2
    # Avoid division by zero on flat terrain
    safe_denom = np.where(p > 1e-10, p * np.sqrt(1 + p), 1.0)

    profile_curvature = -(
        d2zdx2 * dzdx**2 + 2 * d2zdxdy * dzdx * dzdy + d2zdy2 * dzdy**2
    ) / safe_denom

    # --- Terrain Classification ---
    terrain_class = classify_terrain(tpi_fine, tpi_coarse, profile_curvature, slope_deg)

    return {
        "tpi_fine": tpi_fine,
        "tpi_coarse": tpi_coarse,
        "tri": tri,
        "profile_curvature": profile_curvature,
        "slope": slope_deg,
        "aspect": aspect_deg,
        "terrain_class": terrain_class,
    }


# Integer codes for terrain classes
TERRAIN_CLASSES = {
    "canyon": 0,
    "valley": 1,
    "saddle": 2,
    "midslope": 3,
    "open_flat": 4,
    "ridge": 5,
}

TERRAIN_CLASS_NAMES = {v: k for k, v in TERRAIN_CLASSES.items()}


def classify_terrain(
    tpi_fine: np.ndarray,
    tpi_coarse: np.ndarray,
    curvature: np.ndarray,
    slope: np.ndarray,
) -> np.ndarray:
    """
    Classify terrain into landform types using TPI at two scales, curvature, and slope.

    Classification logic (adapted from Weiss 2001 landform classification):
      - canyon:    strong negative TPI at BOTH scales (deep, narrow drainage)
      - valley:    negative coarse TPI, near-zero fine TPI (broad low area)
      - saddle:    negative fine TPI + positive coarse TPI (pass between ridges)
      - ridge:     strong positive TPI at both scales
      - open_flat: near-zero TPI at both scales AND low slope
      - midslope:  everything else

    Returns integer-coded array matching TERRAIN_CLASSES.
    """
    # Normalize TPIs by their standard deviation for threshold stability
    tpi_f_std = max(np.std(tpi_fine), 0.1)
    tpi_c_std = max(np.std(tpi_coarse), 0.1)

    tpi_f_norm = tpi_fine / tpi_f_std
    tpi_c_norm = tpi_coarse / tpi_c_std

    result = np.full(tpi_fine.shape, TERRAIN_CLASSES["midslope"], dtype=np.int8)

    # Canyon: deep at both scales (narrow drainage / chimney)
    canyon_mask = (tpi_f_norm < -1.0) & (tpi_c_norm < -0.5)
    result[canyon_mask] = TERRAIN_CLASSES["canyon"]

    # Valley: broad low area (negative coarse, fine near zero)
    valley_mask = (
        (tpi_c_norm < -0.5)
        & (tpi_f_norm >= -1.0)
        & (tpi_f_norm < 0.5)
        & ~canyon_mask
    )
    result[valley_mask] = TERRAIN_CLASSES["valley"]

    # Saddle: fine=low (local depression), coarse=high (between ridges)
    saddle_mask = (tpi_f_norm < -0.5) & (tpi_c_norm > 0.5)
    result[saddle_mask] = TERRAIN_CLASSES["saddle"]

    # Ridge: high at both scales
    ridge_mask = (tpi_f_norm > 1.0) & (tpi_c_norm > 0.5)
    result[ridge_mask] = TERRAIN_CLASSES["ridge"]

    # Open flat: near-zero at both scales and low slope
    flat_mask = (
        (np.abs(tpi_f_norm) < 0.5)
        & (np.abs(tpi_c_norm) < 0.5)
        & (slope < 5.0)
        & ~canyon_mask
        & ~valley_mask
        & ~saddle_mask
        & ~ridge_mask
    )
    result[flat_mask] = TERRAIN_CLASSES["open_flat"]

    return result


def get_terrain_features_at_point(
    lat: float, lon: float, terrain_grids: dict, dem_transform, dem_crs=None
) -> dict:
    """
    Extract all terrain features for a single lat/lon point from precomputed grids.

    Parameters
    ----------
    lat, lon : float
        WGS84 coordinates.
    terrain_grids : dict
        Output of compute_terrain_grid().
    dem_transform : affine.Affine
        DEM geotransform.
    dem_crs
        DEM coordinate reference system. Points are reprojected from EPSG:4326
        before sampling when the DEM is projected.

    Returns
    -------
    dict of feature values, or dict of NaNs if point is outside DEM bounds.
    """
    import rasterio

    x, y = lonlat_to_raster_xy(lat, lon, dem_crs)
    row, col = rasterio.transform.rowcol(dem_transform, x, y)
    shape = terrain_grids["slope"].shape

    if not (0 <= row < shape[0] and 0 <= col < shape[1]):
        return {k: np.nan for k in [
            "tpi_fine", "tpi_coarse", "tri", "profile_curvature",
            "slope", "aspect", "terrain_class", "terrain_class_name",
        ]}

    tc = int(terrain_grids["terrain_class"][row, col])
    return {
        "tpi_fine": float(terrain_grids["tpi_fine"][row, col]),
        "tpi_coarse": float(terrain_grids["tpi_coarse"][row, col]),
        "tri": float(terrain_grids["tri"][row, col]),
        "profile_curvature": float(terrain_grids["profile_curvature"][row, col]),
        "slope": float(terrain_grids["slope"][row, col]),
        "aspect": float(terrain_grids["aspect"][row, col]),
        "terrain_class": tc,
        "terrain_class_name": TERRAIN_CLASS_NAMES.get(tc, "unknown"),
    }


def wind_acceleration_factor(
    terrain_class: int,
    wind_dir_deg: float,
    aspect_deg: float,
) -> float:
    """
    Estimate wind acceleration/deceleration based on terrain landform and
    alignment between wind direction and local aspect.

    Physical basis:
      - Canyons aligned with wind => venturi acceleration (up to 2.0x)
      - Canyons perpendicular to wind => partial shelter
      - Saddles aligned with wind => venturi (up to 1.8x)
      - Ridges facing wind => speed-up over crest (1.2-1.5x)
      - Ridges in lee => turbulence/shelter (0.6x)
      - Valleys => moderate channeling
      - Open flat => neutral (1.0)
      - Midslope => slight modification

    Parameters
    ----------
    terrain_class : int
        Integer terrain class code from TERRAIN_CLASSES.
    wind_dir_deg : float
        Wind *coming from* direction in degrees (meteorological convention).
        E.g., 45 = wind blowing FROM the northeast.
    aspect_deg : float
        Slope aspect in degrees (0=N, 90=E, etc.).

    Returns
    -------
    float
        Multiplier in [0.5, 2.0].
    """
    if np.isnan(terrain_class) or np.isnan(wind_dir_deg) or np.isnan(aspect_deg):
        return 1.0

    # Wind TRAVEL direction (where it's going) = wind_from + 180
    wind_travel = (wind_dir_deg + 180) % 360

    # Alignment: 0 = wind traveling in same direction as aspect faces
    # 180 = wind traveling opposite to aspect direction
    alignment_diff = abs(wind_travel - aspect_deg)
    if alignment_diff > 180:
        alignment_diff = 360 - alignment_diff

    # Alignment score: 1.0 = perfectly aligned, 0.0 = perpendicular, -1.0 = opposing
    alignment = math.cos(math.radians(alignment_diff))

    tc_name = TERRAIN_CLASS_NAMES.get(int(terrain_class), "midslope")

    if tc_name == "canyon":
        # Canyon aligned with wind: strong venturi. Perpendicular: sheltered.
        if alignment > 0.5:
            factor = 1.5 + 0.5 * alignment  # 1.75 to 2.0
        elif alignment > 0:
            factor = 1.0 + 0.5 * alignment  # 1.0 to 1.25
        else:
            factor = 0.7 + 0.2 * (1 + alignment)  # 0.7 to 0.9

    elif tc_name == "saddle":
        # Saddle (pass) aligned with wind: venturi
        if alignment > 0.3:
            factor = 1.3 + 0.5 * alignment  # 1.45 to 1.8
        else:
            factor = 0.9 + 0.4 * max(0, alignment)  # 0.9 to 1.02

    elif tc_name == "ridge":
        # Windward side: speed-up over crest. Leeward: shelter + turbulence.
        if alignment > 0:
            factor = 1.1 + 0.4 * alignment  # 1.1 to 1.5 (windward)
        else:
            factor = 0.5 + 0.3 * (1 + alignment)  # 0.5 to 0.8 (lee)

    elif tc_name == "valley":
        # Broad valley: moderate channeling
        if alignment > 0.3:
            factor = 1.1 + 0.3 * alignment  # 1.19 to 1.4
        else:
            factor = 0.9 + 0.2 * max(0, alignment)  # 0.9 to 0.96

    elif tc_name == "open_flat":
        factor = 1.0

    else:  # midslope
        # Slight upslope/downslope effect
        if alignment > 0:
            factor = 1.0 + 0.15 * alignment  # up to 1.15
        else:
            factor = 0.85 + 0.15 * (1 + alignment)  # 0.85 to 1.0

    return max(0.5, min(2.0, factor))
