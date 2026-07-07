"""Tests for the WRC enrichment analysis
(experiments/wrc-enrichment/analyze_wrc_enrichment.py).

The analysis is result-claiming and evaluation-only: fixed 50/50 rank-blends of
an incumbent-class score (USFS WRC) with forecast-mode physics families. These
tests pin the guarantees that make its numbers trustworthy: no fitting, no
post-fire or perimeter-derived family inputs, ignition-invariant family
features, deterministic bootstrap, and blend math identical to the feature
attribution script.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

gpd = pytest.importorskip("geopandas")
pytest.importorskip("rasterio")

ROOT = Path(__file__).resolve().parents[1]
# The enrichment module lives in a hyphenated experiment dir (not a package).
sys.path.insert(0, str(ROOT / "experiments" / "wrc-enrichment"))

from shapely.geometry import Point  # noqa: E402

from scripts.analyze_feature_attribution import rank_average_blend  # noqa: E402
from analyze_wrc_enrichment import (  # noqa: E402
    GEOMETRY_DERIVED_COLUMNS,
    PHYSICS_FAMILIES,
    bootstrap_zone,
    family_signal,
    fast_auc,
    percentile_ci,
    rank_blend,
)
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.forecast import load_rasters, score_forecast_exposure  # noqa: E402

SCRIPT = ROOT / "experiments" / "wrc-enrichment" / "analyze_wrc_enrichment.py"
RECEIPT = ROOT / "receipts" / "runs" / "wrc_enrichment" / "receipt.json"


# ---------------------------------------------------------------------------
# Guardrails: no fitting, no leakage-shaped family inputs
# ---------------------------------------------------------------------------


def test_script_has_no_fitting_or_training_calls() -> None:
    text = SCRIPT.read_text(encoding="utf-8")
    forbidden = [
        ".fit(",
        "LogisticRegression",
        "RandomForest",
        "GradientBoosting",
        "XGB",
        "LGBM",
        "train_test_split",
        "GridSearch",
        "RandomizedSearch",
    ]
    assert [token for token in forbidden if token in text] == []


def test_families_use_no_post_fire_fields() -> None:
    forbidden_tokens = {
        "damage",
        "destroy",
        "inspect",
        "condition",
        "construction",
        "roof",
        "deck",
        "siding",
        "window",
        "contain",
        "severity",
        "burn",
    }
    for columns in PHYSICS_FAMILIES.values():
        for column in columns:
            assert not any(token in column.lower() for token in forbidden_tokens), column


def test_families_use_no_geometry_derived_columns() -> None:
    """H7 / temporal validity: no perimeter- or ignition-derived family member."""
    family_columns = {col for cols in PHYSICS_FAMILIES.values() for col in cols}
    assert family_columns.isdisjoint(GEOMETRY_DERIVED_COLUMNS)
    # The known geometry-derived engine outputs must all be in the ban list, so
    # a future edit cannot quietly promote one into a family.
    for banned in ("wind_exposure", "ember_exposure", "distance_score", "intensity_score"):
        assert banned in GEOMETRY_DERIVED_COLUMNS


# ---------------------------------------------------------------------------
# Blend math: identical to the attribution methodology
# ---------------------------------------------------------------------------


def test_rank_blend_matches_attribution_blend() -> None:
    rng = np.random.default_rng(7)
    incumbent = rng.normal(size=200)
    signal = rng.normal(size=200)
    signal[::17] = np.nan
    np.testing.assert_allclose(
        rank_blend(incumbent, signal),
        rank_average_blend(incumbent, signal),
        equal_nan=True,
    )


def test_family_signal_is_mean_of_member_ranks() -> None:
    frame = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [4.0, 3.0, 2.0, 1.0]})
    signal = family_signal(frame, ("a", "b"))
    # Opposite rankings cancel to a constant 0.5 under an equal-weight mean.
    np.testing.assert_allclose(signal, np.full(4, 0.5))


def test_family_signal_ignores_missing_members_per_row() -> None:
    frame = pd.DataFrame({"a": [1.0, 2.0, 3.0], "b": [np.nan, np.nan, np.nan]})
    signal = family_signal(frame, ("a", "b"))
    np.testing.assert_allclose(signal, [0.0, 0.5, 1.0])


def test_fast_auc_matches_frozen_benchmark_auc() -> None:
    sklearn = pytest.importorskip("sklearn")  # noqa: F841
    from scripts.validate_reconstruction import compute_auc

    rng = np.random.default_rng(11)
    scores = np.round(rng.normal(size=500), 1)  # rounding forces ties
    labels = (rng.uniform(size=500) < 0.3).astype(float)
    assert fast_auc(scores, labels) == pytest.approx(compute_auc(scores, labels), abs=1e-12)


# ---------------------------------------------------------------------------
# Bootstrap: paired, deterministic, sane
# ---------------------------------------------------------------------------


def test_bootstrap_is_deterministic_and_paired() -> None:
    rng = np.random.default_rng(3)
    labels = (rng.uniform(size=300) < 0.4).astype(float)
    good = labels + rng.normal(scale=0.5, size=300)
    values = {"good": good, "noise": rng.normal(size=300)}
    a = bootstrap_zone(labels, values, draws=50, seed=99)
    b = bootstrap_zone(labels, values, draws=50, seed=99)
    np.testing.assert_array_equal(a["good"], b["good"])
    np.testing.assert_array_equal(a["noise"], b["noise"])
    ci_good = percentile_ci(a["good"])
    assert ci_good is not None and ci_good[0] > 0.5  # informative scorer beats chance
    # Paired design: the delta distribution exists draw-for-draw.
    delta_ci = percentile_ci(a["good"] - a["noise"])
    assert delta_ci is not None and delta_ci[0] > 0.0


def test_percentile_ci_handles_all_nan() -> None:
    assert percentile_ci(np.array([np.nan, np.nan])) is None


# ---------------------------------------------------------------------------
# Ignition invariance: the LA family features cannot depend on the placeholder
# ---------------------------------------------------------------------------


def test_family_columns_are_ignition_invariant() -> None:
    lon0, lat0 = CAMP_FIRE["origin"]
    offsets = [(0.01, -0.01), (-0.02, -0.02), (0.03, 0.0), (0.0, 0.04), (-0.05, -0.03)]
    parcels = gpd.GeoDataFrame(
        {"id": range(len(offsets))},
        geometry=[Point(lon0 + dx, lat0 + dy) for dx, dy in offsets],
        crs="EPSG:4326",
    )
    rasters = load_rasters({"dem": None, "fuel": None, "canopy": None, "ndvi": None})
    kwargs = dict(
        wind_dir_deg=float(CAMP_FIRE["wind_direction_deg"]),
        wind_speed_kmh=float(CAMP_FIRE["wind_speed_kmh"]),
        use_wind_cone=False,
    )
    at_origin = score_forecast_exposure(parcels, rasters, ignition_point=(lon0, lat0), **kwargs)
    far_away = score_forecast_exposure(
        parcels, rasters, ignition_point=(lon0 + 1.0, lat0 - 1.0), **kwargs
    )
    family_columns = [col for cols in PHYSICS_FAMILIES.values() for col in cols]
    pd.testing.assert_frame_equal(at_origin[family_columns], far_away[family_columns])
    # ...while a geometry-derived column DOES move, proving the probe is live.
    assert not at_origin["distance_to_edge_m"].equals(far_away["distance_to_edge_m"])


# ---------------------------------------------------------------------------
# Committed receipt: structure and internal consistency
# ---------------------------------------------------------------------------


def test_receipt_declares_no_fit_and_fixed_weights() -> None:
    if not RECEIPT.exists():
        pytest.skip("enrichment receipt not generated on this machine")
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    assert receipt["no_fit"] is True
    assert receipt["evaluation_only"] is True
    assert receipt["rank_blend"]["incumbent_weight"] == 0.5
    assert receipt["rank_blend"]["signal_weight"] == 0.5
    assert receipt["rank_blend"]["fitting"] == "none"
    assert "untestable" in receipt["stand_in_caveat"]
    assert receipt["wrc_hash_mismatches_vs_manifest"] == []


def test_receipt_deltas_are_consistent_with_aucs() -> None:
    if not RECEIPT.exists():
        pytest.skip("enrichment receipt not generated on this machine")
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    for fire in receipt["fires"]:
        for zone in fire["zones"].values():
            scorers = zone["scorers"]
            for row in scorers.values():
                base = row.get("base")
                if base is None or row["auc"] is None:
                    continue
                delta = row["delta_vs_incumbent_alone"]["delta"]
                assert delta == pytest.approx(row["auc"] - scorers[base]["auc"], abs=1e-9)
