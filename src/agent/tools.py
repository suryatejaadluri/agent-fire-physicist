"""
Physics tool wrappers for LLM agent tool calling.

Each tool wraps an existing engine function and returns a structured dict.
Tools take building_id and look up coordinates from a pre-loaded registry.
The LLM never sees raw lat/lon — only computed physics features.
"""

import math
import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import geopandas as gpd

from src.config import CAMP_FIRE, FUEL_MODELS, HEAT_THRESHOLDS
from src.spatial.distance import signed_distance_to_perimeter
from src.engine.wind import compute_wind_exposure_perimeter
from src.engine.ember import ember_probability_zones
from src.engine.terrain import (
    compute_terrain_grid,
    get_terrain_features_at_point,
    wind_acceleration_factor,
)
from src.engine.neighborhood import compute_neighborhood_features
from src.engine.reconstructor import (
    classify_fire_zone,
    FIRE_ZONES,
    compute_cascade_potential,
    byram_fireline_intensity,
    byram_flame_length,
)
from src.engine.physics import (
    rothermel_rate_of_spread,
    stefan_boltzmann_heat_flux,
)
from src.data.fetch_vegetation import (
    load_canopy_raster,
    get_canopy_at,
    load_ndvi_raster,
    get_ndvi_at,
    vegetation_dryness_score,
)
from src.data.fetch_fuel import load_fuel_raster, get_fuel_model_at
from src.data.fetch_terrain import load_dem
from src.agent.naip_loader import (
    load_naip_crop,
    build_image_block,
    DEFAULT_SIZE_M,
)

logger = logging.getLogger(__name__)


@dataclass
class BuildingRecord:
    """A building with its coordinates and metadata."""
    building_id: str
    lat: float
    lon: float
    structure_type: str = ""
    address: str = ""
    gt_damage: str = ""
    gt_is_destroyed: bool = False
    fixed_formula_score: float = 0.0


class PhysicsToolkit:
    """
    Pre-loads all raster data and building registry, then serves
    tool calls for the LLM agent.

    Usage:
        toolkit = PhysicsToolkit(fire_perimeter, buildings)
        toolkit.load_rasters(dem_path, canopy_path, ndvi_path, fuel_path)
        result = toolkit.dispatch("get_distance_to_perimeter", {"building_id": "B001"})
    """

    def __init__(
        self,
        fire_perimeter,
        buildings: list[BuildingRecord],
        wind_dir_deg: float = None,
        wind_speed_kmh: float = None,
    ):
        self.fire_perimeter = fire_perimeter
        self.wind_dir_deg = wind_dir_deg or CAMP_FIRE["wind_direction_deg"]
        self.wind_speed_kmh = wind_speed_kmh or CAMP_FIRE["wind_speed_kmh"]

        # Build lookup registry
        self._registry: dict[str, BuildingRecord] = {
            b.building_id: b for b in buildings
        }

        # Raster data (loaded lazily)
        self._dem_data = None
        self._dem_transform = None
        self._terrain_grids = None
        self._canopy_data = None
        self._canopy_transform = None
        self._canopy_crs = None
        self._ndvi_data = None
        self._ndvi_transform = None
        self._ndvi_crs = None
        self._fuel_data = None
        self._fuel_transform = None
        self._fuel_crs = None

        # Pre-computed neighborhood features (set via compute_neighborhoods)
        self._neighborhood_df: pd.DataFrame | None = None

        # Pre-computed fixed formula results (set via set_fixed_scores)
        self._fixed_scores: dict[str, dict] = {}

        # Tool dispatch map
        self._tools = {
            "get_distance_to_perimeter": self._get_distance,
            "get_terrain_features": self._get_terrain,
            "get_canopy_cover": self._get_canopy,
            "get_vegetation_dryness": self._get_vegetation,
            "get_ember_exposure": self._get_ember,
            "get_wind_exposure": self._get_wind,
            "get_neighborhood": self._get_neighborhood,
            "get_cascade_potential": self._get_cascade,
            "get_fire_zone": self._get_fire_zone,
            "get_fixed_formula_score": self._get_fixed_score,
            "get_naip_image": self._get_naip_image,
        }

    def _get_building(self, building_id: str) -> BuildingRecord:
        b = self._registry.get(building_id)
        if b is None:
            raise ValueError(f"Unknown building_id: {building_id}")
        return b

    # ------------------------------------------------------------------
    # Raster loading
    # ------------------------------------------------------------------

    def load_rasters(self, dem_path=None, canopy_path=None,
                     ndvi_path=None, fuel_path=None):
        """Load all raster datasets. Each is optional — graceful fallback."""
        if dem_path:
            try:
                self._dem_data, self._dem_transform, _ = load_dem(dem_path)
                self._terrain_grids = compute_terrain_grid(
                    self._dem_data, self._dem_transform
                )
                logger.info("DEM loaded")
            except Exception as e:
                logger.warning(f"Could not load DEM: {e}")

        if canopy_path:
            try:
                self._canopy_data, self._canopy_transform, self._canopy_crs = (
                    load_canopy_raster(canopy_path)
                )
                logger.info("Canopy raster loaded")
            except Exception as e:
                logger.warning(f"Could not load canopy: {e}")

        if ndvi_path:
            try:
                self._ndvi_data, self._ndvi_transform, self._ndvi_crs = (
                    load_ndvi_raster(ndvi_path)
                )
                logger.info("NDVI raster loaded")
            except Exception as e:
                logger.warning(f"Could not load NDVI: {e}")

        if fuel_path:
            try:
                self._fuel_data, self._fuel_transform, self._fuel_crs = (
                    load_fuel_raster(fuel_path)
                )
                logger.info("Fuel raster loaded")
            except Exception as e:
                logger.warning(f"Could not load fuel: {e}")

    def compute_neighborhoods(self, parcels_gdf: gpd.GeoDataFrame):
        """Pre-compute neighborhood features for all buildings."""
        self._neighborhood_df = compute_neighborhood_features(
            parcels_gdf, fire_perimeter_geom=self.fire_perimeter
        )

    def set_fixed_scores(self, scores: dict[str, dict]):
        """Set pre-computed fixed formula scores for comparison."""
        self._fixed_scores = scores

    # ------------------------------------------------------------------
    # Tool dispatch
    # ------------------------------------------------------------------

    def dispatch(self, tool_name: str, tool_input: dict) -> str:
        """
        Dispatch a tool call and return the result as a string.

        Args:
            tool_name: Name of the tool to call.
            tool_input: Dict of tool input parameters.

        Returns:
            String representation of the tool result (for LLM consumption).
        """
        handler = self._tools.get(tool_name)
        if handler is None:
            return f"Error: Unknown tool '{tool_name}'"

        building_id = tool_input.get("building_id", "")
        try:
            result = handler(building_id)
            # Format dict as readable key-value pairs
            lines = []
            for k, v in result.items():
                if isinstance(v, float):
                    lines.append(f"  {k}: {v:.4f}")
                else:
                    lines.append(f"  {k}: {v}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error calling {tool_name}: {e}"

    # ------------------------------------------------------------------
    # Individual tool implementations
    # ------------------------------------------------------------------

    def _get_distance(self, building_id: str) -> dict:
        b = self._get_building(building_id)
        dist = signed_distance_to_perimeter(b.lon, b.lat, self.fire_perimeter)
        return {
            "distance_to_edge_m": round(dist, 1),
            "inside_perimeter": dist < 0,
            "interpretation": (
                f"{'Inside' if dist < 0 else 'Outside'} perimeter by "
                f"{abs(dist):.0f}m"
            ),
        }

    def _get_terrain(self, building_id: str) -> dict:
        b = self._get_building(building_id)

        if self._terrain_grids is not None and self._dem_transform is not None:
            tf = get_terrain_features_at_point(
                b.lat, b.lon, self._terrain_grids, self._dem_transform
            )
            slope = tf.get("slope", 0.0)
            aspect = tf.get("aspect", 0.0)
            t_class = tf.get("terrain_class", 4)
            wind_mult = wind_acceleration_factor(
                t_class, self.wind_dir_deg, aspect
            )
        else:
            slope = 0.0
            aspect = 0.0
            t_class = 4
            wind_mult = 1.0

        terrain_names = {
            0: "ridge_top",
            1: "upper_slope",
            2: "mid_slope",
            3: "lower_slope/valley",
            4: "open_flat",
        }

        return {
            "slope_degrees": round(slope, 1),
            "aspect_degrees": round(aspect, 1),
            "terrain_class": terrain_names.get(t_class, "unknown"),
            "wind_acceleration_factor": round(wind_mult, 2),
            "data_source": "DEM" if self._terrain_grids is not None else "default (flat)",
        }

    def _get_canopy(self, building_id: str) -> dict:
        b = self._get_building(building_id)

        if self._canopy_data is not None:
            canopy_pct = get_canopy_at(
                b.lat, b.lon,
                self._canopy_data, self._canopy_transform, self._canopy_crs,
            )
            source = "NLCD"
        else:
            canopy_pct = 30.0
            source = "default"

        if canopy_pct >= 60:
            interp = "HIGH — significant ember interception and crown fire risk"
        elif canopy_pct >= 30:
            interp = "MODERATE — some ember interception risk"
        else:
            interp = "LOW — limited canopy fuel"

        return {
            "canopy_cover_pct": round(canopy_pct, 1),
            "interpretation": interp,
            "data_source": source,
        }

    def _get_vegetation(self, building_id: str) -> dict:
        b = self._get_building(building_id)

        if self._ndvi_data is not None:
            ndvi = get_ndvi_at(
                b.lat, b.lon,
                self._ndvi_data, self._ndvi_transform, self._ndvi_crs,
            )
            source = "Sentinel-2"
        else:
            ndvi = 0.3
            source = "default"

        dryness = vegetation_dryness_score(ndvi)

        return {
            "ndvi": round(ndvi, 3),
            "dryness_score": round(dryness, 3),
            "interpretation": (
                "VERY DRY" if dryness > 0.7 else
                "DRY" if dryness > 0.4 else
                "MODERATE" if dryness > 0.2 else
                "GREEN"
            ),
            "data_source": source,
        }

    def _get_ember(self, building_id: str) -> dict:
        b = self._get_building(building_id)
        dist = signed_distance_to_perimeter(b.lon, b.lat, self.fire_perimeter)
        wind_exp = compute_wind_exposure_perimeter(
            b.lon, b.lat, self.fire_perimeter, self.wind_dir_deg,
        )
        is_downwind = wind_exp > 0.3
        ember_prob = ember_probability_zones(
            dist, self.wind_speed_kmh, is_downwind,
        )

        # Determine zone name
        if dist <= 0:
            zone = "INSIDE_PERIMETER"
        elif dist <= 100:
            zone = "ZONE_1_DIRECT_SHOWER"
        elif dist <= 500:
            zone = "ZONE_2_HEAVY_SPOTTING"
        elif dist <= 2000:
            zone = "ZONE_3_MODERATE_SPOTTING"
        elif dist <= 6000:
            zone = "ZONE_4_LONG_RANGE"
        else:
            zone = "ZONE_5_MINIMAL"

        return {
            "ember_probability": round(ember_prob, 3),
            "ember_zone": zone,
            "is_downwind": is_downwind,
            "wind_speed_kmh": self.wind_speed_kmh,
            "note": (
                "IBHS research: 90% of WUI ignitions from embers. "
                "Fixed formula weights ember at only 5% (inside) / 15% (outside)."
            ),
        }

    def _get_wind(self, building_id: str) -> dict:
        b = self._get_building(building_id)
        wind_exp = compute_wind_exposure_perimeter(
            b.lon, b.lat, self.fire_perimeter, self.wind_dir_deg,
        )

        # Compute effective wind with terrain multiplier
        terrain_mult = 1.0
        if self._terrain_grids is not None and self._dem_transform is not None:
            tf = get_terrain_features_at_point(
                b.lat, b.lon, self._terrain_grids, self._dem_transform,
            )
            t_class = tf.get("terrain_class", 4)
            aspect = tf.get("aspect", 0.0)
            terrain_mult = wind_acceleration_factor(
                t_class, self.wind_dir_deg, aspect
            )

        effective_wind = self.wind_speed_kmh * terrain_mult

        return {
            "wind_exposure_score": round(wind_exp, 3),
            "is_downwind": wind_exp > 0.3,
            "prevailing_wind_dir_deg": self.wind_dir_deg,
            "base_wind_speed_kmh": self.wind_speed_kmh,
            "terrain_wind_multiplier": round(terrain_mult, 2),
            "effective_wind_speed_kmh": round(effective_wind, 1),
        }

    def _get_neighborhood(self, building_id: str) -> dict:
        b = self._get_building(building_id)

        if self._neighborhood_df is not None and building_id in self._neighborhood_df.index:
            row = self._neighborhood_df.loc[building_id]
            n_10m = int(row.get("n_within_10m", 0))
            n_30m = int(row.get("n_within_30m", 0))
            n_100m = int(row.get("n_within_100m", 0))
            mean_5nn = float(row.get("mean_dist_5nn", 999.0))
            spacing = float(row.get("building_spacing_score", 0.0))
            density = float(row.get("cluster_density", 0.0))
        else:
            # Fall back to looking up by position in the neighborhood df
            n_10m = 0
            n_30m = 0
            n_100m = 0
            mean_5nn = 999.0
            spacing = 0.0
            density = 0.0

        # Interpret density
        if density > 30:
            density_class = "URBAN_CORE — very high cascade risk"
        elif density > 15:
            density_class = "SUBURBAN — moderate cascade risk"
        elif density > 5:
            density_class = "RURAL_RESIDENTIAL — low cascade risk"
        else:
            density_class = "ISOLATED — minimal cascade risk"

        return {
            "neighbors_within_10m": n_10m,
            "neighbors_within_30m": n_30m,
            "neighbors_within_100m": n_100m,
            "mean_distance_5_nearest_m": round(mean_5nn, 1),
            "building_spacing_score": round(spacing, 3),
            "cluster_density_per_hectare": round(density, 1),
            "density_classification": density_class,
            "note": (
                f"{'CRITICAL: ' if n_10m >= 3 else ''}"
                f"{n_10m} structures within 10m radiant heat ignition zone "
                f"(12.5+ kW/m² threshold)."
            ),
        }

    def _get_cascade(self, building_id: str) -> dict:
        b = self._get_building(building_id)

        if self._neighborhood_df is not None and building_id in self._neighborhood_df.index:
            row = self._neighborhood_df.loc[building_id]
            n_10m = float(row.get("n_within_10m", 0))
            n_30m = float(row.get("n_within_30m", 0))
            bss = float(row.get("building_spacing_score", 0.0))
        else:
            n_10m = 0.0
            n_30m = 0.0
            bss = 0.0

        if np.isnan(n_10m):
            n_10m = 0.0
        if np.isnan(n_30m):
            n_30m = 0.0
        if np.isnan(bss):
            bss = 0.0

        cascade = compute_cascade_potential(n_10m, n_30m, bss)

        return {
            "cascade_potential": round(cascade, 3),
            "neighbors_in_ignition_zone": int(n_10m),
            "ignitable_fraction": round(
                n_10m / max(n_30m, 1), 3
            ),
            "interpretation": (
                "EXTREME" if cascade > 0.7 else
                "HIGH" if cascade > 0.5 else
                "MODERATE" if cascade > 0.3 else
                "LOW"
            ),
        }

    def _get_fire_zone(self, building_id: str) -> dict:
        b = self._get_building(building_id)
        dist = signed_distance_to_perimeter(b.lon, b.lat, self.fire_perimeter)
        wind_exp = compute_wind_exposure_perimeter(
            b.lon, b.lat, self.fire_perimeter, self.wind_dir_deg,
        )
        zone = classify_fire_zone(dist, wind_exp)

        zone_descriptions = {
            1: "DIRECT_FLAME — Inside fire perimeter, fully engulfed area. "
               "Survival depends on structure hardening and defensible space.",
            2: "EMBER_ASSAULT — 0-500m outside, downwind. Heavy ember showers, "
               "frequent bursts. Primary ignition mechanism is ember intrusion.",
            3: "RADIANT_HEAT — 0-100m outside, any direction. Direct radiant "
               "heat exposure from flame front.",
            4: "LONG_RANGE_SPOTTING — 0-6km outside, downwind. Rare but real "
               "long-range ember transport. Camp Fire spotted 6.3km.",
            5: "MINIMAL_EXPOSURE — Beyond primary exposure zones.",
        }

        return {
            "fire_zone": zone,
            "zone_name": FIRE_ZONES.get(zone, "UNKNOWN"),
            "zone_description": zone_descriptions.get(zone, "Unknown zone"),
            "distance_to_edge_m": round(dist, 1),
            "wind_exposure": round(wind_exp, 3),
        }

    def _get_fixed_score(self, building_id: str) -> dict:
        if building_id in self._fixed_scores:
            return self._fixed_scores[building_id]

        # If not pre-computed, return a minimal response
        b = self._get_building(building_id)
        return {
            "fixed_formula_score": round(b.fixed_formula_score, 4),
            "note": "Pre-computed score from the fixed-weight physics engine.",
            "inside_weights": {
                "distance": 0.35,
                "canopy": 0.20,
                "cascade": 0.15,
                "fireline": 0.15,
                "heat": 0.10,
                "ember": 0.05,
            },
            "outside_weights": {
                "distance": 0.40,
                "canopy": 0.20,
                "ember": 0.15,
                "heat": 0.10,
                "wind": 0.10,
                "cascade": 0.05,
            },
        }

    def _get_naip_image(self, building_id: str) -> dict:
        """Return text-safe metadata about this building's default NAIP crop.

        The dispatched tool returns text only — the base64 image bytes are NOT
        emitted here (dispatch() formats dicts as text for the LLM). Vision
        orchestration uses get_naip_image_block() to obtain the actual block.
        Always describes the default 100m crop.
        """
        # Validate the building is known (consistency with other tools).
        self._get_building(building_id)
        loaded = load_naip_crop(building_id, size_m=DEFAULT_SIZE_M)
        if loaded.get("ok"):
            return {
                "building_id": building_id,
                "available": True,
                "size_m": loaded["size_m"],
                "media_type": loaded["media_type"],
                "size_bytes": loaded["size_bytes"],
                "path": loaded["path"],
                "note": (
                    "Pre-fire NAIP 1m RGB crop available. Image bytes are "
                    "supplied to the vision pass separately, not in this text."
                ),
            }
        return {
            "building_id": building_id,
            "available": False,
            "size_m": loaded["size_m"],
            "reason": loaded.get("error", "crop unavailable"),
            "note": "No usable pre-fire NAIP crop for this building.",
        }

    def get_naip_image_block(self, building_id: str, size_m=None):
        """Return an Anthropic vision content block for a building's NAIP crop.

        For later vision orchestration — not part of the dispatched text-tool
        surface. size_m selects the crop window (defaults to the 100m crop);
        returns None when the crop is missing or invalid.
        """
        # Validate the building is known before reaching for an image.
        self._get_building(building_id)
        return build_image_block(building_id, size_m=size_m)
