#!/usr/bin/env python3
"""
Run full validation with ALL features: physics + terrain + vulnerability.
Uses the cleaned gold file which has vulnerability scores.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import numpy as np
import pandas as pd

from src.config import CAMP_FIRE, PROCESSED_DIR
from src.spatial.analysis import load_fire_perimeter
from src.engine.scorer import score_buildings
from src.validation.metrics import evaluate_model


def main():
    print("=" * 70)
    print("FULL VALIDATION: Physics + Terrain + Vulnerability")
    print("=" * 70)

    # Load fire perimeter
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    perimeter = load_fire_perimeter(perimeter_path)

    # Load cleaned ground truth (has vulnerability scores)
    clean_path = PROCESSED_DIR / "camp_fire_clean.csv"
    print(f"\nLoading cleaned ground truth from: {clean_path}")
    df = pd.read_csv(clean_path)
    print(f"  Loaded: {len(df)} rows")
    print(f"  Destroyed: {df['is_destroyed'].sum()} ({df['is_destroyed'].mean()*100:.1f}%)")
    print(f"  Vulnerability score range: {df['vulnerability_score'].min()}-{df['vulnerability_score'].max()}")

    # Score all buildings
    print(f"\nScoring {len(df)} buildings with all features...")
    buildings = df[["lat", "lon", "vulnerability_score"]].copy()
    scored = score_buildings(buildings, perimeter)

    # Merge labels
    scored["is_destroyed"] = df["is_destroyed"].values
    scored["damage"] = df["damage"].values

    # Filter to inside perimeter
    inside = scored[scored["distance_to_edge_m"] < 0].copy()
    print(f"\nBuildings inside perimeter: {len(inside)}")

    # Evaluate physics score
    scores = inside["physics_score"].values
    labels = inside["is_destroyed"].astype(int).values
    evaluate_model(scores, labels, "Physics Only (with terrain)")

    # Evaluate adjusted score (physics + vulnerability)
    adj_scores = inside["adjusted_score"].values
    evaluate_model(adj_scores, labels, "Physics + Vulnerability")

    # Vulnerability alone - use rank-based approach for discrete scores
    vuln = inside["vulnerability_score"].values
    from scipy import stats as sp_stats
    vuln_corr, vuln_p = sp_stats.spearmanr(vuln, labels)
    print(f"\n{'='*60}")
    print(f"MODEL: Vulnerability Only (baseline)")
    print(f"{'='*60}")
    print(f"  Spearman correlation: {float(np.ravel(vuln_corr)[0]):.3f}")
    print(f"  Mean destroyed vuln: {vuln[labels == 1].mean():.2f}")
    print(f"  Mean survived vuln: {vuln[labels == 0].mean():.2f}")

    # Distance-only baseline
    dist = inside["distance_score"].values
    evaluate_model(dist, labels, "Distance Only (baseline)")

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)


if __name__ == "__main__":
    main()
