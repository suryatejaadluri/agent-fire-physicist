from __future__ import annotations

from pathlib import Path

import pytest

from scripts.ablation_perimeter_blind import (
    FINAL_PERIMETER_REL,
    assert_blind_scoring_source_is_perimeter_free,
    assert_no_final_perimeter_in_blind_inputs,
    assert_output_not_under_data_root,
    origin_decay_score,
    wind_exposure_from_origin,
)
from src.config import CAMP_FIRE


def test_blind_input_guard_rejects_final_perimeter(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    perimeter = data_root / FINAL_PERIMETER_REL

    with pytest.raises(RuntimeError, match="final perimeter"):
        assert_no_final_perimeter_in_blind_inputs(data_root, [perimeter])


def test_output_guard_rejects_writes_under_data_root(tmp_path: Path) -> None:
    data_root = tmp_path / "locked-data"

    with pytest.raises(RuntimeError, match="read-only data root"):
        assert_output_not_under_data_root(data_root, [data_root / "receipt.json"])


def test_output_guard_allows_worktree_outputs(tmp_path: Path) -> None:
    data_root = tmp_path / "locked-data"
    worktree_output = tmp_path / "worktree" / "results" / "receipt.json"

    assert_output_not_under_data_root(data_root, [worktree_output])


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


def test_blind_scoring_source_guard_passes_current_source() -> None:
    assert_blind_scoring_source_is_perimeter_free()
