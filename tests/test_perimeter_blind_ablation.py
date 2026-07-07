from __future__ import annotations

from pathlib import Path

import pytest

from scripts.ablation_perimeter_blind import (
    FORBIDDEN_BLIND_SOURCE_TOKENS,
    _scan_forbidden_perimeter_tokens,
    assert_blind_scoring_source_is_perimeter_free,
    assert_no_final_perimeter_in_blind_inputs,
    assert_output_not_under_data_root,
    origin_decay_score,
    wind_exposure_from_origin,
)
from src.config import CAMP_FIRE


def test_blind_input_guard_rejects_final_perimeter(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    perimeter = data_dir / "processed" / "camp_fire_final.geojson"

    with pytest.raises(RuntimeError, match="final perimeter"):
        assert_no_final_perimeter_in_blind_inputs(data_dir, [perimeter])


def test_blind_input_guard_allows_pre_event_inputs(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    inputs = [
        data_dir / "raw" / "camp_fire_full_with_addresses.csv",
        data_dir / "external" / "dem" / "paradise_dem_3dep.tif",
        data_dir / "external" / "landfire" / "fbfm40.tif",
    ]

    # Pre-event, perimeter-free inputs must pass untouched.
    assert_no_final_perimeter_in_blind_inputs(data_dir, inputs)


def test_output_guard_rejects_writes_under_data_root(tmp_path: Path) -> None:
    data_dir = tmp_path / "locked-data"

    with pytest.raises(RuntimeError, match="read-only data root"):
        assert_output_not_under_data_root(data_dir, [data_dir / "receipt.json"])


def test_output_guard_rejects_data_root_itself(tmp_path: Path) -> None:
    data_dir = tmp_path / "locked-data"

    with pytest.raises(RuntimeError, match="read-only data root"):
        assert_output_not_under_data_root(data_dir, [data_dir])


def test_output_guard_allows_worktree_outputs(tmp_path: Path) -> None:
    data_dir = tmp_path / "locked-data"
    worktree_output = tmp_path / "worktree" / "results" / "receipt.json"

    assert_output_not_under_data_root(data_dir, [worktree_output])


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
    # The real forecast kernel + geometry helpers must be perimeter-free today.
    assert_blind_scoring_source_is_perimeter_free()


def test_blind_scoring_source_scan_detects_forbidden_token() -> None:
    # Deliberate misuse: a blind-path source that reaches for the final perimeter
    # must be flagged by every forbidden token it contains.
    dirty = (
        "def compute_blind_leg(...):\n"
        "    perim = load_fire_perimeter(data_root / 'camp_fire_final.geojson')\n"
        "    d = signed_distance_to_perimeter(centroid, perim)\n"
        "    w = compute_wind_exposure_perimeter(centroid, perim)\n"
    )
    offenders = _scan_forbidden_perimeter_tokens(dirty)

    assert set(offenders) == FORBIDDEN_BLIND_SOURCE_TOKENS


def test_clean_source_has_no_forbidden_tokens() -> None:
    clean = "def f():\n    return origin_decay_score(distance_m)\n"

    assert _scan_forbidden_perimeter_tokens(clean) == []
