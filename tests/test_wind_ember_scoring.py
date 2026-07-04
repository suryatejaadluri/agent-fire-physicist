from __future__ import annotations

import pytest
from shapely.geometry import Polygon

from src.engine.intensity import (
    INSIDE_PERIMETER_WEIGHTS,
    OUTSIDE_PERIMETER_WEIGHTS,
    adjust_ember_for_canopy,
    reconstruction_intensity_score,
)
from src.engine.physics import calculate_exposure


def _score(ember: float, wind: float, distance_to_edge_m: float = -100.0) -> float:
    return reconstruction_intensity_score(
        distance_to_edge_m=distance_to_edge_m,
        distance_score=0.6,
        canopy_score=0.3,
        cascade_potential=0.2,
        norm_fireline=0.4,
        norm_heat=0.5,
        ember_adjusted=ember,
        wind_exposure=wind,
    )


def test_more_ember_exposure_never_lowers_reconstruction_score() -> None:
    scores = [_score(ember, wind=0.4) for ember in [0.0, 0.2, 0.6, 1.0]]

    assert scores == sorted(scores)
    assert scores[-1] > scores[0]


@pytest.mark.parametrize(
    ("distance_to_edge_m", "weights"),
    [
        (-100.0, INSIDE_PERIMETER_WEIGHTS),
        (100.0, OUTSIDE_PERIMETER_WEIGHTS),
    ],
)
def test_ember_and_wind_contributions_are_bounded_by_weights(
    distance_to_edge_m: float,
    weights: dict[str, float],
) -> None:
    low = _score(ember=0.0, wind=0.0, distance_to_edge_m=distance_to_edge_m)
    high = _score(ember=1.0, wind=1.0, distance_to_edge_m=distance_to_edge_m)

    assert high - low == pytest.approx(weights["ember"] + weights["wind"])
    assert 0.0 <= low <= 1.0
    assert 0.0 <= high <= 1.0


def test_canopy_adjusted_ember_is_bounded() -> None:
    assert adjust_ember_for_canopy(0.75, 100.0) == 1.0
    assert adjust_ember_for_canopy(0.25, 40.0) == pytest.approx(0.30)


def test_scorer_path_scores_downwind_above_upwind_at_equal_distance() -> None:
    perimeter = Polygon([
        (-121.61, 39.74),
        (-121.59, 39.74),
        (-121.59, 39.76),
        (-121.61, 39.76),
        (-121.61, 39.74),
    ])

    downwind = calculate_exposure(
        building_lon=-121.60,
        building_lat=39.72,
        fire_perimeter=perimeter,
        fire_origin=(-121.60, 39.75),
        wind_speed_kmh=80.0,
        wind_dir_deg=0.0,
    )
    upwind = calculate_exposure(
        building_lon=-121.60,
        building_lat=39.78,
        fire_perimeter=perimeter,
        fire_origin=(-121.60, 39.75),
        wind_speed_kmh=80.0,
        wind_dir_deg=0.0,
    )

    assert downwind["distance_to_edge_m"] == pytest.approx(upwind["distance_to_edge_m"], rel=0.05)
    assert downwind["wind_exposure"] > upwind["wind_exposure"]
    assert downwind["ember_probability"] > upwind["ember_probability"]
    assert downwind["physics_score"] > upwind["physics_score"]
