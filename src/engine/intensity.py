"""Shared reconstruction intensity scoring contract."""

from __future__ import annotations


INSIDE_PERIMETER_WEIGHTS = {
    "distance": 0.30,
    "canopy": 0.18,
    "cascade": 0.12,
    "fireline": 0.12,
    "heat": 0.08,
    "ember": 0.12,
    "wind": 0.08,
}

OUTSIDE_PERIMETER_WEIGHTS = {
    "distance": 0.40,
    "canopy": 0.20,
    "ember": 0.15,
    "heat": 0.10,
    "wind": 0.10,
    "cascade": 0.05,
}


def _clamp_unit(value: float) -> float:
    return float(min(1.0, max(0.0, value)))


def adjust_ember_for_canopy(ember_exposure: float, canopy_cover_pct: float) -> float:
    """Canopy raises ember interception/crown-fire exposure without exceeding 1."""
    return _clamp_unit(ember_exposure * (1.0 + canopy_cover_pct / 200.0))


def reconstruction_intensity_score(
    *,
    distance_to_edge_m: float,
    distance_score: float,
    canopy_score: float,
    cascade_potential: float,
    norm_fireline: float,
    norm_heat: float,
    ember_adjusted: float,
    wind_exposure: float,
) -> float:
    """Combine pre/during-fire physics components into the final reconstruction score."""
    if distance_to_edge_m < 0:
        weights = INSIDE_PERIMETER_WEIGHTS
        score = (
            weights["distance"] * distance_score
            + weights["canopy"] * canopy_score
            + weights["cascade"] * cascade_potential
            + weights["fireline"] * norm_fireline
            + weights["heat"] * norm_heat
            + weights["ember"] * ember_adjusted
            + weights["wind"] * wind_exposure
        )
    else:
        weights = OUTSIDE_PERIMETER_WEIGHTS
        score = (
            weights["distance"] * distance_score
            + weights["canopy"] * canopy_score
            + weights["ember"] * ember_adjusted
            + weights["heat"] * norm_heat
            + weights["wind"] * wind_exposure
            + weights["cascade"] * cascade_potential
        )

    return _clamp_unit(score)
