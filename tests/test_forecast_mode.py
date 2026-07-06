"""Red/green tests for the forecast/reconstruction engine mode split.

The forecast lane must be structurally unable to condition on the final
perimeter, and it must be the *same* code the perimeter-blind ablation measures.
"""

from __future__ import annotations

import geopandas as gpd
import pandas as pd
import pytest
from shapely.geometry import Point, box

from src.config import CAMP_FIRE
from src.engine.forecast import load_rasters, score_forecast_exposure
from src.engine.reconstructor import reconstruct_fire_exposure

WIND_DIR = float(CAMP_FIRE["wind_direction_deg"])
WIND_SPEED = float(CAMP_FIRE["wind_speed_kmh"])
ORIGIN = CAMP_FIRE["origin"]


def _parcels() -> gpd.GeoDataFrame:
    lon0, lat0 = ORIGIN
    offsets = [(0.01, -0.01), (-0.02, -0.02), (0.03, 0.0), (0.0, 0.04), (-0.05, -0.03)]
    points = [Point(lon0 + dx, lat0 + dy) for dx, dy in offsets]
    return gpd.GeoDataFrame({"id": range(len(points))}, geometry=points, crs="EPSG:4326")


def _dummy_perimeter():
    lon0, lat0 = ORIGIN
    return box(lon0 - 0.1, lat0 - 0.1, lon0 + 0.1, lat0 + 0.1)


def test_forecast_is_the_default_mode() -> None:
    # No mode given + a perimeter given => forecast refuses it. Proves the default
    # is the perimeter-blind lane, not the hindcast.
    with pytest.raises(ValueError, match="refuses a fire_perimeter"):
        reconstruct_fire_exposure(
            _parcels(),
            fire_perimeter=_dummy_perimeter(),
            wind_dir_deg=WIND_DIR,
            wind_speed_kmh=WIND_SPEED,
            ignition_point=ORIGIN,
        )


def test_forecast_refuses_perimeter_explicitly() -> None:
    with pytest.raises(ValueError, match="refuses a fire_perimeter"):
        reconstruct_fire_exposure(
            _parcels(),
            fire_perimeter=_dummy_perimeter(),
            wind_dir_deg=WIND_DIR,
            wind_speed_kmh=WIND_SPEED,
            mode="forecast",
            ignition_point=ORIGIN,
        )


def test_forecast_requires_ignition_point() -> None:
    with pytest.raises(ValueError, match="ignition_point"):
        reconstruct_fire_exposure(
            _parcels(), mode="forecast", wind_dir_deg=WIND_DIR, wind_speed_kmh=WIND_SPEED
        )


def test_forecast_requires_wind() -> None:
    with pytest.raises(ValueError, match="wind"):
        reconstruct_fire_exposure(_parcels(), mode="forecast", ignition_point=ORIGIN)


def test_reconstruction_requires_perimeter() -> None:
    with pytest.raises(ValueError, match="requires the observed final fire_perimeter"):
        reconstruct_fire_exposure(
            _parcels(),
            mode="reconstruction",
            wind_dir_deg=WIND_DIR,
            wind_speed_kmh=WIND_SPEED,
        )


def test_unknown_mode_raises() -> None:
    with pytest.raises(ValueError, match="unknown mode"):
        reconstruct_fire_exposure(
            _parcels(),
            mode="peek",
            ignition_point=ORIGIN,
            wind_dir_deg=WIND_DIR,
            wind_speed_kmh=WIND_SPEED,
        )


def test_forecast_engine_matches_ablation_kernel() -> None:
    """reconstruct_fire_exposure(mode='forecast') is byte-identical to the shared
    perimeter-blind kernel the ablation's leg A calls."""
    parcels = _parcels()
    rasters = load_rasters({"dem": None, "fuel": None, "canopy": None, "ndvi": None})
    expected = score_forecast_exposure(
        parcels,
        rasters,
        ignition_point=ORIGIN,
        wind_dir_deg=WIND_DIR,
        wind_speed_kmh=WIND_SPEED,
        use_wind_cone=False,
    )
    got = reconstruct_fire_exposure(
        parcels,
        mode="forecast",
        ignition_point=ORIGIN,
        wind_dir_deg=WIND_DIR,
        wind_speed_kmh=WIND_SPEED,
    )
    pd.testing.assert_series_equal(got["intensity_score"], expected["intensity_score"])
