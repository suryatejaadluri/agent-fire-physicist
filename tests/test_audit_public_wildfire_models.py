from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")

ROOT = Path(__file__).resolve().parents[1]
# The audit module lives in a hyphenated experiment dir (not a package).
sys.path.insert(0, str(ROOT / "experiments" / "model-validation-receipts"))

import audit_public_wildfire_models as audit  # noqa: E402


def test_wrc_services_and_license_declared() -> None:
    assert set(audit.WRC_SERVICES) == {"bp", "rps"}
    assert "BurnProbability" in audit.WRC_SERVICES["bp"]["service"]
    assert "RiskToPotentialStructures" in audit.WRC_SERVICES["rps"]["service"]
    assert "Forest Service" in audit.WRC_LICENSE


def test_first_street_is_documented_and_excluded() -> None:
    assert audit.FIRSTSTREET_NOTE["decision"] == "excluded"
    assert "scrap" in audit.FIRSTSTREET_NOTE["reason"].lower()


def test_forecast_reference_is_pre_event_comparator() -> None:
    ref = audit.FORECAST_MODE_REFERENCE
    assert 0.0 < ref["camp_overall_auc"] < 1.0
    assert 0.0 < ref["camp_edge_auc"] < 1.0
    # Both sides are read from the ablation receipt; the blind leg must sit below
    # the hindcast (final-perimeter) leg it is compared against. No literals.
    assert ref["camp_overall_auc"] < ref["hindcast_overall_auc"]
    assert ref["camp_edge_auc"] < ref["hindcast_edge_auc"]


def test_forecast_reference_reads_from_ablation_receipt() -> None:
    """Guard against re-hardcoding: every forecast-mode number must equal a value
    in the committed ablation receipt, selected by its own final-perimeter flags."""
    import json

    receipt = json.loads(
        audit.PERIMETER_BLIND_ABLATION_RECEIPT.read_text(encoding="utf-8")
    )
    legs = {row["leg"]: row for row in receipt["delta_table"]}
    ref = audit.FORECAST_MODE_REFERENCE
    # Best blind leg = highest overall AUC among legs that never load the perimeter.
    blind = [
        leg
        for leg, spec in receipt["geometry_legs"].items()
        if leg in legs and not spec.get("scoring_uses_final_perimeter")
    ]
    expected_best = max(blind, key=lambda leg: legs[leg]["overall_auc"])
    assert ref["best_blind_leg"] == expected_best
    assert receipt["geometry_legs"][ref["hindcast_leg"]]["scoring_uses_final_perimeter"]
    assert ref["camp_overall_auc"] == legs[expected_best]["overall_auc"]
    assert ref["camp_edge_auc"] == legs[expected_best]["edge_auc"]
    assert ref["hindcast_overall_auc"] == legs[ref["hindcast_leg"]]["overall_auc"]
    assert ref["hindcast_edge_auc"] == legs[ref["hindcast_leg"]]["edge_auc"]


def _write_wrc_like_raster(path: Path) -> tuple[float, float, int]:
    """Write a tiny EPSG:3857 U16 raster; return (lon, lat, value) of one pixel."""
    from pyproj import Transformer
    from rasterio.transform import from_origin, xy

    res = 30.0
    # An origin near the Palisades area, projected to Web Mercator.
    to_3857 = Transformer.from_crs("EPSG:4326", "EPSG:3857", always_xy=True)
    ox, oy = to_3857.transform(-118.56, 34.06)
    transform = from_origin(ox, oy, res, res)
    data = np.arange(20 * 20, dtype="uint16").reshape(20, 20)
    row, col = 7, 11
    data[row, col] = 777
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=20,
        width=20,
        count=1,
        dtype="uint16",
        crs="EPSG:3857",
        transform=transform,
    ) as ds:
        ds.write(data, 1)
    cx, cy = xy(transform, row, col)
    to_4326 = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
    lon, lat = to_4326.transform(cx, cy)
    return lon, lat, 777


def test_sample_raster_at_points_nearest_and_off_raster(tmp_path: Path) -> None:
    path = tmp_path / "wrc.tif"
    lon, lat, value = _write_wrc_like_raster(path)
    out = audit.sample_raster_at_points(
        path, np.array([lon, -100.0]), np.array([lat, 40.0])
    )
    assert out[0] == pytest.approx(float(value))
    assert np.isnan(out[1])  # far-away point falls off the window


def test_resolve_fires_defaults_to_all() -> None:
    assert audit._resolve_fires(None) == audit.ALL_FIRES
    assert audit._resolve_fires(["all"]) == audit.ALL_FIRES
    assert audit._resolve_fires(["camp"]) == ["camp"]


def test_spearman_handles_degenerate_input() -> None:
    assert audit._spearman(np.array([1.0]), np.array([2.0])) is None
    val = audit._spearman(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0]))
    assert val == pytest.approx(1.0)


@pytest.mark.skipif(
    not (
        audit.fire_data_present("palisades")
        and audit.wrc_raster_path("palisades", "bp").exists()
        and audit.wrc_raster_path("palisades", "rps").exists()
    ),
    reason="Palisades eval data or WRC rasters absent (structure-only environment).",
)
def test_audit_fire_integration_palisades() -> None:
    result = audit.audit_fire("palisades")
    assert result["fire"] == "palisades"
    assert result["n_common_sample"] <= result["n_total_eval_points"]
    for scorer in ("wrc_bp", "wrc_rps", "distance_only", "engine_hindcast"):
        auc = result["overall_auc"][scorer]["auc"]
        assert auc is None or 0.0 <= auc <= 1.0
