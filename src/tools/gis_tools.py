"""
GIS Tools for Wildfire Building Damage Agent
=============================================
Six geospatial analysis tools that take (lat, lon) and return quantitative
risk metrics for a given building location.

Each function handles errors gracefully, returning None values with a 'note'
field when data is missing or the location falls outside raster coverage.

Data is cached at module level so rasters and dataframes are loaded once.
"""

import math
import os
import warnings
from functools import lru_cache
from typing import Dict, Optional, Any

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform as rasterio_transform
from scipy.spatial import cKDTree
from shapely.geometry import Point, shape, mapping
from shapely.ops import nearest_points
import geopandas as gpd
import pyproj

warnings.filterwarnings("ignore", category=rasterio.errors.NotGeoreferencedWarning)

# ─── Module-level caches ──────────────────────────────────────────────
_raster_cache = {}
_df_cache = {}
_gdf_cache = {}
_kdtree_cache = {}

# ─── FBFM40 Fuel Model Lookup Table ──────────────────────────────────
FUEL_MODELS = {
    91: {'name': 'NB1 - Urban/Developed', 'spread': 0, 'flame': 0, 'ember': 'none'},
    92: {'name': 'NB2 - Snow/Ice', 'spread': 0, 'flame': 0, 'ember': 'none'},
    93: {'name': 'NB3 - Agricultural', 'spread': 0, 'flame': 0, 'ember': 'none'},
    98: {'name': 'NB8 - Water', 'spread': 0, 'flame': 0, 'ember': 'none'},
    99: {'name': 'NB9 - Bare Ground', 'spread': 0, 'flame': 0, 'ember': 'none'},
    101: {'name': 'GR1 - Short Sparse Grass', 'spread': 2.0, 'flame': 0.3, 'ember': 'low'},
    102: {'name': 'GR2 - Low Load Grass', 'spread': 4.0, 'flame': 0.6, 'ember': 'low'},
    103: {'name': 'GR3 - Moderate Load Grass', 'spread': 6.0, 'flame': 0.9, 'ember': 'low'},
    104: {'name': 'GR4 - Moderate Load Grass', 'spread': 8.0, 'flame': 1.2, 'ember': 'medium'},
    105: {'name': 'GR5 - High Load Grass', 'spread': 10.0, 'flame': 1.5, 'ember': 'medium'},
    106: {'name': 'GR6 - Moderate Load Humid Grass', 'spread': 5.0, 'flame': 0.9, 'ember': 'low'},
    107: {'name': 'GR7 - High Load Humid Grass', 'spread': 7.0, 'flame': 1.2, 'ember': 'medium'},
    108: {'name': 'GR8 - High Load Very Coarse Grass', 'spread': 12.0, 'flame': 1.8, 'ember': 'medium'},
    109: {'name': 'GR9 - Very High Load Grass', 'spread': 15.0, 'flame': 2.4, 'ember': 'high'},
    121: {'name': 'GS1 - Low Load Grass-Shrub', 'spread': 2.5, 'flame': 0.5, 'ember': 'low'},
    122: {'name': 'GS2 - Moderate Load Grass-Shrub', 'spread': 4.5, 'flame': 0.9, 'ember': 'medium'},
    123: {'name': 'GS3 - Moderate Load Humid Grass-Shrub', 'spread': 3.5, 'flame': 0.7, 'ember': 'low'},
    124: {'name': 'GS4 - High Load Grass-Shrub', 'spread': 6.0, 'flame': 1.5, 'ember': 'medium'},
    141: {'name': 'SH1 - Low Load Shrub', 'spread': 1.5, 'flame': 0.3, 'ember': 'low'},
    142: {'name': 'SH2 - Moderate Load Shrub', 'spread': 3.0, 'flame': 1.2, 'ember': 'medium'},
    143: {'name': 'SH3 - Moderate Load Humid Shrub', 'spread': 2.0, 'flame': 0.6, 'ember': 'low'},
    144: {'name': 'SH4 - Low Load Timber Shrub', 'spread': 2.5, 'flame': 1.0, 'ember': 'medium'},
    145: {'name': 'SH5 - High Load Shrub', 'spread': 6.0, 'flame': 2.4, 'ember': 'high'},
    146: {'name': 'SH6 - Low Load Humid Shrub', 'spread': 1.5, 'flame': 0.6, 'ember': 'low'},
    147: {'name': 'SH7 - Very High Load Shrub', 'spread': 8.0, 'flame': 3.0, 'ember': 'high'},
    148: {'name': 'SH8 - High Load Humid Shrub', 'spread': 4.0, 'flame': 1.8, 'ember': 'medium'},
    149: {'name': 'SH9 - Very High Load Humid Shrub', 'spread': 5.0, 'flame': 2.4, 'ember': 'high'},
    161: {'name': 'TU1 - Light Load Timber-Understory', 'spread': 1.0, 'flame': 0.3, 'ember': 'low'},
    162: {'name': 'TU2 - Moderate Load Timber-Understory', 'spread': 2.0, 'flame': 0.9, 'ember': 'medium'},
    163: {'name': 'TU3 - Moderate Load Timber-Understory', 'spread': 2.5, 'flame': 1.5, 'ember': 'medium'},
    164: {'name': 'TU4 - Dwarf Conifer Understory', 'spread': 3.0, 'flame': 1.2, 'ember': 'medium'},
    165: {'name': 'TU5 - Very High Load Timber-Understory', 'spread': 3.5, 'flame': 2.1, 'ember': 'high'},
    181: {'name': 'TL1 - Low Load Timber Litter', 'spread': 0.3, 'flame': 0.3, 'ember': 'low'},
    182: {'name': 'TL2 - Low Load Broadleaf Litter', 'spread': 0.4, 'flame': 0.3, 'ember': 'low'},
    183: {'name': 'TL3 - Moderate Load Conifer Litter', 'spread': 0.5, 'flame': 0.6, 'ember': 'medium'},
    184: {'name': 'TL4 - Small Downed Logs', 'spread': 0.4, 'flame': 0.6, 'ember': 'medium'},
    185: {'name': 'TL5 - High Load Conifer Litter', 'spread': 0.6, 'flame': 0.9, 'ember': 'medium'},
    186: {'name': 'TL6 - Moderate Load Broadleaf Litter', 'spread': 0.8, 'flame': 0.9, 'ember': 'medium'},
    187: {'name': 'TL7 - Large Downed Logs', 'spread': 0.5, 'flame': 0.9, 'ember': 'medium'},
    188: {'name': 'TL8 - Long-Needle Litter', 'spread': 1.0, 'flame': 1.2, 'ember': 'high'},
    189: {'name': 'TL9 - Very High Load Timber Litter', 'spread': 1.5, 'flame': 1.5, 'ember': 'high'},
    201: {'name': 'SB1 - Low Load Slash-Blowdown', 'spread': 1.0, 'flame': 0.6, 'ember': 'medium'},
    202: {'name': 'SB2 - Moderate Load Slash-Blowdown', 'spread': 2.0, 'flame': 1.2, 'ember': 'medium'},
    203: {'name': 'SB3 - High Load Slash-Blowdown', 'spread': 2.5, 'flame': 2.1, 'ember': 'high'},
    204: {'name': 'SB4 - High Load Slash-Blowdown', 'spread': 3.0, 'flame': 2.7, 'ember': 'high'},
}


# ─── Helper: Haversine distance ──────────────────────────────────────
def _haversine_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in meters between two WGS84 points."""
    R = 6371000.0  # Earth radius in meters
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _bearing_deg(lat1, lon1, lat2, lon2):
    """Bearing in degrees from point 1 to point 2 (0=N, 90=E, 180=S, 270=W)."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dlam = math.radians(lon2 - lon1)
    x = math.sin(dlam) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(dlam)
    brng = math.degrees(math.atan2(x, y))
    return (brng + 360) % 360


# ─── Helper: Raster point query with CRS handling ─────────────────────
def _open_raster(path):
    """Open a raster, caching the dataset handle."""
    if path not in _raster_cache:
        _raster_cache[path] = rasterio.open(path)
    return _raster_cache[path]


def _query_raster(path, lat, lon, window_size=0):
    """
    Query raster at (lat, lon). Returns the value at the pixel.
    If window_size > 0, returns a (2*window_size+1) x (2*window_size+1) array.
    Handles CRS transformation automatically.
    """
    src = _open_raster(path)

    # Transform WGS84 (lat,lon) to the raster's CRS
    src_crs = src.crs
    if src_crs.to_epsg() not in (4326, 4269):
        # Need to reproject point
        xs, ys = rasterio_transform('EPSG:4326', src_crs, [lon], [lat])
        x, y = xs[0], ys[0]
    else:
        x, y = lon, lat

    # Get pixel coordinates
    row, col = src.index(x, y)

    # Bounds check
    if row < 0 or col < 0 or row >= src.height or col >= src.width:
        return None

    if window_size == 0:
        # Single pixel
        val = src.read(1, window=rasterio.windows.Window(col, row, 1, 1))
        return float(val[0, 0])
    else:
        # Window around the pixel
        w = window_size
        r_start = max(0, row - w)
        c_start = max(0, col - w)
        r_end = min(src.height, row + w + 1)
        c_end = min(src.width, col + w + 1)

        win = rasterio.windows.Window(c_start, r_start, c_end - c_start, r_end - r_start)
        arr = src.read(1, window=win).astype(float)

        # Handle nodata
        nodata = src.nodata
        if nodata is not None:
            arr[arr == nodata] = np.nan

        return arr


def _get_raster_resolution_m(path):
    """Get approximate pixel resolution in meters."""
    src = _open_raster(path)
    if src.crs.to_epsg() in (4326, 4269):
        # Degrees to meters (approximate at mid-latitude)
        mid_lat = (src.bounds.top + src.bounds.bottom) / 2
        m_per_deg = 111320 * math.cos(math.radians(mid_lat))
        return abs(src.res[0]) * m_per_deg
    else:
        return abs(src.res[0])


# ─── Helper: Load fire perimeter ──────────────────────────────────────
def _load_fire_perimeter(path):
    """Load and cache fire perimeter as a unified geometry."""
    if path not in _gdf_cache:
        gdf = gpd.read_file(path)
        if gdf.crs and gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)
        # Unary union of all geometries into one
        _gdf_cache[path] = gdf.geometry.union_all()
    return _gdf_cache[path]


# ─── Helper: Load DINS data with KDTree ───────────────────────────────
def _load_dins(path):
    """Load DINS CSV, return (DataFrame, KDTree built on lat/lon)."""
    cache_key = f"dins_{path}"
    if cache_key not in _df_cache:
        df = pd.read_csv(path)
        # Standardise column names
        df.columns = [c.strip().lower() for c in df.columns]
        # Build KDTree on valid coordinates
        valid = df.dropna(subset=['lat', 'lon']).copy()
        coords = np.radians(valid[['lat', 'lon']].values)
        tree = cKDTree(coords)
        _df_cache[cache_key] = (valid, tree)
    return _df_cache[cache_key]



# --- Helper: Load NSI match data with KDTree ---
NSI_BLDGTYPE_MAP = {
    "W": "Wood",
    "M": "Masonry",
    "H": "Manufactured/Mobile Home",
    "C": "Concrete",
    "S": "Steel",
}

NSI_FOUNDTYPE_MAP = {
    "S": "Slab",
    "C": "Crawlspace",
    "B": "Basement",
}


def _load_nsi_match(path):
    """Load DINS-NSI matched CSV, return (DataFrame, KDTree built on dins_lat/dins_lon)."""
    cache_key = f"nsi_match_{path}"
    if cache_key not in _df_cache:
        df = pd.read_csv(path, low_memory=False)
        valid = df.dropna(subset=["dins_lat", "dins_lon"]).copy()
        coords = np.radians(valid[["dins_lat", "dins_lon"]].values)
        tree = cKDTree(coords)
        _df_cache[cache_key] = (valid, tree)
    return _df_cache[cache_key]


# ─── Helper: Load weather data ────────────────────────────────────────
def _load_weather(path):
    """Load weather CSV files from directory."""
    cache_key = f"weather_{path}"
    if cache_key not in _df_cache:
        frames = []
        if os.path.isdir(path):
            for fn in os.listdir(path):
                if fn.endswith('.csv'):
                    fp = os.path.join(path, fn)
                    df = pd.read_csv(fp)
                    df['source_file'] = fn
                    frames.append(df)
        if frames:
            combined = pd.concat(frames, ignore_index=True)
            combined['datetime_local'] = pd.to_datetime(combined['datetime_local'])
            _df_cache[cache_key] = combined
        else:
            _df_cache[cache_key] = pd.DataFrame()
    return _df_cache[cache_key]


# ─── Helper: Load HRRR wind analysis ─────────────────────────────────
def _load_hrrr_wind(path):
    """Load HRRR wind analysis CSV (spatially resolved wind data)."""
    cache_key = f"hrrr_{path}"
    if cache_key not in _df_cache:
        if os.path.isdir(path):
            # Look for the analysis CSV in the hrrr directory
            hrrr_dir = path.replace('camp_fire_weather', '').rstrip('/')
            # Navigate to external/hrrr
            base = os.path.dirname(os.path.dirname(path))  # up from raw/
            hrrr_csv = os.path.join(base, 'external', 'hrrr', 'hrrr_campfire_wind_analysis.csv')
            if os.path.exists(hrrr_csv):
                df = pd.read_csv(hrrr_csv)
                df['utc_time'] = pd.to_datetime(df['utc_time'])
                _df_cache[cache_key] = df
            else:
                _df_cache[cache_key] = pd.DataFrame()
        elif os.path.isfile(path):
            df = pd.read_csv(path)
            _df_cache[cache_key] = df
        else:
            _df_cache[cache_key] = pd.DataFrame()
    return _df_cache[cache_key]


# ═══════════════════════════════════════════════════════════════════════
# TOOL 1: Fire Exposure
# ═══════════════════════════════════════════════════════════════════════
def compute_fire_exposure(lat: float, lon: float, fire_perimeter_path: str) -> Dict[str, Any]:
    """
    Compute fire exposure metrics for a building location.

    Returns:
        {
            'inside_perimeter': bool,
            'distance_to_edge_m': float,  # negative if inside, positive if outside
            'nearest_perimeter_bearing_deg': float,  # direction to nearest perimeter point
        }
    """
    try:
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)

        inside = perimeter.contains(pt)

        # Find nearest point on the perimeter boundary
        boundary = perimeter.boundary
        nearest_on_boundary, _ = nearest_points(boundary, pt)

        # Geodesic distance to the nearest perimeter point
        dist_m = _haversine_m(lat, lon, nearest_on_boundary.y, nearest_on_boundary.x)

        # Sign convention: negative if inside, positive if outside
        signed_dist = -dist_m if inside else dist_m

        # Bearing from building to nearest perimeter point
        bearing = _bearing_deg(lat, lon, nearest_on_boundary.y, nearest_on_boundary.x)

        return {
            'inside_perimeter': bool(inside),
            'distance_to_edge_m': round(signed_dist, 1),
            'nearest_perimeter_bearing_deg': round(bearing, 1),
        }

    except Exception as e:
        return {
            'inside_perimeter': None,
            'distance_to_edge_m': None,
            'nearest_perimeter_bearing_deg': None,
            'note': f'Error computing fire exposure: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 2: Terrain Risk
# ═══════════════════════════════════════════════════════════════════════
def compute_terrain_risk(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    Compute terrain features from DEM.

    Returns:
        {
            'elevation_m': float,
            'slope_degrees': float,  # computed from 3x3 window
            'aspect_degrees': float,  # 0=N, 90=E, 180=S, 270=W
            'terrain_class': str,  # 'canyon', 'ridge', 'valley', 'slope', 'flat'
        }
    """
    try:
        # Read center elevation
        elev = _query_raster(dem_path, lat, lon)
        if elev is None:
            return {
                'elevation_m': None, 'slope_degrees': None,
                'aspect_degrees': None, 'terrain_class': None,
                'note': 'Location outside DEM coverage',
            }

        # Read 3x3 neighborhood for slope/aspect
        arr_3x3 = _query_raster(dem_path, lat, lon, window_size=1)
        if arr_3x3 is None or arr_3x3.shape[0] < 3 or arr_3x3.shape[1] < 3:
            return {
                'elevation_m': round(elev, 1), 'slope_degrees': None,
                'aspect_degrees': None, 'terrain_class': None,
                'note': 'Insufficient neighborhood for slope calculation',
            }

        # Get pixel resolution in meters
        cell_size = _get_raster_resolution_m(dem_path)

        # Compute gradient using Horn's method (3x3)
        # dz/dx and dz/dy
        z = arr_3x3
        # Handle NaN by replacing with center value
        center_val = z[1, 1] if not np.isnan(z[1, 1]) else elev
        z = np.where(np.isnan(z), center_val, z)

        dzdx = ((z[0, 2] + 2 * z[1, 2] + z[2, 2]) - (z[0, 0] + 2 * z[1, 0] + z[2, 0])) / (8 * cell_size)
        dzdy = ((z[2, 0] + 2 * z[2, 1] + z[2, 2]) - (z[0, 0] + 2 * z[0, 1] + z[0, 2])) / (8 * cell_size)

        # Slope in degrees
        slope_rad = math.atan(math.sqrt(dzdx ** 2 + dzdy ** 2))
        slope_deg = math.degrees(slope_rad)

        # Aspect in degrees (0=N, 90=E, 180=S, 270=W)
        aspect_rad = math.atan2(-dzdx, dzdy)  # Note: dzdx is E-W, dzdy is N-S
        aspect_deg = math.degrees(aspect_rad)
        aspect_deg = (aspect_deg + 360) % 360

        # TPI (Topographic Position Index) for terrain classification
        # Compare center elevation to mean of larger neighborhood
        arr_large = _query_raster(dem_path, lat, lon, window_size=5)
        if arr_large is not None and arr_large.size > 1:
            mean_surround = np.nanmean(arr_large)
            tpi = center_val - mean_surround
        else:
            tpi = 0

        # Classify terrain
        if slope_deg < 3:
            terrain_class = 'flat'
        elif tpi > 10:
            terrain_class = 'ridge'
        elif tpi < -10:
            terrain_class = 'valley'
        elif tpi < -5 and slope_deg > 15:
            terrain_class = 'canyon'
        else:
            terrain_class = 'slope'

        return {
            'elevation_m': round(elev, 1),
            'slope_degrees': round(slope_deg, 2),
            'aspect_degrees': round(aspect_deg, 1),
            'terrain_class': terrain_class,
        }

    except Exception as e:
        return {
            'elevation_m': None, 'slope_degrees': None,
            'aspect_degrees': None, 'terrain_class': None,
            'note': f'Error computing terrain: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 3: Vegetation & Fuel
# ═══════════════════════════════════════════════════════════════════════
def compute_vegetation_fuel(lat: float, lon: float,
                            landfire_path: str, ndvi_path: str,
                            nlcd_path: str) -> Dict[str, Any]:
    """
    Compute vegetation and fuel characteristics for a building location.

    Returns:
        {
            'fuel_model_code': int,
            'fuel_model_name': str,
            'spread_rate_m_per_min': float,
            'flame_length_m': float,
            'ember_generation': str,
            'ndvi': float,
            'canopy_cover_pct': float,
        }
    """
    try:
        result = {}

        # Query LANDFIRE FBFM40
        fuel_code = _query_raster(landfire_path, lat, lon)
        if fuel_code is not None:
            fuel_code = int(round(fuel_code))
            model = FUEL_MODELS.get(fuel_code, None)
            if model:
                result['fuel_model_code'] = fuel_code
                result['fuel_model_name'] = model['name']
                result['spread_rate_m_per_min'] = model['spread']
                result['flame_length_m'] = model['flame']
                result['ember_generation'] = model['ember']
            else:
                result['fuel_model_code'] = fuel_code
                result['fuel_model_name'] = f'Unknown (code {fuel_code})'
                result['spread_rate_m_per_min'] = None
                result['flame_length_m'] = None
                result['ember_generation'] = None
        else:
            result['fuel_model_code'] = None
            result['fuel_model_name'] = None
            result['spread_rate_m_per_min'] = None
            result['flame_length_m'] = None
            result['ember_generation'] = None
            result['note_fuel'] = 'Location outside LANDFIRE coverage'

        # Query NDVI
        ndvi = _query_raster(ndvi_path, lat, lon)
        if ndvi is not None:
            # NDVI from Landsat/Sentinel is often stored as scaled int
            # If values > 1, it's likely scaled by 10000
            if abs(ndvi) > 1:
                ndvi = ndvi / 10000.0
            result['ndvi'] = round(float(ndvi), 4)
        else:
            result['ndvi'] = None
            result['note_ndvi'] = 'Location outside NDVI coverage'

        # Query tree canopy cover
        canopy = _query_raster(nlcd_path, lat, lon)
        if canopy is not None:
            result['canopy_cover_pct'] = round(float(canopy), 1)
        else:
            result['canopy_cover_pct'] = None
            result['note_canopy'] = 'Location outside canopy coverage'

        return result

    except Exception as e:
        return {
            'fuel_model_code': None, 'fuel_model_name': None,
            'spread_rate_m_per_min': None, 'flame_length_m': None,
            'ember_generation': None, 'ndvi': None, 'canopy_cover_pct': None,
            'note': f'Error computing vegetation: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 4: Wind Exposure
# ═══════════════════════════════════════════════════════════════════════
def compute_wind_exposure(lat: float, lon: float,
                          weather_data_path: str,
                          fire_perimeter_path: str,
                          hour: Optional[int] = None) -> Dict[str, Any]:
    """
    Compute wind exposure metrics for a building location.

    Args:
        lat, lon: Building coordinates (WGS84)
        weather_data_path: Path to weather data directory
        fire_perimeter_path: Path to fire perimeter GeoJSON
        hour: Optional UTC hour (0-23) on Nov 8, 2018. If None, uses peak wind.

    Returns:
        {
            'wind_speed_kmh': float,
            'wind_direction_deg': float,  # direction wind is coming FROM
            'is_downwind': bool,
            'wind_alignment_score': float,  # 0-1
            'ember_reach_estimate_m': float,
        }
    """
    try:
        # Try HRRR data first (spatially resolved)
        hrrr = _load_hrrr_wind(weather_data_path)
        weather = _load_weather(weather_data_path)

        wind_speed_kmh = None
        wind_dir_deg = None

        if not hrrr.empty:
            # HRRR has hourly data for Paradise location
            paradise_data = hrrr[hrrr['location'] == 'Paradise']
            if not paradise_data.empty:
                if hour is not None:
                    # Find the row for specified UTC hour on Nov 8
                    target = paradise_data[
                        paradise_data['utc_time'].dt.hour == hour
                    ]
                    if not target.empty:
                        row = target.iloc[0]
                    else:
                        row = paradise_data.loc[paradise_data['speed_ms'].idxmax()]
                else:
                    # Use peak wind
                    row = paradise_data.loc[paradise_data['speed_ms'].idxmax()]

                wind_speed_kmh = float(row['speed_ms']) * 3.6  # m/s to km/h
                wind_dir_deg = float(row['direction_deg'])

        # Fallback to station CSV data
        if wind_speed_kmh is None and not weather.empty:
            if hour is not None:
                target = weather[weather['datetime_local'].dt.hour == hour]
                if not target.empty:
                    row = target.loc[target['wind_speed_kmh'].idxmax()]
                else:
                    row = weather.loc[weather['wind_speed_kmh'].idxmax()]
            else:
                row = weather.loc[weather['wind_speed_kmh'].idxmax()]

            wind_speed_kmh = float(row['wind_speed_kmh'])
            wind_dir_deg = float(row['wind_direction_deg'])

        # Hardcoded fallback: Camp Fire peak wind
        if wind_speed_kmh is None:
            wind_speed_kmh = 45.0  # ~45 km/h NE
            wind_dir_deg = 45.0  # NE

        # Compute: is building downwind of fire?
        # Load fire perimeter to get nearest point
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)
        boundary = perimeter.boundary
        nearest_on_boundary, _ = nearest_points(boundary, pt)

        # Bearing from nearest fire point to building
        fire_to_building_bearing = _bearing_deg(
            nearest_on_boundary.y, nearest_on_boundary.x, lat, lon
        )

        # Wind pushes FROM wind_dir_deg, so fire travels in direction (wind_dir_deg + 180) % 360
        wind_push_dir = (wind_dir_deg + 180) % 360

        # Angular difference between wind push direction and fire-to-building bearing
        angle_diff = abs(wind_push_dir - fire_to_building_bearing)
        if angle_diff > 180:
            angle_diff = 360 - angle_diff

        # Wind alignment: 1.0 = perfectly aligned (building directly downwind)
        wind_alignment = max(0, 1.0 - angle_diff / 180.0)

        # Is downwind: within 60 degrees of wind push direction
        is_downwind = angle_diff < 60

        # Ember reach estimate
        # Base: 1500m for grass, 6000m for timber/forest fuels
        # Scale with wind speed: base * (1 + wind_kmh / 40)
        base_reach = 6000.0  # timber fuels (conservative for Camp Fire area)
        ember_reach = base_reach * (1 + wind_speed_kmh / 40.0)

        return {
            'wind_speed_kmh': round(wind_speed_kmh, 1),
            'wind_direction_deg': round(wind_dir_deg, 1),
            'is_downwind': bool(is_downwind),
            'wind_alignment_score': round(wind_alignment, 3),
            'ember_reach_estimate_m': round(ember_reach, 0),
        }

    except Exception as e:
        return {
            'wind_speed_kmh': None, 'wind_direction_deg': None,
            'is_downwind': None, 'wind_alignment_score': None,
            'ember_reach_estimate_m': None,
            'note': f'Error computing wind exposure: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 5: Building Vulnerability
# ═══════════════════════════════════════════════════════════════════════

# Code-era survival rates (from domain research)
CODE_ERA_SURVIVAL = {
    'pre-1997': 0.115,
    '1997-2007': 0.385,
    'post-2008': 0.440,
}

# Structure type vulnerability scores (1 = most vulnerable)
STRUCTURE_VULNERABILITY = {
    'mobile home': 0.95,
    'mobile home single wide': 0.95,
    'mobile home double wide': 0.90,
    'wood frame': 0.75,
    'single family residence': 0.70,
    'single residence': 0.70,
    'multi-story': 0.65,
    'multi family residence': 0.65,
    'concrete': 0.35,
    'masonry': 0.35,
    'commercial': 0.50,
    'outbuilding': 0.80,
}


def _classify_code_era(year_built):
    """Map year_built to building code era."""
    if year_built is None or pd.isna(year_built):
        return 'unknown'
    year = int(year_built)
    if year < 1997:
        return 'pre-1997'
    elif year <= 2007:
        return '1997-2007'
    else:
        return 'post-2008'


def _get_structure_vulnerability(structure_type):
    """Map structure type to vulnerability score."""
    if structure_type is None or (isinstance(structure_type, float) and pd.isna(structure_type)):
        return 0.70  # default SFR
    st = str(structure_type).lower().strip()
    for key, val in STRUCTURE_VULNERABILITY.items():
        if key in st:
            return val
    return 0.70  # default


def compute_building_vulnerability(lat: float, lon: float,
                                   dins_data_path: str,
                                   nsi_match_path: str = None) -> Dict[str, Any]:
    """
    Compute building vulnerability metrics from DINS data, enriched with NSI
    construction attributes when nsi_match_path is provided.

    Args:
        lat: WGS84 latitude
        lon: WGS84 longitude
        dins_data_path: Path to DINS clean CSV
        nsi_match_path: Optional path to DINS-NSI matched CSV for enrichment

    Returns:
        {
            'year_built': int,
            'code_era': str,
            'era_survival_rate': float,
            'structure_type': str,
            'vulnerability_score': float,
            'match_distance_m': float,
            # NSI enrichment (present when nsi_match_path provided):
            'construction_material': str,   # Wood/Masonry/Manufactured/Concrete/Steel
            'foundation_type': str,         # Slab/Crawlspace/Basement
            'num_stories': int,
            'sqft': float,
            'replacement_value': float,     # NSI estimated structure value ($)
            'nsi_year_built': int,          # NSI median year built (census block)
            'nsi_match_distance_m': float,  # distance to matched NSI record
        }
    """
    try:
        df, tree = _load_dins(dins_data_path)

        # Query nearest building
        pt_rad = np.radians([lat, lon])
        dist_rad, idx = tree.query(pt_rad, k=1)

        # Convert radial distance to meters (approximate)
        dist_m = dist_rad * 6371000.0

        matched = df.iloc[idx]

        # Extract fields
        year_built = matched.get('year_built', None)
        if year_built is not None and not pd.isna(year_built):
            year_built = int(year_built)
        else:
            year_built = None

        structure_type = matched.get('structure_type', None)
        if isinstance(structure_type, float) and pd.isna(structure_type):
            structure_type = None

        code_era = _classify_code_era(year_built)
        era_survival = CODE_ERA_SURVIVAL.get(code_era, None)

        vuln_score = _get_structure_vulnerability(structure_type)

        # Adjust vulnerability by code era (newer codes = less vulnerable)
        if code_era == '1997-2007':
            vuln_score *= 0.85
        elif code_era == 'post-2008':
            vuln_score *= 0.70

        result = {
            'year_built': year_built,
            'code_era': code_era,
            'era_survival_rate': era_survival,
            'structure_type': str(structure_type) if structure_type else None,
            'vulnerability_score': round(vuln_score, 3),
            'match_distance_m': round(dist_m, 1),
        }

        # -- NSI enrichment --
        if nsi_match_path is not None:
            try:
                nsi_df, nsi_tree = _load_nsi_match(nsi_match_path)
                nsi_pt = np.radians([lat, lon])
                nsi_dist_rad, nsi_idx = nsi_tree.query(nsi_pt, k=1)
                nsi_dist_m = nsi_dist_rad * 6371000.0

                # Only use NSI match if within 50m (same threshold as original join)
                if nsi_dist_m <= 50.0:
                    nsi_row = nsi_df.iloc[nsi_idx]

                    btype = nsi_row.get('nsi_bldgtype', None)
                    ftype = nsi_row.get('nsi_found_type', None)
                    nsi_stories = nsi_row.get('nsi_num_story', None)
                    nsi_sqft = nsi_row.get('nsi_sqft', None)
                    nsi_val = nsi_row.get('nsi_val_struct', None)
                    nsi_yr = nsi_row.get('nsi_med_yr_blt', None)

                    def _safe(val):
                        return val is not None and not (isinstance(val, float) and pd.isna(val))

                    result['construction_material'] = NSI_BLDGTYPE_MAP.get(str(btype), str(btype)) if _safe(btype) else None
                    result['foundation_type'] = NSI_FOUNDTYPE_MAP.get(str(ftype), str(ftype)) if _safe(ftype) else None
                    result['num_stories'] = int(nsi_stories) if _safe(nsi_stories) else None
                    result['sqft'] = round(float(nsi_sqft), 1) if _safe(nsi_sqft) else None
                    result['replacement_value'] = round(float(nsi_val), 0) if _safe(nsi_val) else None
                    result['nsi_year_built'] = int(nsi_yr) if _safe(nsi_yr) else None
                    result['nsi_match_distance_m'] = round(nsi_dist_m, 1)
                else:
                    result['construction_material'] = None
                    result['foundation_type'] = None
                    result['num_stories'] = None
                    result['sqft'] = None
                    result['replacement_value'] = None
                    result['nsi_year_built'] = None
                    result['nsi_match_distance_m'] = round(nsi_dist_m, 1)
                    result['nsi_note'] = f'No NSI match within 50m (nearest: {nsi_dist_m:.1f}m)'
            except Exception as nsi_e:
                result['nsi_note'] = f'NSI lookup failed: {str(nsi_e)}'

        return result

    except Exception as e:
        return {
            'year_built': None, 'code_era': None,
            'era_survival_rate': None, 'structure_type': None,
            'vulnerability_score': None, 'match_distance_m': None,
            'note': f'Error computing vulnerability: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 6: Neighborhood Cascade
# ═══════════════════════════════════════════════════════════════════════
def compute_neighborhood_cascade(lat: float, lon: float,
                                 dins_data_path: str,
                                 radius_m: float = 100) -> Dict[str, Any]:
    """
    Compute neighborhood density and cascade risk metrics.

    Returns:
        {
            'neighbors_within_10m': int,
            'neighbors_within_30m': int,
            'neighbors_within_100m': int,
            'mean_distance_5nn_m': float,
            'min_separation_m': float,
            'neighbors_destroyed_within_100m': int,
            'destruction_fraction_100m': float,
            'any_adjacent_destroyed': bool,
            'position': str,  # 'edge' or 'interior'
        }
    """
    try:
        df, tree = _load_dins(dins_data_path)

        # Query many neighbors (up to 200 within search radius)
        pt_rad = np.radians([lat, lon])
        # Convert radius to radians (approximate)
        radius_rad = radius_m / 6371000.0

        # Query all neighbors within radius
        indices = tree.query_ball_point(pt_rad, radius_rad)

        # Also get 5 nearest neighbors for mean distance
        dists_5nn, idxs_5nn = tree.query(pt_rad, k=min(6, len(df)))  # k=6 to exclude self

        # Convert to meters
        dists_5nn_m = dists_5nn * 6371000.0

        # Filter out self (distance ~0)
        mask = dists_5nn_m > 1.0  # more than 1m away = not self
        dists_5nn_m = dists_5nn_m[mask]
        idxs_5nn = idxs_5nn[mask] if hasattr(idxs_5nn, '__len__') else np.array([idxs_5nn])[mask]

        # Get detailed distances for all neighbors
        neighbor_data = []
        for idx in indices:
            nrow = df.iloc[idx]
            dist_m = _haversine_m(lat, lon, nrow['lat'], nrow['lon'])
            if dist_m < 1.0:
                continue  # skip self
            damage = nrow.get('damage', '')
            is_destroyed = 'destroyed' in str(damage).lower() if damage else False
            bearing = _bearing_deg(lat, lon, nrow['lat'], nrow['lon'])
            neighbor_data.append({
                'dist_m': dist_m,
                'is_destroyed': is_destroyed,
                'bearing': bearing,
            })

        # Count at different radii
        n_10m = sum(1 for n in neighbor_data if n['dist_m'] <= 10)
        n_30m = sum(1 for n in neighbor_data if n['dist_m'] <= 30)
        n_100m = sum(1 for n in neighbor_data if n['dist_m'] <= 100)

        # Mean distance to 5 nearest
        mean_5nn = float(np.mean(dists_5nn_m[:5])) if len(dists_5nn_m) >= 5 else (
            float(np.mean(dists_5nn_m)) if len(dists_5nn_m) > 0 else None
        )

        # Min separation
        min_sep = min((n['dist_m'] for n in neighbor_data), default=None)

        # Destruction metrics within 100m
        within_100 = [n for n in neighbor_data if n['dist_m'] <= 100]
        destroyed_100 = sum(1 for n in within_100 if n['is_destroyed'])
        frac_destroyed = destroyed_100 / len(within_100) if within_100 else 0.0

        # Any adjacent destroyed (within 10m)?
        adjacent_destroyed = any(n['is_destroyed'] for n in neighbor_data if n['dist_m'] <= 10)

        # Position: edge vs interior
        # If neighbors are only on 2-3 sides, it's an edge position
        if neighbor_data:
            bearings = [n['bearing'] for n in neighbor_data if n['dist_m'] <= 100]
            if bearings:
                # Count occupied quadrants (NE, SE, SW, NW)
                quadrants = set()
                for b in bearings:
                    if 0 <= b < 90:
                        quadrants.add('NE')
                    elif 90 <= b < 180:
                        quadrants.add('SE')
                    elif 180 <= b < 270:
                        quadrants.add('SW')
                    else:
                        quadrants.add('NW')
                position = 'interior' if len(quadrants) >= 3 else 'edge'
            else:
                position = 'edge'
        else:
            position = 'edge'

        return {
            'neighbors_within_10m': n_10m,
            'neighbors_within_30m': n_30m,
            'neighbors_within_100m': n_100m,
            'mean_distance_5nn_m': round(mean_5nn, 1) if mean_5nn else None,
            'min_separation_m': round(min_sep, 1) if min_sep else None,
            'neighbors_destroyed_within_100m': destroyed_100,
            'destruction_fraction_100m': round(frac_destroyed, 3),
            'any_adjacent_destroyed': bool(adjacent_destroyed),
            'position': position,
        }

    except Exception as e:
        return {
            'neighbors_within_10m': None, 'neighbors_within_30m': None,
            'neighbors_within_100m': None, 'mean_distance_5nn_m': None,
            'min_separation_m': None, 'neighbors_destroyed_within_100m': None,
            'destruction_fraction_100m': None, 'any_adjacent_destroyed': None,
            'position': None,
            'note': f'Error computing neighborhood cascade: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# Convenience: Run all tools for one building
# ═══════════════════════════════════════════════════════════════════════
def compute_all_features(lat: float, lon: float,
                         fire_perimeter_path: str,
                         dem_path: str,
                         landfire_path: str,
                         ndvi_path: str,
                         nlcd_path: str,
                         weather_data_path: str,
                         dins_data_path: str,
                         nsi_match_path: str = None,
                         hour: Optional[int] = None) -> Dict[str, Any]:
    """Run all 9 tools and return a combined feature dict."""
    features = {}
    features['fire_exposure'] = compute_fire_exposure(lat, lon, fire_perimeter_path)
    features['terrain'] = compute_terrain_risk(lat, lon, dem_path)
    features['vegetation'] = compute_vegetation_fuel(lat, lon, landfire_path, ndvi_path, nlcd_path)
    features['wind'] = compute_wind_exposure(lat, lon, weather_data_path, fire_perimeter_path, hour)
    features['building'] = compute_building_vulnerability(lat, lon, dins_data_path, nsi_match_path)
    features['neighborhood'] = compute_neighborhood_cascade(lat, lon, dins_data_path)
    features['defensible_space'] = compute_defensible_space(lat, lon, ndvi_path)
    if nsi_match_path:
        features['nsi_enrichment'] = compute_nsi_enrichment(lat, lon, nsi_match_path, dins_data_path)
    features['neighbor_quality'] = compute_neighbor_quality(lat, lon, dins_data_path)
    return features


# ═══════════════════════════════════════════════════════════════════════
# Main: Self-test with a known Paradise, CA building
# ═══════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    import json

    BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    PATHS = {
        'fire_perimeter': os.path.join(BASE, 'data/processed/camp_fire_final.geojson'),
        'dem': os.path.join(BASE, 'data/external/dem/camp_fire_dem_10m.tif'),
        'landfire': os.path.join(BASE, 'data/external/landfire/fbfm40.tif'),
        'ndvi': os.path.join(BASE, 'data/external/ndvi/camp_fire_ndvi_pre.tif'),
        'nlcd': os.path.join(BASE, 'data/external/nlcd/tree_canopy_cover.tif'),
        'weather': os.path.join(BASE, 'data/raw/camp_fire_weather/'),
        'dins': os.path.join(BASE, 'data/processed/camp_fire_clean.csv'),
    }

    # Test with a known destroyed building in Paradise
    test_lat, test_lon = 39.7596, -121.6069  # central Paradise

    print("=" * 60)
    print(f"Self-test: ({test_lat}, {test_lon})")
    print("=" * 60)

    results = compute_all_features(
        test_lat, test_lon,
        PATHS['fire_perimeter'], PATHS['dem'], PATHS['landfire'],
        PATHS['ndvi'], PATHS['nlcd'], PATHS['weather'], PATHS['dins'],
    )

    for tool_name, result in results.items():
        print(f"\n--- {tool_name} ---")
        print(json.dumps(result, indent=2, default=str))


# ═══════════════════════════════════════════════════════════════════════
# TOOL 7: Defensible Space
# ═══════════════════════════════════════════════════════════════════════
def compute_defensible_space(lat: float, lon: float,
                             ndvi_path: str) -> Dict[str, Any]:
    """
    Compute vegetation density in defensive space zones around building.

    Uses concentric rings matching NFPA/CAL FIRE defensible space zones:
      Zone 0: 0-5m   (ember-resistant zone)
      Zone 1: 5-15m  (lean/clean/green zone)
      Zone 2: 15-30m (reduced fuel zone)
      Zone 3: 30-100m (extended zone)

    Samples 16 points at equal angles per ring at the ring's midpoint radius.
    Lower NDVI in inner zones = better clearance.

    Returns:
        {
            'ndvi_zone0_5m': float,
            'ndvi_zone1_15m': float,
            'ndvi_zone2_30m': float,
            'ndvi_zone3_100m': float,
            'clearance_score': float,  # 0-1 (1 = well cleared)
        }
    """
    try:
        NUM_SAMPLES = 16  # points per ring
        # Zone definitions: (name_suffix, inner_m, outer_m)
        ZONES = [
            ('zone0_5m', 0, 5),
            ('zone1_15m', 5, 15),
            ('zone2_30m', 15, 30),
            ('zone3_100m', 30, 100),
        ]

        zone_means = {}
        for suffix, inner_m, outer_m in ZONES:
            # Sample at the midpoint radius of each ring
            mid_radius_m = (inner_m + outer_m) / 2.0
            if mid_radius_m < 1.0:
                # For zone 0 inner edge, sample at the building itself and at 2.5m
                mid_radius_m = 2.5

            ndvi_values = []
            for i in range(NUM_SAMPLES):
                angle_rad = 2 * math.pi * i / NUM_SAMPLES
                # Offset lat/lon by the radius at this angle
                # Approximate: 1 degree lat ~ 111320m, 1 degree lon ~ 111320*cos(lat)m
                dlat = (mid_radius_m * math.cos(angle_rad)) / 111320.0
                dlon = (mid_radius_m * math.sin(angle_rad)) / (111320.0 * math.cos(math.radians(lat)))
                sample_lat = lat + dlat
                sample_lon = lon + dlon

                val = _query_raster(ndvi_path, sample_lat, sample_lon)
                if val is not None:
                    # Handle scaled NDVI (stored as int * 10000)
                    if abs(val) > 1:
                        val = val / 10000.0
                    ndvi_values.append(val)

            if ndvi_values:
                zone_means[suffix] = float(np.mean(ndvi_values))
            else:
                zone_means[suffix] = None

        # Compute clearance score:
        # Lower NDVI in inner zones (0, 1) = better clearance
        # Score = 1 - mean(zone0, zone1) normalized to 0-1
        # NDVI typically ranges -0.1 to 0.8 for vegetation
        inner_vals = [v for v in [zone_means.get('zone0_5m'), zone_means.get('zone1_15m')] if v is not None]
        if inner_vals:
            inner_mean = np.mean(inner_vals)
            # Clamp to 0-0.8 range, then invert and normalize
            clamped = max(0.0, min(0.8, inner_mean))
            clearance_score = 1.0 - (clamped / 0.8)
        else:
            clearance_score = None

        result = {}
        for suffix in ['zone0_5m', 'zone1_15m', 'zone2_30m', 'zone3_100m']:
            key = f'ndvi_{suffix}'
            val = zone_means.get(suffix)
            result[key] = round(val, 4) if val is not None else None

        result['clearance_score'] = round(clearance_score, 3) if clearance_score is not None else None

        return result

    except Exception as e:
        return {
            'ndvi_zone0_5m': None,
            'ndvi_zone1_15m': None,
            'ndvi_zone2_30m': None,
            'ndvi_zone3_100m': None,
            'clearance_score': None,
            'note': f'Error computing defensible space: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 8: NSI Enrichment
# ═══════════════════════════════════════════════════════════════════════
def compute_nsi_enrichment(lat: float, lon: float,
                           nsi_path: str,
                           dins_data_path: str = None) -> Dict[str, Any]:
    """
    Enrich building data with NSI (National Structure Inventory) attributes.
    Uses the DINS-NSI matched CSV.

    Includes a reliability check: if DINS says "Mobile Home" but NSI says
    Steel or >2 stories, set nsi_reliable=False.

    Args:
        lat, lon: WGS84 coordinates
        nsi_path: Path to dins_nsi_matched.csv
        dins_data_path: Optional path to DINS clean CSV for cross-validation

    Returns:
        {
            'construction_material': str,
            'foundation_type': str,
            'num_stories': int,
            'sqft': float,
            'replacement_value': float,
            'nsi_year_built': int,
            'nsi_match_distance_m': float,
            'nsi_reliable': bool,
        }
    """
    try:
        nsi_df, nsi_tree = _load_nsi_match(nsi_path)
        nsi_pt = np.radians([lat, lon])
        nsi_dist_rad, nsi_idx = nsi_tree.query(nsi_pt, k=1)
        nsi_dist_m = nsi_dist_rad * 6371000.0

        # Only use NSI match if within 50m
        if nsi_dist_m > 50.0:
            return {
                'construction_material': None,
                'foundation_type': None,
                'num_stories': None,
                'sqft': None,
                'replacement_value': None,
                'nsi_year_built': None,
                'nsi_match_distance_m': round(nsi_dist_m, 1),
                'nsi_reliable': None,
                'note': f'No NSI match within 50m (nearest: {nsi_dist_m:.1f}m)',
            }

        nsi_row = nsi_df.iloc[nsi_idx]

        def _safe(val):
            return val is not None and not (isinstance(val, float) and pd.isna(val))

        btype = nsi_row.get('nsi_bldgtype', None)
        ftype = nsi_row.get('nsi_found_type', None)
        nsi_stories = nsi_row.get('nsi_num_story', None)
        nsi_sqft = nsi_row.get('nsi_sqft', None)
        nsi_val = nsi_row.get('nsi_val_struct', None)
        nsi_yr = nsi_row.get('nsi_med_yr_blt', None)

        construction_material = NSI_BLDGTYPE_MAP.get(str(btype), str(btype)) if _safe(btype) else None
        foundation_type = NSI_FOUNDTYPE_MAP.get(str(ftype), str(ftype)) if _safe(ftype) else None
        num_stories = int(nsi_stories) if _safe(nsi_stories) else None
        sqft = round(float(nsi_sqft), 1) if _safe(nsi_sqft) else None
        replacement_value = round(float(nsi_val), 0) if _safe(nsi_val) else None
        nsi_year_built = int(nsi_yr) if _safe(nsi_yr) else None

        # Reliability check: cross-validate with DINS structure type
        nsi_reliable = True
        dins_structure_type = None

        # Get DINS structure type from the matched NSI row (it has DINS columns too)
        dins_st = nsi_row.get('* Structure Type', None)
        if not _safe(dins_st):
            # Try getting from dins_data_path if provided
            if dins_data_path is not None:
                try:
                    dins_df, dins_tree = _load_dins(dins_data_path)
                    dins_pt = np.radians([lat, lon])
                    dins_dist_rad, dins_idx = dins_tree.query(dins_pt, k=1)
                    dins_dist_m = dins_dist_rad * 6371000.0
                    if dins_dist_m < 50.0:
                        dins_row = dins_df.iloc[dins_idx]
                        dins_st = dins_row.get('structure_type', None)
                except Exception:
                    pass

        if _safe(dins_st):
            dins_structure_type = str(dins_st).lower()

        if dins_structure_type and 'mobile' in dins_structure_type:
            # DINS says mobile home — check if NSI disagrees
            if construction_material in ('Steel', 'Concrete'):
                nsi_reliable = False
            if num_stories is not None and num_stories > 2:
                nsi_reliable = False

        return {
            'construction_material': construction_material,
            'foundation_type': foundation_type,
            'num_stories': num_stories,
            'sqft': sqft,
            'replacement_value': replacement_value,
            'nsi_year_built': nsi_year_built,
            'nsi_match_distance_m': round(nsi_dist_m, 1),
            'nsi_reliable': nsi_reliable,
        }

    except Exception as e:
        return {
            'construction_material': None,
            'foundation_type': None,
            'num_stories': None,
            'sqft': None,
            'replacement_value': None,
            'nsi_year_built': None,
            'nsi_match_distance_m': None,
            'nsi_reliable': None,
            'note': f'Error computing NSI enrichment: {str(e)}',
        }


# ═══════════════════════════════════════════════════════════════════════
# TOOL 9: Neighbor Quality
# ═══════════════════════════════════════════════════════════════════════
def compute_neighbor_quality(lat: float, lon: float,
                             dins_path: str,
                             radius_m: float = 100) -> Dict[str, Any]:
    """
    Analyze the quality/vulnerability of neighboring buildings.
    Uses DINS clean data with KDTree for spatial lookup.

    Args:
        lat, lon: WGS84 coordinates
        dins_path: Path to DINS clean CSV
        radius_m: Search radius in meters (default 100)

    Returns:
        {
            'neighbors_count': int,
            'neighbors_mean_year_built': float,
            'neighbors_pct_pre1997': float,
            'neighbors_pct_post2008': float,
            'neighbors_mean_vulnerability': float,
            'neighbors_pct_mobile_home': float,
            'survived_neighbors_mean_year': float,
            'destroyed_neighbors_mean_year': float,
        }
    """
    try:
        df, tree = _load_dins(dins_path)

        pt_rad = np.radians([lat, lon])
        radius_rad = radius_m / 6371000.0

        # Find all neighbors within radius
        indices = tree.query_ball_point(pt_rad, radius_rad)

        # Gather neighbor data, excluding self (within 1m)
        neighbors = []
        for idx in indices:
            row = df.iloc[idx]
            dist_m = _haversine_m(lat, lon, row['lat'], row['lon'])
            if dist_m < 1.0:
                continue  # skip self

            year = row.get('year_built', None)
            if isinstance(year, float) and pd.isna(year):
                year = None
            elif year is not None:
                year = int(year)

            st = row.get('structure_type', None)
            if isinstance(st, float) and pd.isna(st):
                st = None
            else:
                st = str(st).lower() if st is not None else None

            damage = row.get('damage', '')
            if isinstance(damage, float) and pd.isna(damage):
                damage = ''
            is_destroyed = 'destroyed' in str(damage).lower()

            vuln = row.get('vulnerability_score', None)
            if isinstance(vuln, float) and pd.isna(vuln):
                vuln = None

            neighbors.append({
                'year_built': year,
                'structure_type': st,
                'is_destroyed': is_destroyed,
                'vulnerability_score': vuln,
                'is_mobile': st is not None and 'mobile' in st,
            })

        n_count = len(neighbors)
        if n_count == 0:
            return {
                'neighbors_count': 0,
                'neighbors_mean_year_built': None,
                'neighbors_pct_pre1997': None,
                'neighbors_pct_post2008': None,
                'neighbors_mean_vulnerability': None,
                'neighbors_pct_mobile_home': None,
                'survived_neighbors_mean_year': None,
                'destroyed_neighbors_mean_year': None,
                'note': f'No neighbors within {radius_m}m',
            }

        # Year-built stats
        years = [n['year_built'] for n in neighbors if n['year_built'] is not None]
        mean_year = float(np.mean(years)) if years else None
        pct_pre1997 = sum(1 for y in years if y < 1997) / len(years) * 100 if years else None
        pct_post2008 = sum(1 for y in years if y >= 2008) / len(years) * 100 if years else None

        # Vulnerability stats
        vulns = [n['vulnerability_score'] for n in neighbors if n['vulnerability_score'] is not None]
        mean_vuln = float(np.mean(vulns)) if vulns else None

        # Mobile home percentage
        pct_mobile = sum(1 for n in neighbors if n['is_mobile']) / n_count * 100

        # Survived vs destroyed year analysis
        survived_years = [n['year_built'] for n in neighbors if not n['is_destroyed'] and n['year_built'] is not None]
        destroyed_years = [n['year_built'] for n in neighbors if n['is_destroyed'] and n['year_built'] is not None]

        survived_mean_year = float(np.mean(survived_years)) if survived_years else None
        destroyed_mean_year = float(np.mean(destroyed_years)) if destroyed_years else None

        return {
            'neighbors_count': n_count,
            'neighbors_mean_year_built': round(mean_year, 1) if mean_year is not None else None,
            'neighbors_pct_pre1997': round(pct_pre1997, 1) if pct_pre1997 is not None else None,
            'neighbors_pct_post2008': round(pct_post2008, 1) if pct_post2008 is not None else None,
            'neighbors_mean_vulnerability': round(mean_vuln, 3) if mean_vuln is not None else None,
            'neighbors_pct_mobile_home': round(pct_mobile, 1),
            'survived_neighbors_mean_year': round(survived_mean_year, 1) if survived_mean_year is not None else None,
            'destroyed_neighbors_mean_year': round(destroyed_mean_year, 1) if destroyed_mean_year is not None else None,
        }

    except Exception as e:
        return {
            'neighbors_count': None,
            'neighbors_mean_year_built': None,
            'neighbors_pct_pre1997': None,
            'neighbors_pct_post2008': None,
            'neighbors_mean_vulnerability': None,
            'neighbors_pct_mobile_home': None,
            'survived_neighbors_mean_year': None,
            'destroyed_neighbors_mean_year': None,
            'note': f'Error computing neighbor quality: {str(e)}',
        }
