#!/usr/bin/env python3
"""Evaluation-only dumb baselines for the Camp Fire reconstruction run."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.validate_reconstruction import (  # noqa: E402
    compute_auc,
    distance_baseline,
    load_data,
    run_reconstruction,
    _get_raster_paths,
)
from src.config import FUEL_LOADS_KG_M2, SB40_TO_FUEL_LOAD  # noqa: E402


def _normalize(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    finite = np.isfinite(values)
    if not finite.any():
        return np.zeros_like(values, dtype=float)

    lo = float(values[finite].min())
    hi = float(values[finite].max())
    if hi == lo:
        return np.zeros_like(values, dtype=float)

    normalized = (values - lo) / (hi - lo)
    return np.clip(normalized, 0.0, 1.0)


def _fuel_load_for_model(fuel_model: float) -> float:
    try:
        model = int(fuel_model)
    except (TypeError, ValueError):
        return FUEL_LOADS_KG_M2[9]
    if model in SB40_TO_FUEL_LOAD:
        return SB40_TO_FUEL_LOAD[model]
    return FUEL_LOADS_KG_M2.get(model, FUEL_LOADS_KG_M2[9])


def static_fuel_canopy_proxy(result_df) -> np.ndarray:
    """Pre-fire static proxy using vegetation rasters only, no perimeter features."""
    raw_fuel = result_df["raw_fuel_model"].fillna(result_df["fuel_model"]).values
    fuel_loads = np.asarray([_fuel_load_for_model(value) for value in raw_fuel], dtype=float)
    fuel_score = _normalize(fuel_loads)

    canopy_score = np.clip(result_df["canopy_cover_pct"].fillna(30.0).values / 100.0, 0.0, 1.0)
    return np.clip(0.5 * fuel_score + 0.5 * canopy_score, 0.0, 1.0)


def print_table(rows: list[tuple[str, float]]) -> None:
    print("\nDUMB BASELINES -- evaluation only, no fitting")
    print("=" * 72)
    print(f"{'score':45s} {'AUC':>8s}")
    print("-" * 72)
    for name, auc in rows:
        print(f"{name:45s} {auc:8.6f}")
    print("=" * 72)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluation-only dumb baselines (distance-only, static fuel+canopy "
            "proxy, full engine) against the Camp Fire reconstruction run. "
            "No fitting. Requires the locked camp2018 data pack; refuses "
            "cleanly when the data is absent."
        )
    )
    parser.parse_args(argv)

    parcels_gdf, gt_df, fire_perimeter = load_data()
    raster_paths = _get_raster_paths()
    result_df = run_reconstruction(parcels_gdf, fire_perimeter, raster_paths)

    labels = gt_df["is_destroyed"].values.astype(float)

    distance_scores = distance_baseline(result_df)
    static_scores = static_fuel_canopy_proxy(result_df)
    inside_flag = (result_df["distance_to_edge_m"].values <= 0).astype(float)
    static_x_inside = static_scores * inside_flag
    full_engine = result_df["intensity_score"].values

    rows = [
        ("distance-only", compute_auc(distance_scores, labels)),
        ("static fuel+canopy proxy", compute_auc(static_scores, labels)),
        ("static fuel+canopy proxy x inside-perimeter flag", compute_auc(static_x_inside, labels)),
        ("full engine", compute_auc(full_engine, labels)),
    ]
    print_table(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
