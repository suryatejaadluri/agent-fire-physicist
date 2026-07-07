"""
Layer 1: Physics-based fire exposure models.

Implements:
- Rothermel fire spread rate
- Stefan-Boltzmann radiant heat flux
- Ember transport probability
- Combined exposure scoring
"""

import math


from src.config import (
    STEFAN_BOLTZMANN, HEAT_THRESHOLDS, FUEL_MODELS,
)
from src.spatial.distance import (
    signed_distance_to_perimeter, distance_from_origin,
)
from src.engine.ember import ember_probability_zones
from src.engine.wind import compute_wind_exposure_perimeter


def rothermel_rate_of_spread(fuel_model: int, wind_speed_kmh: float, slope_degrees: float) -> float:
    """
    Rothermel (1972)-shaped fire spread INDEX.

    R = R0 * (1 + phi_w + phi_s)

    IMPORTANT -- this returns a monotone ranking index, not a calibrated
    physical spread rate. The true Rothermel wind factor phi_w carries a
    fuel-dependent exponent B (~1.4-2.5, Rothermel 1972 Eq. 47-49), not the
    fixed 0.02*U^0.5 used here, and the magnitudes are far below reality: at
    Camp Fire's ~80 km/h this yields ~2 m/min for fuel model 9, whereas the
    fire's recorded peak spread was ~550 m/min (config.peak_spread_rate_kmh =
    33). The value is only ever consumed downstream as a rank feature (Byram
    intensity -> flame length -> heat), so absolute magnitude does not change
    the ranking; calibrating phi_w to physical units would be a result-claiming
    physics change with a receipt update and founder sign-off.

    Args:
        fuel_model: Anderson fuel model code (1-13)
        wind_speed_kmh: Midflame wind speed in km/h
        slope_degrees: Terrain slope in degrees

    Returns:
        Spread-rate index (nominal m/min; not calibrated -- see note above).
    """
    R0 = FUEL_MODELS.get(fuel_model, (1.0, ""))[0]

    # Wind factor: simplified index phi_w = 0.02 * U^0.5 (U in m/min). This is a
    # deliberately rank-preserving stand-in for the fuel-dependent Rothermel
    # phi_w, not the physical relation -- see the docstring note. (Prior comment
    # here claimed a ^1.5 exponent, which did not match this code.)
    wind_speed_m_min = wind_speed_kmh * 1000 / 60
    phi_w = 0.02 * (wind_speed_m_min ** 0.5) if wind_speed_m_min > 0 else 0

    # Slope factor: fire roughly doubles per 10 degrees upslope
    phi_s = (2.0 ** (slope_degrees / 10.0)) - 1.0 if slope_degrees > 0 else 0

    return R0 * (1 + phi_w + phi_s)


def stefan_boltzmann_heat_flux(flame_temp_K: float, distance_m: float, flame_height_m: float = 10.0) -> float:
    """
    Radiant heat flux using Stefan-Boltzmann law.

    Q = sigma * T^4 * view_factor

    Args:
        flame_temp_K: Flame temperature in Kelvin (wildfire: 800-1200K)
        distance_m: Distance from flame front in meters
        flame_height_m: Height of flame front

    Returns:
        Heat flux in kW/m^2.

    Critical thresholds:
        12.5 kW/m^2 = piloted ignition
        25.0 kW/m^2 = spontaneous ignition
        40.0 kW/m^2 = structural failure likely
    """
    if distance_m <= 0:
        return 999.0  # effectively infinite

    # View factor approximation (decreases with distance^2)
    view_factor = (flame_height_m / distance_m) ** 2
    view_factor = min(view_factor, 1.0)

    emissive_power = STEFAN_BOLTZMANN * flame_temp_K ** 4  # W/m^2
    heat_flux_kw = (emissive_power * view_factor) / 1000

    return heat_flux_kw


def ember_transport_probability(distance_m: float, wind_speed_kmh: float, vegetation_type: str = "timber") -> float:
    """
    Probability of ember landing based on distance and conditions.

    Based on Albini (1979) lofted firebrands model.
    Ember density decays exponentially with distance.

    Args:
        distance_m: Distance from fire front
        wind_speed_kmh: Wind speed
        vegetation_type: "grass", "brush", or "timber"

    Returns:
        Probability 0-1 of ember arrival.
    """
    # Max spotting distance depends on vegetation and wind
    max_distances = {"grass": 1000, "brush": 3000, "timber": 6000}
    base_max = max_distances.get(vegetation_type, 3000)

    # Wind extends max distance
    wind_factor = 1.0 + (wind_speed_kmh / 40.0)
    max_distance = base_max * wind_factor

    if distance_m >= max_distance:
        return 0.0
    if distance_m <= 0:
        return 1.0

    # Exponential decay with adjustable rate
    decay_rate = 3.0 / max_distance  # ~5% probability at max distance
    probability = math.exp(-decay_rate * distance_m)

    return min(1.0, probability)


def calculate_exposure(
    building_lon: float,
    building_lat: float,
    fire_perimeter,
    fire_origin: tuple,
    wind_speed_kmh: float,
    wind_dir_deg: float,
    slope_degrees: float = 0.0,
    aspect_degrees: float = None,
    fuel_model: int = 9,
    flame_temp_K: float = 1000.0,
) -> dict:
    """
    Combined physics-based exposure score per building.

    Returns dict with component scores + combined physics_score (0-1).
    """
    # Distance to perimeter edge
    dist_to_edge = signed_distance_to_perimeter(building_lon, building_lat, fire_perimeter)

    # Distance from fire origin
    dist_from_origin = distance_from_origin(building_lon, building_lat, fire_origin)

    # Wind exposure relative to nearest perimeter edge
    wind_exposure = compute_wind_exposure_perimeter(
        building_lon, building_lat, fire_perimeter, wind_dir_deg
    )

    # Distance score: deeper inside = higher risk
    if dist_to_edge > 0:  # outside
        distance_score = 0.0
    else:
        distance_score = min(1.0, 0.5 + (-dist_to_edge / 2000))

    # Radiant heat -- M2 monotone stand-off: engulfed buildings (dist <= 0) sit
    # at the 1 m floor (peak flux), outside buildings use their true stand-off.
    # Same rule as engine.reconstructor.radiant_heat_chain; the old fixed-10 m
    # inside branch scored a just-outside building ~100x closer to the flame
    # than an engulfed one. (Legacy path, no product callers -- audit L3.)
    edge_distance = max(dist_to_edge, 1.0)
    heat_flux = stefan_boltzmann_heat_flux(flame_temp_K, edge_distance)
    heat_score = min(1.0, heat_flux / HEAT_THRESHOLDS["structural_failure"])

    # Ember probability
    ember_prob = ember_probability_zones(
        dist_to_edge, wind_speed_kmh, is_downwind=wind_exposure > 0.3
    )

    # Spread rate
    spread_rate = rothermel_rate_of_spread(fuel_model, wind_speed_kmh, slope_degrees)

    # Slope risk - directional: upslope aligned with fire direction amplifies risk
    if slope_degrees > 0 and aspect_degrees is not None:
        # Aspect is direction the slope faces. If slope faces INTO fire direction,
        # fire runs uphill = faster spread
        aspect_alignment = abs(aspect_degrees - wind_dir_deg)
        if aspect_alignment > 180:
            aspect_alignment = 360 - aspect_alignment
        # 0 = slope faces same direction as fire = uphill fire = max amplification
        # 180 = slope faces against fire = downhill fire = reduced spread
        alignment_factor = max(0, 1 - (aspect_alignment / 180))
        effective_slope = slope_degrees * alignment_factor
    else:
        effective_slope = slope_degrees

    slope_factor = (2.0 ** (effective_slope / 10.0)) - 1.0 if effective_slope > 0 else 0.0
    slope_score = min(1.0, slope_factor / 3.0)

    # Combined physics score (only for buildings inside or near perimeter)
    if dist_to_edge > 500:  # more than 500m outside - very low risk
        physics_score = max(0.0, ember_prob * 0.3)
    else:
        physics_score = (
            0.25 * distance_score
            + 0.20 * ember_prob
            + 0.15 * wind_exposure
            + 0.15 * slope_score
            + 0.15 * heat_score
            + 0.10 * min(1.0, spread_rate / 50.0)
        )

    return {
        "distance_to_edge_m": dist_to_edge,
        "distance_from_origin_m": dist_from_origin,
        "distance_score": distance_score,
        "wind_exposure": wind_exposure,
        "radiant_heat_kw": heat_flux,
        "heat_score": heat_score,
        "ember_probability": ember_prob,
        "spread_rate_m_min": spread_rate,
        "slope_score": slope_score,
        "physics_score": min(1.0, max(0.0, physics_score)),
    }
