"""
Zone-based ember transport model.

Research finding: ember transport is "highly intermittent — occurs in large bursts,"
NOT the smooth exponential decay used in Albini (1979) approximations.

This module implements a zone-based model with plateaus that better reflects
observed ember shower behavior during wildfire events like the Camp Fire.

Zone structure (distances are from fire perimeter edge outward):
  Inside perimeter  : P = 1.0  (fully engulfed)
  Zone 1 (0-100m)   : P = 0.95 (direct ember shower, radiant heat)
  Zone 2 (100-500m)  : P = 0.75 (heavy spotting, frequent ember bursts)
  Zone 3 (500-2000m) : P = 0.40 (moderate spotting, intermittent bursts)
  Zone 4 (2000-6000m): P = 0.10 (long-range spotting, rare but real)
  Zone 5 (>6000m)    : P = 0.02 (extreme long-range, very rare)

Wind speed shifts zone boundaries outward (higher wind = embers travel further).
Downwind direction extends zones by 1.5x, upwind shrinks by 0.5x.
"""


# Default zone boundaries in meters from perimeter edge (outward)
_BASE_ZONE_BOUNDARIES = [0, 100, 500, 2000, 6000]
_ZONE_PROBABILITIES = [1.0, 0.95, 0.75, 0.40, 0.10, 0.02]

# Reference wind speed for the base boundaries (Camp Fire ~80 km/h)
_REFERENCE_WIND_SPEED = 80.0


def ember_probability_zones(
    distance_m: float,
    wind_speed_kmh: float,
    is_downwind: bool = True,
) -> float:
    """
    Zone-based ember transport probability with plateau regions.

    Args:
        distance_m: Signed distance from fire perimeter edge in meters.
                    Negative = inside perimeter, positive = outside.
        wind_speed_kmh: Wind speed in km/h. Higher wind extends zone boundaries.
        is_downwind: Whether the building is downwind of the nearest perimeter point.
                     Downwind buildings face 1.5x zone reach; upwind shrink to 0.5x.

    Returns:
        Probability 0.0 to 1.0 of ember arrival / ignition.
    """
    # Inside perimeter — already engulfed
    if distance_m <= 0:
        return _ZONE_PROBABILITIES[0]  # 1.0

    # Wind speed scaling: boundaries stretch proportionally to wind
    # At reference speed (80 km/h), scaling = 1.0
    # At 40 km/h, scaling = 0.75 (zones shrink)
    # At 120 km/h, scaling = 1.25 (zones extend)
    wind_scale = 0.5 + 0.5 * (wind_speed_kmh / _REFERENCE_WIND_SPEED)
    wind_scale = max(0.3, min(wind_scale, 2.5))  # clamp

    # Directional scaling: downwind zones extend, upwind zones shrink
    direction_scale = 1.5 if is_downwind else 0.5

    combined_scale = wind_scale * direction_scale

    # Scale zone boundaries
    scaled_boundaries = [b * combined_scale for b in _BASE_ZONE_BOUNDARIES]

    # Determine which zone the building falls in
    for i, boundary in enumerate(scaled_boundaries):
        if distance_m <= boundary:
            return _ZONE_PROBABILITIES[i]

    # Check each zone
    for i in range(len(scaled_boundaries) - 1):
        if scaled_boundaries[i] < distance_m <= scaled_boundaries[i + 1]:
            return _ZONE_PROBABILITIES[i + 1]

    # Beyond last boundary — check if within the last zone's scaled extent
    last_boundary = scaled_boundaries[-1]
    if distance_m <= last_boundary:
        return _ZONE_PROBABILITIES[-2]  # Zone 4

    # Beyond all zones
    return _ZONE_PROBABILITIES[-1]  # 0.02
