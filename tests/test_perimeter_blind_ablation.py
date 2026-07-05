from __future__ import annotations

from pathlib import Path

import pytest

from scripts.ablation_perimeter_blind import (
    FINAL_PERIMETER_REL,
    assert_no_final_perimeter_in_blind_inputs,
    origin_decay_score,
    wind_exposure_from_origin,
)
from src.config import CAMP_FIRE


def test_blind_input_guard_rejects_final_perimeter() -> None:
    with pytest.raises(RuntimeError, match="final perimeter"):
        assert_no_final_perimeter_in_blind_inputs([Path(FINAL_PERIMETER_REL)])


def test_origin_decay_is_monotonic() -> None:
    assert origin_decay_score(0.0) > origin_decay_score(1000.0) > origin_decay_score(10000.0)


def test_wind_cone_peaks_downwind_from_origin() -> None:
    origin_lon, origin_lat = CAMP_FIRE["origin"]
    downwind_lon = origin_lon - 0.02
    downwind_lat = origin_lat - 0.02
    upwind_lon = origin_lon + 0.02
    upwind_lat = origin_lat + 0.02

    assert wind_exposure_from_origin(downwind_lon, downwind_lat) > 0.8
    assert wind_exposure_from_origin(upwind_lon, upwind_lat) == 0.0
