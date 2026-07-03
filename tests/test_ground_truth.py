from __future__ import annotations

from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
GROUND_TRUTH = ROOT / "data" / "raw" / "camp_fire_full_with_addresses.csv"


@pytest.mark.skipif(not GROUND_TRUTH.exists(), reason="locked ground truth data is absent")
def test_ground_truth_loader_excludes_exactly_29_happy_camp_records() -> None:
    pytest.importorskip("pandas")
    from src.validation.ground_truth import load_ground_truth

    df = load_ground_truth(GROUND_TRUTH)

    assert len(df) == 23624
    assert df.attrs["excluded_count"] == 29
    assert {
        record["incident_name"] for record in df.attrs["excluded_records"]
    } == {"Happy Camp Complex"}
