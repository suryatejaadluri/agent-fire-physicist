"""
Advanced GIS Tools for Wildfire Building Damage Agent
=====================================================
Eleven additional geospatial analysis tools derived from existing data:
  - 5 DEM-derived: TPI, TWI, TRI, Solar Radiation Index, Curvature
  - 2 Road/Infrastructure: Distance to road, Distance to water
  - 3 Fire-specific: Cost-distance travel, Fuel connectivity, Fire exposure angle
  - 1 Neighborhood: Building density gradient

Each function takes (lat, lon) plus relevant data paths and returns a dict
of quantitative metrics. Errors return None values with a 'note' field.

Data is cached at module level (mirrors gis_tools.py pattern).
"""

import math
import os
import warnings
from functools import lru_cache
from typing import Dict, Optional, Any, Tuple, List

import numpy as np
import pandas as pd
import rasterio
from rasterio.warp import transform as rasterio_transform
from scipy.spatial import cKDTree
from shapely.geometry import Point, LineString, shape, mapping
from shapely.ops import nearest_points
import geopandas as gpd
import pyproj
import networkx as nx

warnings.filterwarnings("ignore", category=rasterio.errors.NotGeoreferencedWarning)

# ─── Module-level caches ──────────────────────────────────────────────
_raster_cache = {}
_df_cache = {}
_gdf_cache = {}
_kdtree_cache = {}
_osm_cache = {}

# Import the FUEL_MODELS table from gis_tools to avoid duplication
try:
    from src.tools.gis_tools import FUEL_MODELS
except ImportError:
    try:
        from gis_tools import FUEL_MODELS
    except ImportError:
        # Inline minimal version as fallback
        FUEL_MODELS = {}


# ═══════════════════════════════════════════════════════════════════════
# SHARED HELPERS (mirror gis_tools.py but independent caches)
# ═══════════════════════════════════════════════════════════════════════

def _haversine_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in meters between two WGS84 points."""
    R = 6371000.0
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


def _destination_point(lat, lon, bearing_deg, distance_m):
    """Compute destination point given start, bearing, and distance."""
    R = 6371000.0
    d = distance_m / R
    brng = math.radians(bearing_deg)
    phi1 = math.radians(lat)
    lam1 = math.radians(lon)
    phi2 = math.asin(math.sin(phi1) * math.cos(d) + math.cos(phi1) * math.sin(d) * math.cos(brng))
    lam2 = lam1 + math.atan2(math.sin(brng) * math.sin(d) * math.cos(phi1),
                              math.cos(d) - math.sin(phi1) * math.sin(phi2))
    return math.degrees(phi2), math.degrees(lam2)


def _open_raster(path):
    """Open a raster, caching the dataset handle."""
    if path not in _raster_cache:
        _raster_cache[path] = rasterio.open(path)
    return _raster_cache[path]


def _query_raster(path, lat, lon, window_size=0):
    """
    Query raster at (lat, lon). Returns value or window array.
    Handles CRS transformation automatically.
    """
    src = _open_raster(path)
    src_crs = src.crs
    if src_crs.to_epsg() not in (4326, 4269):
        xs, ys = rasterio_transform('EPSG:4326', src_crs, [lon], [lat])
        x, y = xs[0], ys[0]
    else:
        x, y = lon, lat

    row, col = src.index(x, y)
    if row < 0 or col < 0 or row >= src.height or col >= src.width:
        return None

    if window_size == 0:
        val = src.read(1, window=rasterio.windows.Window(col, row, 1, 1))
        return float(val[0, 0])
    else:
        w = window_size
        r_start = max(0, row - w)
        c_start = max(0, col - w)
        r_end = min(src.height, row + w + 1)
        c_end = min(src.width, col + w + 1)
        win = rasterio.windows.Window(c_start, r_start, c_end - c_start, r_end - r_start)
        arr = src.read(1, window=win).astype(float)
        nodata = src.nodata
        if nodata is not None:
            arr[arr == nodata] = np.nan
        return arr


def _get_raster_resolution_m(path):
    """Get approximate pixel resolution in meters."""
    src = _open_raster(path)
    if src.crs.to_epsg() in (4326, 4269):
        mid_lat = (src.bounds.top + src.bounds.bottom) / 2
        m_per_deg = 111320 * math.cos(math.radians(mid_lat))
        return abs(src.res[0]) * m_per_deg
    else:
        return abs(src.res[0])


def _load_fire_perimeter(path):
    """Load and cache fire perimeter as a unified geometry."""
    if path not in _gdf_cache:
        gdf = gpd.read_file(path)
        if gdf.crs and gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs(epsg=4326)
        _gdf_cache[path] = gdf.geometry.union_all()
    return _gdf_cache[path]


def _load_osm_graph(path):
    """Load and cache OSM road network graph."""
    if path not in _osm_cache:
        import osmnx as ox
        G = ox.load_graphml(path)
        _osm_cache[path] = G
    return _osm_cache[path]


def _load_osm_edges_gdf(path):
    """Load OSM edges as a GeoDataFrame (cached)."""
    cache_key = f"edges_gdf_{path}"
    if cache_key not in _gdf_cache:
        import osmnx as ox
        G = _load_osm_graph(path)
        edges = ox.graph_to_gdfs(G, nodes=False, edges=True)
        if edges.crs and edges.crs.to_epsg() != 4326:
            edges = edges.to_crs(epsg=4326)
        _gdf_cache[cache_key] = edges
    return _gdf_cache[cache_key]


def _load_dins(path):
    """Load DINS CSV, return (DataFrame, KDTree on lat/lon)."""
    cache_key = f"dins_{path}"
    if cache_key not in _df_cache:
        df = pd.read_csv(path)
        df.columns = [c.strip().lower() for c in df.columns]
        valid = df.dropna(subset=['lat', 'lon']).copy()
        coords = np.radians(valid[['lat', 'lon']].values)
        tree = cKDTree(coords)
        _df_cache[cache_key] = (valid, tree)
    return _df_cache[cache_key]


# ═══════════════════════════════════════════════════════════════════════
# TOOL 1: Topographic Position Index (TPI)
# ═══════════════════════════════════════════════════════════════════════
def compute_tpi(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    Topographic Position Index — is this building on a ridgetop, valley, or mid-slope?
    
    Compares center elevation to mean of surrounding cells at two scales:
    - 100m radius (~10 cells for 10m DEM)
    - 500m radius (~50 cells)
    
    TPI > 1σ = ridgetop (exposed to wind/embers)
    TPI < -1σ = valley (sheltered but may channel fire)
    
    Returns:
        tpi_100m, tpi_500m, position_class (ridgetop/valley/midslope/flat)
    """
    try:
        elev = _query_raster(dem_path, lat, lon)
        if elev is None:
            return {'tpi_100m': None, 'tpi_500m': None, 'position_class': None,
                    'note': 'Location outside DEM coverage'}

        cell_size = _get_raster_resolution_m(dem_path)

        # 100m radius window
        w100 = max(1, int(round(100.0 / cell_size)))
        arr100 = _query_raster(dem_path, lat, lon, window_size=w100)
        
        # 500m radius window
        w500 = max(1, int(round(500.0 / cell_size)))
        arr500 = _query_raster(dem_path, lat, lon, window_size=w500)

        if arr100 is None or arr500 is None:
            return {'tpi_100m': None, 'tpi_500m': None, 'position_class': None,
                    'note': 'Insufficient raster coverage for TPI windows'}

        # TPI = center elevation - mean of surrounding
        mean100 = np.nanmean(arr100)
        std100 = np.nanstd(arr100)
        tpi100 = elev - mean100

        mean500 = np.nanmean(arr500)
        std500 = np.nanstd(arr500)
        tpi500 = elev - mean500

        # Classification using the 500m scale (more meaningful for fire behavior)
        if std500 < 1.0:
            position = 'flat'
        elif tpi500 > std500:
            position = 'ridgetop'
        elif tpi500 < -std500:
            position = 'valley'
        else:
            position = 'midslope'

        return {
            'tpi_100m': round(float(tpi100), 2),
            'tpi_500m': round(float(tpi500), 2),
            'std_100m': round(float(std100), 2),
            'std_500m': round(float(std500), 2),
            'position_class': position,
        }

    except Exception as e:
        return {'tpi_100m': None, 'tpi_500m': None, 'position_class': None,
                'note': f'Error computing TPI: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 2: Topographic Wetness Index (TWI)
# ═══════════════════════════════════════════════════════════════════════
def compute_twi(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    Topographic Wetness Index — moisture proxy. Higher TWI = wetter = less flammable.
    
    Uses slope + curvature as proxy:
    TWI ≈ ln(contributing_area / tan(slope))
    Simplified: uses a flow accumulation proxy from local drainage area.
    
    Returns:
        twi_value, wetness_class (dry/moderate/wet)
    """
    try:
        elev = _query_raster(dem_path, lat, lon)
        if elev is None:
            return {'twi_value': None, 'wetness_class': None,
                    'note': 'Location outside DEM coverage'}

        cell_size = _get_raster_resolution_m(dem_path)
        
        # Read a neighborhood for slope and flow accumulation proxy
        # Use ~200m radius for flow estimation
        w = max(5, int(round(200.0 / cell_size)))
        arr = _query_raster(dem_path, lat, lon, window_size=w)
        if arr is None or arr.size < 9:
            return {'twi_value': None, 'wetness_class': None,
                    'note': 'Insufficient neighborhood for TWI'}

        center_r, center_c = arr.shape[0] // 2, arr.shape[1] // 2
        center_elev = arr[center_r, center_c]
        if np.isnan(center_elev):
            center_elev = elev

        # Compute slope at center using 3x3 Horn's method
        if arr.shape[0] >= 3 and arr.shape[1] >= 3:
            z = arr[center_r-1:center_r+2, center_c-1:center_c+2]
            z = np.where(np.isnan(z), center_elev, z)
            dzdx = ((z[0,2]+2*z[1,2]+z[2,2])-(z[0,0]+2*z[1,0]+z[2,0]))/(8*cell_size)
            dzdy = ((z[2,0]+2*z[2,1]+z[2,2])-(z[0,0]+2*z[0,1]+z[0,2]))/(8*cell_size)
            slope_rad = math.atan(math.sqrt(dzdx**2 + dzdy**2))
        else:
            slope_rad = 0.01

        # Proxy for contributing area: count cells in neighborhood that are higher
        # (they could drain toward this cell)
        higher_cells = np.nansum(arr > center_elev)
        total_valid = np.nansum(~np.isnan(arr))
        
        # Contributing area proxy = number of higher cells * cell_area
        cell_area = cell_size * cell_size
        contributing_area = max(cell_area, higher_cells * cell_area)

        # TWI = ln(a / tan(β))
        tan_slope = max(math.tan(slope_rad), 0.001)  # avoid division by zero
        twi = math.log(contributing_area / tan_slope)

        # Classify: typical TWI ranges 2-20
        # < 6 = dry, 6-10 = moderate, > 10 = wet
        if twi < 6:
            wetness = 'dry'
        elif twi < 10:
            wetness = 'moderate'
        else:
            wetness = 'wet'

        return {
            'twi_value': round(float(twi), 2),
            'slope_degrees': round(math.degrees(slope_rad), 2),
            'contributing_area_m2': round(float(contributing_area), 0),
            'wetness_class': wetness,
        }

    except Exception as e:
        return {'twi_value': None, 'wetness_class': None,
                'note': f'Error computing TWI: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 3: Terrain Ruggedness Index (TRI)
# ═══════════════════════════════════════════════════════════════════════
def compute_terrain_ruggedness(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    TRI — rough terrain creates micro-refugia (sheltered pockets).
    
    TRI = mean absolute difference between center cell and 8 neighbors.
    
    Returns:
        tri_value, ruggedness_class (smooth/moderate/rough)
    """
    try:
        # Read 3x3 window
        arr = _query_raster(dem_path, lat, lon, window_size=1)
        if arr is None or arr.shape[0] < 3 or arr.shape[1] < 3:
            return {'tri_value': None, 'ruggedness_class': None,
                    'note': 'Insufficient neighborhood for TRI'}

        center = arr[1, 1]
        if np.isnan(center):
            return {'tri_value': None, 'ruggedness_class': None,
                    'note': 'NoData at center pixel'}

        # Replace NaN with center for edge handling
        arr_filled = np.where(np.isnan(arr), center, arr)

        # TRI = mean of |neighbor - center| for all 8 neighbors
        diffs = []
        for r in range(3):
            for c in range(3):
                if r == 1 and c == 1:
                    continue
                diffs.append(abs(arr_filled[r, c] - center))
        
        tri = np.mean(diffs)

        # Also compute at larger scale (5x5) for macro ruggedness
        arr_5x5 = _query_raster(dem_path, lat, lon, window_size=2)
        tri_macro = None
        if arr_5x5 is not None and arr_5x5.shape[0] >= 5 and arr_5x5.shape[1] >= 5:
            center5 = arr_5x5[2, 2]
            if not np.isnan(center5):
                arr5_filled = np.where(np.isnan(arr_5x5), center5, arr_5x5)
                diffs5 = []
                for r in range(5):
                    for c in range(5):
                        if r == 2 and c == 2:
                            continue
                        diffs5.append(abs(arr5_filled[r, c] - center5))
                tri_macro = float(np.mean(diffs5))

        # Classification (for 10m DEM):
        # < 2m = smooth, 2-5m = moderate, > 5m = rough
        if tri < 2.0:
            ruggedness = 'smooth'
        elif tri < 5.0:
            ruggedness = 'moderate'
        else:
            ruggedness = 'rough'

        result = {
            'tri_value': round(float(tri), 3),
            'ruggedness_class': ruggedness,
        }
        if tri_macro is not None:
            result['tri_macro_5x5'] = round(tri_macro, 3)

        return result

    except Exception as e:
        return {'tri_value': None, 'ruggedness_class': None,
                'note': f'Error computing TRI: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 4: Solar Radiation Index (SRI)
# ═══════════════════════════════════════════════════════════════════════
def compute_solar_radiation_index(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    Solar Radiation Index — south/southwest facing slopes are drier, more fire-prone.
    
    SRI = cos(aspect - 225°) × sin(slope)
    225° = SSW (max solar exposure in Northern Hemisphere at Camp Fire latitude)
    
    Returns:
        sri_value (-1 to 1), exposure_class (high_solar/moderate/low_solar)
    """
    try:
        arr = _query_raster(dem_path, lat, lon, window_size=1)
        if arr is None or arr.shape[0] < 3 or arr.shape[1] < 3:
            return {'sri_value': None, 'aspect_degrees': None, 'slope_degrees': None,
                    'exposure_class': None,
                    'note': 'Insufficient neighborhood for SRI'}

        cell_size = _get_raster_resolution_m(dem_path)
        center = arr[1, 1]
        if np.isnan(center):
            elev = _query_raster(dem_path, lat, lon)
            center = elev if elev is not None else 0
        
        z = np.where(np.isnan(arr), center, arr)

        # Horn's method for slope and aspect
        dzdx = ((z[0,2]+2*z[1,2]+z[2,2])-(z[0,0]+2*z[1,0]+z[2,0]))/(8*cell_size)
        dzdy = ((z[2,0]+2*z[2,1]+z[2,2])-(z[0,0]+2*z[0,1]+z[0,2]))/(8*cell_size)

        slope_rad = math.atan(math.sqrt(dzdx**2 + dzdy**2))
        slope_deg = math.degrees(slope_rad)

        aspect_rad = math.atan2(-dzdx, dzdy)
        aspect_deg = (math.degrees(aspect_rad) + 360) % 360

        # SRI = cos(aspect - 225) * sin(slope)
        # Peaks when slope faces SSW (225°) and slope is steep
        sri = math.cos(math.radians(aspect_deg - 225)) * math.sin(slope_rad)

        # For nearly flat terrain, SRI is meaningless
        if slope_deg < 2.0:
            exposure = 'flat_neutral'
            sri = 0.0
        elif sri > 0.3:
            exposure = 'high_solar'
        elif sri > 0.0:
            exposure = 'moderate_solar'
        elif sri > -0.3:
            exposure = 'moderate_shade'
        else:
            exposure = 'low_solar'

        return {
            'sri_value': round(float(sri), 4),
            'aspect_degrees': round(float(aspect_deg), 1),
            'slope_degrees': round(float(slope_deg), 2),
            'exposure_class': exposure,
        }

    except Exception as e:
        return {'sri_value': None, 'exposure_class': None,
                'note': f'Error computing SRI: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 5: Curvature (Plan + Profile)
# ═══════════════════════════════════════════════════════════════════════
def compute_curvature(lat: float, lon: float, dem_path: str) -> Dict[str, Any]:
    """
    Plan and profile curvature from DEM.
    
    Plan curvature: perpendicular to slope direction (convergent/divergent flow)
    Profile curvature: parallel to slope direction (acceleration/deceleration)
    
    Concave (negative plan) = collects moisture, sheltered
    Convex (positive plan) = sheds moisture, exposed
    
    Returns:
        plan_curvature, profile_curvature, form_class (concave/convex/flat)
    """
    try:
        arr = _query_raster(dem_path, lat, lon, window_size=1)
        if arr is None or arr.shape[0] < 3 or arr.shape[1] < 3:
            return {'plan_curvature': None, 'profile_curvature': None,
                    'form_class': None,
                    'note': 'Insufficient neighborhood for curvature'}

        cell_size = _get_raster_resolution_m(dem_path)
        center = arr[1, 1]
        if np.isnan(center):
            return {'plan_curvature': None, 'profile_curvature': None,
                    'form_class': None, 'note': 'NoData at center pixel'}

        z = np.where(np.isnan(arr), center, arr)
        cs = cell_size

        # Second-order partial derivatives (Zevenbergen-Thorne 1987)
        # Using the 3x3 grid z:
        #   z[0,0]=z1  z[0,1]=z2  z[0,2]=z3
        #   z[1,0]=z4  z[1,1]=z5  z[1,2]=z6
        #   z[2,0]=z7  z[2,1]=z8  z[2,2]=z9
        z1, z2, z3 = z[0, 0], z[0, 1], z[0, 2]
        z4, z5, z6 = z[1, 0], z[1, 1], z[1, 2]
        z7, z8, z9 = z[2, 0], z[2, 1], z[2, 2]

        # First derivatives
        p = (z6 - z4) / (2 * cs)  # dz/dx
        q = (z2 - z8) / (2 * cs)  # dz/dy (note: row 0 is north)

        # Second derivatives
        r = (z6 - 2*z5 + z4) / (cs**2)  # d2z/dx2
        s = (z1 - z3 - z7 + z9) / (4 * cs**2)  # d2z/dxdy
        t = (z2 - 2*z5 + z8) / (cs**2)  # d2z/dy2

        # Plan curvature (curvature of contour lines)
        denom = (p**2 + q**2)
        if denom < 1e-10:
            plan_curv = 0.0
            prof_curv = 0.0
        else:
            plan_curv = -(r*q**2 - 2*s*p*q + t*p**2) / (denom**1.5)
            # Profile curvature (curvature in slope direction)
            prof_curv = -(r*p**2 + 2*s*p*q + t*q**2) / (denom * math.sqrt(1 + denom))

        # Classification
        # Plan curvature: negative = convergent (concave), positive = divergent (convex)
        threshold = 0.5 / (100.0)  # units are 1/m, typical threshold ~0.005
        if abs(plan_curv) < threshold:
            form = 'flat'
        elif plan_curv < -threshold:
            form = 'concave'
        else:
            form = 'convex'

        return {
            'plan_curvature': round(float(plan_curv), 6),
            'profile_curvature': round(float(prof_curv), 6),
            'form_class': form,
            'note_units': 'Curvature in 1/m. Negative plan = convergent (concave/sheltered).',
        }

    except Exception as e:
        return {'plan_curvature': None, 'profile_curvature': None,
                'form_class': None,
                'note': f'Error computing curvature: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 6: Distance to Road
# ═══════════════════════════════════════════════════════════════════════
def compute_distance_to_road(lat: float, lon: float, osm_path: str) -> Dict[str, Any]:
    """
    Distance to nearest road — roads are fuel breaks + access routes.
    
    Uses OSM road network edges to find the nearest road segment.
    
    Returns:
        distance_to_road_m, nearest_road_type, road_is_paved
    """
    try:
        edges = _load_osm_edges_gdf(osm_path)
        pt = Point(lon, lat)

        # Use a spatial index for efficiency if available
        # Otherwise brute-force nearest on the geometry column
        # For speed, first filter to a bounding box ~2km around the point
        buf_deg = 0.02  # ~2km
        bbox_mask = (
            (edges.geometry.bounds['minx'] < lon + buf_deg) &
            (edges.geometry.bounds['maxx'] > lon - buf_deg) &
            (edges.geometry.bounds['miny'] < lat + buf_deg) &
            (edges.geometry.bounds['maxy'] > lat - buf_deg)
        )
        nearby = edges[bbox_mask]

        if len(nearby) == 0:
            # Expand search
            buf_deg = 0.1
            bbox_mask = (
                (edges.geometry.bounds['minx'] < lon + buf_deg) &
                (edges.geometry.bounds['maxx'] > lon - buf_deg) &
                (edges.geometry.bounds['miny'] < lat + buf_deg) &
                (edges.geometry.bounds['maxy'] > lat - buf_deg)
            )
            nearby = edges[bbox_mask]

        if len(nearby) == 0:
            return {'distance_to_road_m': None, 'nearest_road_type': None,
                    'road_is_paved': None,
                    'note': 'No roads found within search radius'}

        # Find nearest edge
        distances = nearby.geometry.distance(pt)
        nearest_idx = distances.idxmin()
        nearest_edge = nearby.loc[nearest_idx]
        nearest_geom = nearest_edge.geometry

        # Compute actual geodesic distance
        nearest_pt_on_road = nearest_geom.interpolate(nearest_geom.project(pt))
        dist_m = _haversine_m(lat, lon, nearest_pt_on_road.y, nearest_pt_on_road.x)

        # Get road type
        highway_type = nearest_edge.get('highway', 'unknown')
        if isinstance(highway_type, list):
            highway_type = highway_type[0] if highway_type else 'unknown'

        # Determine if paved
        surface = nearest_edge.get('surface', '')
        if isinstance(surface, list):
            surface = surface[0] if surface else ''
        
        paved_types = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary',
                       'motorway_link', 'trunk_link', 'primary_link', 'secondary_link'}
        unpaved_surfaces = {'unpaved', 'gravel', 'dirt', 'grass', 'sand', 'mud'}
        
        if surface and isinstance(surface, str):
            is_paved = surface.lower() not in unpaved_surfaces
        else:
            is_paved = highway_type in paved_types or highway_type in {'residential', 'service'}

        road_name = nearest_edge.get('name', 'unnamed')
        if isinstance(road_name, list):
            road_name = road_name[0] if road_name else 'unnamed'

        return {
            'distance_to_road_m': round(float(dist_m), 1),
            'nearest_road_type': str(highway_type),
            'nearest_road_name': str(road_name) if road_name else 'unnamed',
            'road_is_paved': bool(is_paved),
        }

    except Exception as e:
        return {'distance_to_road_m': None, 'nearest_road_type': None,
                'road_is_paved': None,
                'note': f'Error computing distance to road: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 7: Distance to Water
# ═══════════════════════════════════════════════════════════════════════
def compute_distance_to_water(lat: float, lon: float, osm_path: str) -> Dict[str, Any]:
    """
    Distance to nearest water body — natural firebreak + suppression water.
    
    Extracts water features from the raw OSM XML file if available,
    otherwise falls back to TWI-based wetness estimate.
    
    Returns:
        distance_to_water_m, water_type (river/lake/pond/stream/none)
    """
    try:
        # Try to find and parse the raw OSM file for water features
        osm_dir = os.path.dirname(osm_path)
        osm_raw = os.path.join(osm_dir, 'camp_fire.osm')
        
        water_points = []
        
        if os.path.exists(osm_raw):
            # Parse OSM XML for water features efficiently
            import xml.etree.ElementTree as ET
            
            # Collect node coordinates
            nodes = {}
            water_ways = []
            current_way = None
            current_tags = {}
            current_nds = []
            
            # Stream-parse for memory efficiency
            for event, elem in ET.iterparse(osm_raw, events=('end',)):
                if elem.tag == 'node':
                    node_id = elem.get('id')
                    nlat = elem.get('lat')
                    nlon = elem.get('lon')
                    if node_id and nlat and nlon:
                        nodes[node_id] = (float(nlat), float(nlon))
                    # Check if node has water tags
                    for tag in elem.findall('tag'):
                        k = tag.get('k', '')
                        v = tag.get('v', '')
                        if k == 'natural' and v in ('water', 'spring'):
                            water_points.append({
                                'lat': float(nlat), 'lon': float(nlon),
                                'type': v
                            })
                        elif k == 'waterway':
                            water_points.append({
                                'lat': float(nlat), 'lon': float(nlon),
                                'type': v
                            })
                    elem.clear()
                elif elem.tag == 'way':
                    tags = {}
                    nds = []
                    for tag in elem.findall('tag'):
                        tags[tag.get('k', '')] = tag.get('v', '')
                    for nd in elem.findall('nd'):
                        nds.append(nd.get('ref'))
                    
                    water_type = None
                    if tags.get('natural') == 'water':
                        water_type = tags.get('water', 'water')
                    elif tags.get('waterway'):
                        water_type = tags.get('waterway')
                    elif tags.get('landuse') == 'reservoir':
                        water_type = 'reservoir'
                    
                    if water_type:
                        # Get centroid from way nodes
                        lats, lons = [], []
                        for nd_id in nds:
                            if nd_id in nodes:
                                nlat, nlon = nodes[nd_id]
                                lats.append(nlat)
                                lons.append(nlon)
                        if lats:
                            # Use multiple points along the way
                            step = max(1, len(lats) // 5)
                            for i in range(0, len(lats), step):
                                water_points.append({
                                    'lat': lats[i], 'lon': lons[i],
                                    'type': water_type
                                })
                    elem.clear()

        if water_points:
            # Find nearest water feature
            min_dist = float('inf')
            nearest_type = 'none'
            
            for wp in water_points:
                d = _haversine_m(lat, lon, wp['lat'], wp['lon'])
                if d < min_dist:
                    min_dist = d
                    nearest_type = wp['type']
            
            return {
                'distance_to_water_m': round(float(min_dist), 1),
                'water_type': nearest_type,
                'water_features_found': len(water_points),
            }
        else:
            return {
                'distance_to_water_m': None,
                'water_type': 'none',
                'water_features_found': 0,
                'note': 'No water features found in OSM data. Distance to water unavailable.',
            }

    except Exception as e:
        return {'distance_to_water_m': None, 'water_type': 'none',
                'note': f'Error computing distance to water: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 8: Cost-Distance Fire Travel Time
# ═══════════════════════════════════════════════════════════════════════
def compute_cost_distance_fire_travel(lat: float, lon: float,
                                       dem_path: str, landfire_path: str,
                                       fire_perimeter_path: str,
                                       wind_speed: float = 45.0,
                                       wind_dir: float = 45.0) -> Dict[str, Any]:
    """
    Cost-distance fire travel time — how long for fire to reach this building
    from the nearest perimeter edge through actual fuel + terrain.
    
    Simplified straight-line approach:
    - Sample points from nearest fire perimeter to building
    - At each step, compute spread rate from fuel + slope + wind
    - Accumulate travel time
    
    Wind defaults: Camp Fire peak (45 km/h from NE = 45°).
    
    Returns:
        fire_travel_time_min, avg_spread_rate, path_length_m,
        fire_arrival_intensity
    """
    try:
        # Find nearest perimeter point
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)
        boundary = perimeter.boundary
        nearest_on_boundary, _ = nearest_points(boundary, pt)
        
        fire_lat, fire_lon = nearest_on_boundary.y, nearest_on_boundary.x
        
        # Total path distance
        total_dist = _haversine_m(lat, lon, fire_lat, fire_lon)
        
        if total_dist < 10:
            return {
                'fire_travel_time_min': 0.0,
                'avg_spread_rate_m_per_min': None,
                'path_length_m': round(total_dist, 1),
                'fire_arrival_intensity': 'at_perimeter',
                'note': 'Building is at the fire perimeter edge',
            }

        # Sample points along the path from fire perimeter to building
        n_samples = max(10, int(total_dist / 30))  # sample every ~30m
        n_samples = min(n_samples, 200)  # cap for performance
        
        bearing = _bearing_deg(fire_lat, fire_lon, lat, lon)
        step_dist = total_dist / n_samples
        
        cumulative_time = 0.0
        spread_rates = []
        flame_lengths = []
        
        for i in range(n_samples):
            frac = i / n_samples
            sample_lat = fire_lat + frac * (lat - fire_lat)
            sample_lon = fire_lon + frac * (lon - fire_lon)
            
            # Get fuel model at this sample point
            fuel_code = _query_raster(landfire_path, sample_lat, sample_lon)
            if fuel_code is not None:
                fuel_code = int(round(fuel_code))
                model = FUEL_MODELS.get(fuel_code, None)
            else:
                model = None

            # Base spread rate (m/min)
            if model and model.get('spread', 0) > 0:
                base_spread = model['spread']
                flame = model.get('flame', 0)
            else:
                # Urban/water/bare ground — fire has to cross this somehow
                # Use a very slow rate (ember spotting effectively)
                base_spread = 0.5  # very slow crossing of non-fuel
                flame = 0

            # Slope effect
            elev_here = _query_raster(dem_path, sample_lat, sample_lon)
            if i < n_samples - 1:
                next_lat = fire_lat + (i + 1) / n_samples * (lat - fire_lat)
                next_lon = fire_lon + (i + 1) / n_samples * (lon - fire_lon)
                elev_next = _query_raster(dem_path, next_lat, next_lon)
            else:
                elev_next = elev_here

            if elev_here is not None and elev_next is not None:
                rise = elev_next - elev_here
                # Slope in degrees over the step distance
                slope_deg = math.degrees(math.atan2(abs(rise), step_dist))
                if rise > 0:
                    # Uphill: fire spreads faster
                    slope_factor = 2 ** (slope_deg / 10.0)
                else:
                    # Downhill: fire spreads slower
                    slope_factor = 0.5 ** (slope_deg / 10.0)
            else:
                slope_factor = 1.0

            # Wind effect
            # Wind pushes fire in direction (wind_dir + 180) % 360
            wind_push = (wind_dir + 180) % 360
            # Alignment between fire travel direction and wind push
            angle_diff = abs(bearing - wind_push)
            if angle_diff > 180:
                angle_diff = 360 - angle_diff
            wind_alignment = math.cos(math.radians(angle_diff))
            wind_factor = 1.0 + max(0, wind_alignment) * (wind_speed / 40.0)

            # Effective spread rate
            effective_spread = base_spread * slope_factor * wind_factor
            effective_spread = max(effective_spread, 0.1)  # minimum 0.1 m/min
            
            # Time for this step
            step_time = step_dist / effective_spread
            cumulative_time += step_time
            spread_rates.append(effective_spread)
            flame_lengths.append(flame)

        avg_spread = np.mean(spread_rates) if spread_rates else 0
        avg_flame = np.mean(flame_lengths) if flame_lengths else 0

        # Classify arrival intensity based on average flame length and spread rate
        if avg_flame > 2.0 and avg_spread > 5.0:
            intensity = 'extreme'
        elif avg_flame > 1.0 or avg_spread > 3.0:
            intensity = 'high'
        elif avg_flame > 0.5 or avg_spread > 1.5:
            intensity = 'moderate'
        else:
            intensity = 'low'

        return {
            'fire_travel_time_min': round(float(cumulative_time), 1),
            'avg_spread_rate_m_per_min': round(float(avg_spread), 2),
            'path_length_m': round(float(total_dist), 1),
            'fire_arrival_intensity': intensity,
            'avg_flame_length_m': round(float(avg_flame), 2),
            'n_samples': n_samples,
            'note': 'Simplified straight-line path from nearest perimeter, not full raster cost-distance.',
        }

    except Exception as e:
        return {'fire_travel_time_min': None, 'avg_spread_rate_m_per_min': None,
                'path_length_m': None, 'fire_arrival_intensity': None,
                'note': f'Error computing fire travel time: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 9: Fuel Connectivity
# ═══════════════════════════════════════════════════════════════════════
def compute_fuel_connectivity(lat: float, lon: float,
                               landfire_path: str, osm_path: str,
                               fire_perimeter_path: str) -> Dict[str, Any]:
    """
    Is there a continuous fuel path from fire to building, or do roads/clearings break it?
    
    - Draw a line from nearest fire perimeter point to building
    - Sample LANDFIRE fuel model along the line every 10m
    - Count non-burnable samples (NB1/urban, water, bare ground)
    - Check if OSM roads cross the path
    
    Returns:
        fuel_continuity_pct, num_road_crossings, num_fuel_breaks, has_continuous_path
    """
    try:
        # Find nearest fire perimeter point
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)
        boundary = perimeter.boundary
        nearest_on_boundary, _ = nearest_points(boundary, pt)
        
        fire_lat, fire_lon = nearest_on_boundary.y, nearest_on_boundary.x
        total_dist = _haversine_m(lat, lon, fire_lat, fire_lon)

        if total_dist < 10:
            return {
                'fuel_continuity_pct': 100.0,
                'num_road_crossings': 0,
                'num_fuel_breaks': 0,
                'has_continuous_path': True,
                'path_length_m': round(total_dist, 1),
                'note': 'Building at perimeter edge',
            }

        # Non-burnable fuel codes
        non_burnable = {91, 92, 93, 98, 99}  # NB1-NB9

        # Sample fuel model every ~10m along the path
        n_samples = max(5, int(total_dist / 10))
        n_samples = min(n_samples, 500)
        
        burnable_count = 0
        non_burnable_count = 0
        fuel_break_runs = 0
        in_break = False
        fuel_types_along_path = []
        
        for i in range(n_samples):
            frac = i / n_samples
            sample_lat = fire_lat + frac * (lat - fire_lat)
            sample_lon = fire_lon + frac * (lon - fire_lon)
            
            fuel_code = _query_raster(landfire_path, sample_lat, sample_lon)
            if fuel_code is not None:
                fuel_code = int(round(fuel_code))
                if fuel_code in non_burnable:
                    non_burnable_count += 1
                    if not in_break:
                        fuel_break_runs += 1
                        in_break = True
                else:
                    burnable_count += 1
                    in_break = False
                fuel_types_along_path.append(fuel_code)
            else:
                # Outside coverage = unknown, count as break
                non_burnable_count += 1
                if not in_break:
                    fuel_break_runs += 1
                    in_break = True

        total_sampled = burnable_count + non_burnable_count
        fuel_continuity = (burnable_count / total_sampled * 100) if total_sampled > 0 else 0

        # Check for road crossings along the path
        num_road_crossings = 0
        try:
            edges = _load_osm_edges_gdf(osm_path)
            path_line = LineString([
                (fire_lon, fire_lat),
                (lon, lat)
            ])
            # Buffer the path line slightly for intersection
            nearby_edges = edges[edges.intersects(path_line)]
            num_road_crossings = len(nearby_edges)
        except Exception:
            pass  # Road crossing check is optional

        # Has continuous path: >80% burnable AND fewer than 3 major breaks
        has_continuous = fuel_continuity > 80 and fuel_break_runs < 3

        # Count unique fuel types
        unique_fuels = list(set(fuel_types_along_path))

        return {
            'fuel_continuity_pct': round(float(fuel_continuity), 1),
            'num_road_crossings': int(num_road_crossings),
            'num_fuel_breaks': int(fuel_break_runs),
            'has_continuous_path': bool(has_continuous),
            'path_length_m': round(float(total_dist), 1),
            'burnable_samples': int(burnable_count),
            'total_samples': int(total_sampled),
            'unique_fuel_codes': unique_fuels[:10],  # first 10
        }

    except Exception as e:
        return {'fuel_continuity_pct': None, 'num_road_crossings': None,
                'num_fuel_breaks': None, 'has_continuous_path': None,
                'note': f'Error computing fuel connectivity: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 10: Fire Exposure Angle
# ═══════════════════════════════════════════════════════════════════════
def compute_fire_exposure_angle(lat: float, lon: float,
                                 fire_perimeter_path: str) -> Dict[str, Any]:
    """
    What fraction of the building's surroundings face the fire?
    
    Sample 36 directions (every 10°) from building.
    For each direction, check distance to fire perimeter boundary.
    A building surrounded on 3 sides (270°) is more exposed than one facing
    fire on 1 side (90°).
    
    Returns:
        fire_arc_degrees, exposure_fraction (0-1), exposed_directions
    """
    try:
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)
        inside = perimeter.contains(pt)
        boundary = perimeter.boundary

        # Sample 36 directions at multiple distances
        directions_exposed = []
        directions_detail = {}
        
        # Check distances: 100m, 500m, 1000m, 2000m
        check_distances = [100, 500, 1000, 2000]
        
        for angle in range(0, 360, 10):
            exposed = False
            for check_dist in check_distances:
                dest_lat, dest_lon = _destination_point(lat, lon, angle, check_dist)
                dest_pt = Point(dest_lon, dest_lat)
                
                if inside:
                    # If building is inside perimeter, check if ray hits perimeter boundary
                    # (i.e., fire is in that direction)
                    ray = LineString([(lon, lat), (dest_lon, dest_lat)])
                    if ray.intersects(boundary):
                        exposed = True
                        break
                    # If inside and ray doesn't hit boundary at this distance,
                    # fire is all around at short range
                    if check_dist >= 2000:
                        exposed = True  # fire is surrounding
                else:
                    # If outside, check if the destination point is inside fire perimeter
                    if perimeter.contains(dest_pt):
                        exposed = True
                        break
                    # Or if the ray crosses the perimeter boundary
                    ray = LineString([(lon, lat), (dest_lon, dest_lat)])
                    if ray.intersects(boundary):
                        exposed = True
                        break

            if exposed:
                directions_exposed.append(angle)
                directions_detail[angle] = True

        fire_arc = len(directions_exposed) * 10  # each direction covers 10°
        exposure_fraction = len(directions_exposed) / 36.0

        # If inside perimeter, check more carefully
        if inside:
            # Building inside perimeter gets full exposure assessment
            # Use nearest perimeter distance to determine effective arc
            nearest_on_boundary, _ = nearest_points(boundary, pt)
            dist_to_edge = _haversine_m(lat, lon, nearest_on_boundary.y, nearest_on_boundary.x)
        else:
            dist_to_edge = None

        # Cardinal direction summary
        cardinal = {'N': False, 'NE': False, 'E': False, 'SE': False,
                     'S': False, 'SW': False, 'W': False, 'NW': False}
        cardinal_ranges = {
            'N': (337.5, 22.5), 'NE': (22.5, 67.5), 'E': (67.5, 112.5),
            'SE': (112.5, 157.5), 'S': (157.5, 202.5), 'SW': (202.5, 247.5),
            'W': (247.5, 292.5), 'NW': (292.5, 337.5)
        }
        for d_name, (lo, hi) in cardinal_ranges.items():
            for angle in directions_exposed:
                if d_name == 'N':
                    if angle >= 337.5 or angle < 22.5:
                        cardinal[d_name] = True
                elif lo <= angle < hi:
                    cardinal[d_name] = True

        exposed_cardinals = [d for d, v in cardinal.items() if v]

        return {
            'fire_arc_degrees': int(fire_arc),
            'exposure_fraction': round(float(exposure_fraction), 3),
            'exposed_directions': exposed_cardinals,
            'is_inside_perimeter': bool(inside),
            'distance_to_perimeter_m': round(float(dist_to_edge), 1) if dist_to_edge else None,
        }

    except Exception as e:
        return {'fire_arc_degrees': None, 'exposure_fraction': None,
                'exposed_directions': None,
                'note': f'Error computing fire exposure angle: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# TOOL 11: Building Density Gradient
# ═══════════════════════════════════════════════════════════════════════
def compute_building_density_gradient(lat: float, lon: float,
                                       dins_path: str,
                                       fire_perimeter_path: str) -> Dict[str, Any]:
    """
    Is building density increasing or decreasing toward the fire?
    
    Compute density in 4 quadrants around the building (toward fire, away,
    left, right). Higher density toward fire = more building-to-building
    cascade fuel approaching.
    
    Returns:
        density_toward_fire, density_away, density_gradient,
        total_buildings_300m, buildings_toward_fire
    """
    try:
        # Load DINS data
        dins_df, dins_tree = _load_dins(dins_path)
        
        # Find direction to fire
        perimeter = _load_fire_perimeter(fire_perimeter_path)
        pt = Point(lon, lat)
        boundary = perimeter.boundary
        nearest_on_boundary, _ = nearest_points(boundary, pt)
        
        fire_bearing = _bearing_deg(lat, lon, nearest_on_boundary.y, nearest_on_boundary.x)
        
        # Find all buildings within 300m
        search_radius_rad = 300.0 / 6371000.0
        point_rad = np.radians([lat, lon])
        indices = dins_tree.query_ball_point(point_rad, search_radius_rad)
        
        if len(indices) < 2:
            return {
                'density_toward_fire': 0,
                'density_away_from_fire': 0,
                'density_gradient': 0.0,
                'total_buildings_300m': len(indices),
                'buildings_toward_fire': 0,
                'buildings_away_from_fire': 0,
                'note': 'Too few buildings nearby for density analysis',
            }

        nearby = dins_df.iloc[indices]
        
        # Classify each nearby building into quadrants relative to fire direction
        toward_fire = 0  # within ±90° of fire bearing
        away_from_fire = 0  # opposite
        
        destroyed_toward = 0
        destroyed_away = 0
        
        for _, bldg in nearby.iterrows():
            bldg_bearing = _bearing_deg(lat, lon, bldg['lat'], bldg['lon'])
            angle_diff = abs(bldg_bearing - fire_bearing)
            if angle_diff > 180:
                angle_diff = 360 - angle_diff
            
            dist = _haversine_m(lat, lon, bldg['lat'], bldg['lon'])
            if dist < 5:
                continue  # skip self
            
            is_destroyed = False
            if 'damage_score' in bldg.index:
                is_destroyed = bldg['damage_score'] >= 3
            elif 'is_destroyed' in bldg.index:
                is_destroyed = bool(bldg['is_destroyed'])
            
            if angle_diff < 90:
                toward_fire += 1
                if is_destroyed:
                    destroyed_toward += 1
            else:
                away_from_fire += 1
                if is_destroyed:
                    destroyed_away += 1

        # Density gradient: positive means more buildings toward fire (bad)
        total_counted = toward_fire + away_from_fire
        if total_counted > 0:
            gradient = (toward_fire - away_from_fire) / total_counted
        else:
            gradient = 0.0

        return {
            'density_toward_fire': int(toward_fire),
            'density_away_from_fire': int(away_from_fire),
            'density_gradient': round(float(gradient), 3),
            'total_buildings_300m': len(indices),
            'destroyed_toward_fire': int(destroyed_toward),
            'destroyed_away_from_fire': int(destroyed_away),
            'fire_bearing_deg': round(float(fire_bearing), 1),
        }

    except Exception as e:
        return {'density_toward_fire': None, 'density_away_from_fire': None,
                'density_gradient': None, 'total_buildings_300m': None,
                'note': f'Error computing building density gradient: {str(e)}'}


# ═══════════════════════════════════════════════════════════════════════
# CONVENIENCE: Compute all advanced features
# ═══════════════════════════════════════════════════════════════════════
def compute_all_advanced_features(lat: float, lon: float,
                                   dem_path: str,
                                   landfire_path: str,
                                   fire_perimeter_path: str,
                                   osm_path: str,
                                   dins_path: str,
                                   wind_speed: float = 45.0,
                                   wind_dir: float = 45.0) -> Dict[str, Any]:
    """
    Compute ALL advanced features for a single building.
    
    Returns a dict with keys for each tool's output.
    """
    results = {}
    
    # DEM-derived (Tools 1-5)
    results['tpi'] = compute_tpi(lat, lon, dem_path)
    results['twi'] = compute_twi(lat, lon, dem_path)
    results['terrain_ruggedness'] = compute_terrain_ruggedness(lat, lon, dem_path)
    results['solar_radiation'] = compute_solar_radiation_index(lat, lon, dem_path)
    results['curvature'] = compute_curvature(lat, lon, dem_path)
    
    # Road/Infrastructure (Tools 6-7)
    results['distance_to_road'] = compute_distance_to_road(lat, lon, osm_path)
    results['distance_to_water'] = compute_distance_to_water(lat, lon, osm_path)
    
    # Fire-specific (Tools 8-10)
    results['fire_travel_time'] = compute_cost_distance_fire_travel(
        lat, lon, dem_path, landfire_path, fire_perimeter_path,
        wind_speed, wind_dir
    )
    results['fuel_connectivity'] = compute_fuel_connectivity(
        lat, lon, landfire_path, osm_path, fire_perimeter_path
    )
    results['fire_exposure_angle'] = compute_fire_exposure_angle(
        lat, lon, fire_perimeter_path
    )
    
    # Neighborhood (Tool 11)
    results['building_density_gradient'] = compute_building_density_gradient(
        lat, lon, dins_path, fire_perimeter_path
    )
    
    return results


# ═══════════════════════════════════════════════════════════════════════
# CLI: Test on buildings
# ═══════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    import json
    import sys
    import time
    
    BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    DEM = os.path.join(BASE, 'data/external/dem/camp_fire_dem_10m.tif')
    LANDFIRE = os.path.join(BASE, 'data/external/landfire/fbfm40.tif')
    FIRE_PERIM = os.path.join(BASE, 'data/processed/camp_fire_final.geojson')
    OSM = os.path.join(BASE, 'data/external/osm/camp_fire_roads.graphml')
    DINS = os.path.join(BASE, 'data/processed/camp_fire_clean.csv')
    TEST_CSV = os.path.join(BASE, 'data/test_buildings_10.csv')
    OUTPUT = os.path.join(BASE, 'data/test_buildings_10_advanced_features.json')
    
    print("=" * 70)
    print("ADVANCED GIS TOOLS — Testing on 10 Buildings")
    print("=" * 70)
    
    buildings = pd.read_csv(TEST_CSV)
    all_results = {}
    
    for _, row in buildings.iterrows():
        bnum = int(row['scenario_num'])
        name = row['scenario']
        lat, lon = row['lat'], row['lon']
        damage = row['damage']
        
        print(f"\n{'─' * 60}")
        print(f"Building {bnum}: {name}")
        print(f"  Location: ({lat:.6f}, {lon:.6f})")
        print(f"  Damage: {damage}")
        print(f"{'─' * 60}")
        
        t0 = time.time()
        features = compute_all_advanced_features(
            lat, lon, DEM, LANDFIRE, FIRE_PERIM, OSM, DINS
        )
        elapsed = time.time() - t0
        
        # Print summary
        for tool_name, tool_result in features.items():
            print(f"\n  [{tool_name}]")
            if isinstance(tool_result, dict):
                for k, v in tool_result.items():
                    if k.startswith('note'):
                        print(f"    ⚠ {k}: {v}")
                    else:
                        print(f"    {k}: {v}")
        
        print(f"\n  ⏱ Computed in {elapsed:.1f}s")
        
        all_results[str(bnum)] = {
            'scenario_num': bnum,
            'scenario': name,
            'lat': lat,
            'lon': lon,
            'damage': damage,
            'features': features,
        }
    
    # Save results
    with open(OUTPUT, 'w') as f:
        json.dump(all_results, f, indent=2, default=str)
    
    print(f"\n{'=' * 70}")
    print(f"Results saved to: {OUTPUT}")
    print(f"{'=' * 70}")
