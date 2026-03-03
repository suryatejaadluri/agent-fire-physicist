#!/usr/bin/env python3
"""
Run full validation pipeline on Camp Fire 2018 data.
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd

from src.config import CAMP_FIRE, PROCESSED_DIR, RAW_DIR
from src.spatial.analysis import load_fire_perimeter
from src.validation.ground_truth import load_ground_truth
from src.engine.scorer import score_buildings
from src.validation.metrics import evaluate_model, calculate_precision_recall
from src.validation.report import generate_validation_report


def main():
    print("=" * 70)
    print("FULL VALIDATION: GeoAI Triage Engine vs Camp Fire Ground Truth")
    print("=" * 70)

    # Load fire perimeter
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    print(f"\nLoading fire perimeter from: {perimeter_path}")
    perimeter = load_fire_perimeter(perimeter_path)

    # Load ground truth
    print("\nLoading ground truth...")
    gt_df = load_ground_truth()

    # Score all ground truth buildings
    print(f"\nScoring {len(gt_df)} buildings...")
    scored_df = score_buildings(
        gt_df[["lat", "lon"]].copy(),
        perimeter,
    )

    # Merge with ground truth labels
    scored_df["is_destroyed"] = gt_df["is_destroyed"].values
    scored_df["damage"] = gt_df["damage"].values

    # Filter to inside perimeter for meaningful evaluation
    inside = scored_df[scored_df["distance_to_edge_m"] < 0]
    print(f"\nBuildings inside perimeter: {len(inside)}")

    # Evaluate
    scores = inside["physics_score"].values
    labels = inside["is_destroyed"].astype(int).values

    metrics = evaluate_model(scores, labels, "Physics Engine v3")

    # Generate report
    generate_validation_report(metrics)

    print("\nDone!")


if __name__ == "__main__":
    main()
