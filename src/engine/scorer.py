"""
Combined scoring pipeline.
Orchestrates the 4-layer reasoning engine to produce final triage scores.
"""

import pandas as pd
import numpy as np

from src.config import CAMP_FIRE
from src.engine.physics import calculate_exposure
from src.engine.confidence import calculate_confidence


def score_buildings(
    buildings_df: pd.DataFrame,
    fire_perimeter,
    fire_origin: tuple = None,
    wind_speed_kmh: float = None,
    wind_dir_deg: float = None,
) -> pd.DataFrame:
    """
    Score all buildings using the physics engine.

    Args:
        buildings_df: DataFrame with lat, lon columns (and optionally vulnerability_score)
        fire_perimeter: Shapely geometry of fire perimeter
        fire_origin: (lon, lat) of fire origin
        wind_speed_kmh: Wind speed
        wind_dir_deg: Wind direction in degrees

    Returns:
        DataFrame with physics scores added.
    """
    fire_origin = fire_origin or CAMP_FIRE["origin"]
    wind_speed_kmh = wind_speed_kmh or CAMP_FIRE["wind_speed_kmh"]
    wind_dir_deg = wind_dir_deg or CAMP_FIRE["wind_direction_deg"]

    results = []
    total = len(buildings_df)

    for i, (_, row) in enumerate(buildings_df.iterrows()):
        if (i + 1) % 5000 == 0:
            print(f"  Scoring {i + 1}/{total}...")

        exposure = calculate_exposure(
            building_lon=row["lon"],
            building_lat=row["lat"],
            fire_perimeter=fire_perimeter,
            fire_origin=fire_origin,
            wind_speed_kmh=wind_speed_kmh,
            wind_dir_deg=wind_dir_deg,
            slope_degrees=row.get("slope_degrees", 0),
            fuel_model=int(row.get("fuel_model", 9)),
        )

        # Add vulnerability if available
        vuln = row.get("vulnerability_score", 0)
        vuln_factor = vuln / 6.0 if vuln else 0.0

        # Adjust physics score with vulnerability
        adjusted_score = exposure["physics_score"] * 0.85 + vuln_factor * 0.15

        # Confidence
        has_slope = pd.notna(row.get("slope_degrees"))
        has_fuel = pd.notna(row.get("fuel_model"))
        has_vuln = pd.notna(row.get("vulnerability_score"))
        completeness = (3 + has_slope + has_fuel + has_vuln) / 6.0

        conf = calculate_confidence(adjusted_score, completeness)

        results.append({
            **exposure,
            "vulnerability_score": vuln,
            "adjusted_score": min(1.0, max(0.0, adjusted_score)),
            "confidence": conf["confidence"],
            "confidence_reasoning": conf["reasoning"],
        })

    scores_df = pd.DataFrame(results)
    return pd.concat([buildings_df.reset_index(drop=True), scores_df], axis=1)
