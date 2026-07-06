"""Committed proof tests for the physics-honesty PR (M2 + M5).

These encode the reviewer's independent oracles as regression tests so the
proofs live in the suite, not only in review report artifacts:

  - M2: the radiant-heat stand-off is monotone across the perimeter boundary
    on EVERY product surface -- the shared chain, the scoring assembler, the
    agent payload builder, and the legacy calculate_exposure path. An engulfed
    building must never see less radiant heat than a building just outside.
  - M5: precision@k takes exactly round(n * k%) predictions and breaks ties
    pessimistically (survivors ahead of destroyed), so plateaus cannot inflate
    the metric.

None of these need the locked data tree; they run everywhere CI runs.
"""

from __future__ import annotations

import numpy as np
from shapely.geometry import Polygon

from src.agent.payloads import _vegetation
from src.engine.forecast import load_rasters_from_paths
from src.engine.physics import calculate_exposure
from src.engine.reconstructor import assemble_intensity_score, radiant_heat_chain
from src.validation.metrics import precision_at_k

FUEL_MODEL = 9
SPREAD_RATE = 2.0  # m/min, typical fuel-9 output at Camp wind


def test_radiant_heat_chain_monotone_across_boundary() -> None:
    engulfed_deep = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, -1000.0)
    engulfed_just = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, -0.1)
    at_edge = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, 0.0)
    just_outside = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, 2.0)
    far_outside = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, 50.0)

    # Engulfed buildings sit at the 1 m floor: peak flux, no interior variation.
    assert engulfed_deep["estimated_heat_flux_kw"] == engulfed_just["estimated_heat_flux_kw"]
    assert engulfed_just["estimated_heat_flux_kw"] == at_edge["estimated_heat_flux_kw"]

    # Monotone non-increasing outward -- the old code inverted this at the
    # boundary (engulfed at a fixed 10 m vs 2 m outside => outside saw more).
    assert engulfed_just["estimated_heat_flux_kw"] >= just_outside["estimated_heat_flux_kw"]
    assert just_outside["estimated_heat_flux_kw"] > far_outside["estimated_heat_flux_kw"]


def test_assembler_heat_matches_shared_chain() -> None:
    """The assembler must not re-derive heat -- drift guard for H5."""
    for dist in (-500.0, -1.0, 0.0, 3.0, 120.0):
        chain = radiant_heat_chain(FUEL_MODEL, SPREAD_RATE, dist)
        assembled = assemble_intensity_score(
            fuel_model=FUEL_MODEL,
            canopy_pct=30.0,
            spread_rate_m_min=SPREAD_RATE,
            distance_to_edge_m=dist,
            wind_exposure=0.5,
            ember_exposure=0.4,
            n_within_10m=1.0,
            n_within_30m=4.0,
            building_spacing_score=0.5,
        )
        assert assembled["estimated_heat_flux_kw"] == chain["estimated_heat_flux_kw"]
        assert assembled["norm_heat"] == chain["norm_heat"]
        assert assembled["fireline_intensity_kw_m"] == chain["fireline_intensity_kw_m"]


def test_agent_payload_heat_monotone_across_boundary() -> None:
    """The product-facing agent payload path runs the same M2-fixed chain."""
    rasters = load_rasters_from_paths()  # no rasters: fuel 9 / canopy 30 defaults
    terrain = {
        "slope_degrees": 0.0,
        "aspect_degrees": 0.0,
        "terrain_class": "open_flat",
        "wind_acceleration_factor": 1.0,
        "data_source": "DEM",
    }

    def payload_heat(dist: float) -> tuple[float, float]:
        veg = _vegetation(39.75, -121.60, dist, 0.0, terrain, rasters)
        return veg["estimated_heat_flux_kw_m2"], veg["normalized_heat"]

    engulfed_flux, engulfed_norm = payload_heat(-50.0)
    edge_flux, _ = payload_heat(0.0)
    outside_flux, outside_norm = payload_heat(2.0)
    far_flux, _ = payload_heat(200.0)

    # Old defect: engulfed evaluated at a fixed 10 m while 2 m outside used its
    # true stand-off, so outside_flux > engulfed_flux (backwards).
    assert engulfed_flux == edge_flux
    assert engulfed_flux >= outside_flux
    assert engulfed_norm >= outside_norm
    assert outside_flux > far_flux


def test_legacy_calculate_exposure_heat_monotone_across_boundary() -> None:
    """Audit L3 path (no product callers) carries the same monotone rule."""
    perimeter = Polygon(
        [
            (-121.61, 39.74),
            (-121.59, 39.74),
            (-121.59, 39.76),
            (-121.61, 39.76),
            (-121.61, 39.74),
        ]
    )

    def exposure_at(lat: float) -> dict:
        return calculate_exposure(
            building_lon=-121.60,
            building_lat=lat,
            fire_perimeter=perimeter,
            fire_origin=(-121.60, 39.75),
            wind_speed_kmh=80.0,
            wind_dir_deg=0.0,
        )

    engulfed = exposure_at(39.75)  # perimeter center, deep inside
    just_outside = exposure_at(39.73995)  # a few metres south of the edge
    far_outside = exposure_at(39.735)  # ~500 m south

    assert engulfed["distance_to_edge_m"] < 0
    assert 0 < just_outside["distance_to_edge_m"] < 50.0
    assert engulfed["radiant_heat_kw"] >= just_outside["radiant_heat_kw"]
    assert just_outside["radiant_heat_kw"] > far_outside["radiant_heat_kw"]


def test_precision_at_k_takes_exactly_k_percent() -> None:
    """A plateau at the boundary must not expand the top-k selection."""
    rng = np.random.default_rng(7)
    scores = np.concatenate([np.linspace(0.9, 1.0, 5), np.full(95, 0.5)])
    labels = rng.integers(0, 2, size=100).astype(float)
    result = precision_at_k(scores, labels, k_percentages=[10, 20, 50])
    for k in (10, 20, 50):
        assert result[k]["count"] == k  # n=100: exactly k parcels, plateau or not


def test_precision_at_k_breaks_ties_pessimistically() -> None:
    """All-tied scores with mixed labels give the LOWEST consistent precision."""
    scores = np.ones(10)
    labels = np.array([1, 1, 1, 1, 1, 0, 0, 0, 0, 0], dtype=float)
    result = precision_at_k(scores, labels, k_percentages=[50])
    # Survivors are ranked ahead of destroyed inside a tie: top-5 all survivors.
    assert result[50]["count"] == 5
    assert result[50]["destroyed"] == 0
    assert result[50]["precision"] == 0.0
