from __future__ import annotations

import json

import numpy as np
import pandas as pd

from scripts.run_blind_spot_agent_probe import (
    allocate_intermediate_counts,
    build_probe_sample,
    openclaw_temperature_flag,
    write_sample_inputs,
)


def _synthetic_scored_rows() -> pd.DataFrame:
    rows = []
    distances = np.linspace(0.01, 0.99, 40)
    ordinals = (
        [0, 0, 0, 0, 0, 0, 1, 1, 2, 3]
        + [0, 0, 0, 0, 0, 0, 1, 1, 2, 3]
        + [0, 0, 0, 0, 0, 0, 1, 1, 2, 1]
        + [0, 0, 0, 0, 0, 0, 1, 1, 2, 1]
    )
    for idx, (distance_score, ordinal) in enumerate(zip(distances, ordinals, strict=True)):
        rows.append(
            {
                "lat": 39.7 + idx * 0.0001,
                "lon": -121.6 - idx * 0.0001,
                "damage_ordinal": ordinal,
                "damage_class": {
                    0: "No Damage",
                    1: "Affected",
                    2: "Minor",
                    3: "Major",
                }[ordinal],
                "is_intermediate": ordinal in {1, 2, 3},
                "is_no_damage": ordinal == 0,
                "is_destroyed_ordinal": False,
                "distance_score": float(distance_score),
                "intensity_score": float(1.0 - distance_score),
                "distance_to_edge_m": float(distance_score * 1000),
                "canopy_cover_pct": float(idx),
                "vegetation_dryness": float(idx / 40),
                "ember_exposure": float(idx / 50),
                "wind_exposure": float(idx / 60),
                "estimated_heat_flux_kw": float(idx / 70),
                "fireline_intensity_kw_m": float(idx / 80),
                "cascade_potential": float(idx / 90),
                "building_spacing_score": float(idx / 100),
            }
        )
    return pd.DataFrame(rows)


def test_allocate_intermediate_counts_matches_pr16_population_proportions() -> None:
    counts = allocate_intermediate_counts({1: 626, 2: 101, 3: 27}, 150)

    assert counts == {1: 125, 2: 20, 3: 5}


def test_build_probe_sample_stratifies_and_matches_distance_bands() -> None:
    sample, summary = build_probe_sample(
        _synthetic_scored_rows(),
        intermediate_target=8,
        no_damage_target=8,
        seed=7,
        distance_bands=4,
    )

    assert len(sample) == 16
    assert int(sample["is_intermediate"].sum()) == 8
    assert int((sample["damage_ordinal"] == 0).sum()) == 8
    assert summary["intermediate_class_targets"] == {
        "Affected": 5,
        "Minor": 2,
        "Major": 1,
    }
    assert (
        summary["selected_distance_band_counts"]["intermediate"]
        == summary["selected_distance_band_counts"]["no_damage"]
    )


def test_write_sample_inputs_keeps_agent_csv_label_free(tmp_path) -> None:
    sample, _ = build_probe_sample(
        _synthetic_scored_rows(),
        intermediate_target=8,
        no_damage_target=8,
        seed=11,
        distance_bands=4,
    )
    sample_csv = tmp_path / "agent_input.csv"
    manifest = tmp_path / "manifest.json"

    write_sample_inputs(sample, sample_csv, manifest)

    agent_rows = pd.read_csv(sample_csv)
    assert list(agent_rows.columns) == [
        "objectid",
        "lat",
        "lon",
        "address",
        "year_built",
        "structure_type",
    ]
    forbidden = {
        "damage_class",
        "damage_ordinal",
        "is_intermediate",
        "intensity_score",
        "distance_score",
    }
    assert forbidden.isdisjoint(agent_rows.columns)

    labels = json.loads(manifest.read_text(encoding="utf-8"))["labels"]
    assert len(labels) == len(sample)
    assert {"damage_class", "damage_ordinal", "is_intermediate"} <= set(labels[0])


def test_openclaw_temperature_flag_detects_supported_cli_option() -> None:
    help_text = """
    Options:
      --json
      --model <provider/model>
      --temperature <value>
    """

    assert openclaw_temperature_flag(help_text) == "--temperature"


def test_openclaw_temperature_flag_blocks_current_cli_without_temperature() -> None:
    help_text = """
    Options:
      --json
      --model <provider/model>
      --prompt <text>
      --thinking <level>
    """

    assert openclaw_temperature_flag(help_text) is None
