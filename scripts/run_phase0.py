#!/usr/bin/env python3
"""
Phase 0 Experiment: Agent-Per-Building Reasoning

Orchestrates the full experiment:
1. Load edge cases (from select_edge_cases.py output or run selection)
2. Set up PhysicsToolkit with raster data
3. Run LLM agent on each building
4. Evaluate results
5. Generate report

Usage:
    # Run full experiment (select + agent + evaluate)
    python scripts/run_phase0.py

    # Use pre-selected edge cases
    python scripts/run_phase0.py --edge-cases results/phase0_edge_cases.json

    # Use a different model
    python scripts/run_phase0.py --model claude-opus-4-20250514
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import argparse
import json
import logging
from datetime import datetime, timezone

import geopandas as gpd

from src.config import CAMP_FIRE, PROCESSED_DIR, EXTERNAL_DIR
from src.spatial.analysis import load_fire_perimeter
from src.agent.tools import PhysicsToolkit, BuildingRecord
from src.agent.runner import run_phase0_experiment
from src.agent.evaluator import evaluate_experiment, format_experiment_report

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


def load_edge_cases(path: Path) -> list[dict]:
    """Load pre-selected edge cases from JSON."""
    with open(path) as f:
        return json.load(f)


def setup_toolkit(buildings: list[BuildingRecord], fire_perimeter) -> PhysicsToolkit:
    """Set up the PhysicsToolkit with all available raster data."""
    toolkit = PhysicsToolkit(
        fire_perimeter=fire_perimeter,
        buildings=buildings,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
    )

    # Load rasters (graceful fallback if missing)
    dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
    canopy_path = EXTERNAL_DIR / "nlcd" / "tree_canopy_cover.tif"
    ndvi_path = EXTERNAL_DIR / "ndvi" / "camp_fire_ndvi_pre.tif"
    fuel_path = EXTERNAL_DIR / "landfire" / "fbfm40.tif"

    toolkit.load_rasters(
        dem_path=dem_path if dem_path.exists() else None,
        canopy_path=canopy_path if canopy_path.exists() else None,
        ndvi_path=ndvi_path if ndvi_path.exists() else None,
        fuel_path=fuel_path if fuel_path.exists() else None,
    )

    # Compute neighborhood features
    building_gdf = gpd.GeoDataFrame(
        [{"building_id": b.building_id, "lat": b.lat, "lon": b.lon}
         for b in buildings],
        geometry=gpd.points_from_xy(
            [b.lon for b in buildings],
            [b.lat for b in buildings],
        ),
        crs="EPSG:4326",
    )
    building_gdf = building_gdf.set_index("building_id")

    try:
        toolkit.compute_neighborhoods(building_gdf)
    except Exception as e:
        logger.warning(f"Could not compute neighborhoods: {e}")

    # Set fixed formula scores
    fixed_scores = {}
    for b in buildings:
        fixed_scores[b.building_id] = {
            "fixed_formula_score": b.fixed_formula_score,
            "note": "Pre-computed score from the fixed-weight physics engine.",
            "inside_weights": {
                "distance": 0.35, "canopy": 0.20, "cascade": 0.15,
                "fireline": 0.15, "heat": 0.10, "ember": 0.05,
            },
            "outside_weights": {
                "distance": 0.40, "canopy": 0.20, "ember": 0.15,
                "heat": 0.10, "wind": 0.10, "cascade": 0.05,
            },
        }
    toolkit.set_fixed_scores(fixed_scores)

    return toolkit


def main():
    parser = argparse.ArgumentParser(description="Phase 0: Agent-Per-Building Experiment")
    parser.add_argument(
        "--edge-cases", type=Path, default=None,
        help="Path to pre-selected edge cases JSON. If not provided, runs selection.",
    )
    parser.add_argument(
        "--model", type=str, default=None,
        help="Anthropic model ID (default: claude-sonnet-4-6-20250514)",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=Path("results"),
        help="Directory for output files",
    )
    args = parser.parse_args()

    # ---- Step 1: Get edge cases ----
    if args.edge_cases and args.edge_cases.exists():
        logger.info(f"Loading edge cases from {args.edge_cases}")
        edge_case_dicts = load_edge_cases(args.edge_cases)
    else:
        logger.info("Running edge case selection...")
        from scripts.select_edge_cases import select_edge_cases
        edge_case_dicts = select_edge_cases()

    # Convert to BuildingRecord objects
    buildings = [
        BuildingRecord(
            building_id=b["building_id"],
            lat=b["lat"],
            lon=b["lon"],
            structure_type=b.get("structure_type", ""),
            address=b.get("address", ""),
            gt_damage=b.get("gt_damage", ""),
            gt_is_destroyed=b.get("gt_is_destroyed", False),
            fixed_formula_score=b.get("fixed_formula_score", 0.0),
        )
        for b in edge_case_dicts
    ]

    logger.info(f"Loaded {len(buildings)} edge-case buildings")

    # ---- Step 2: Set up toolkit ----
    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    fire_perimeter = load_fire_perimeter(perimeter_path)

    toolkit = setup_toolkit(buildings, fire_perimeter)

    # ---- Step 3: Run agent experiment ----
    logger.info("Starting Phase 0 experiment...")
    results = run_phase0_experiment(
        toolkit, buildings, model=args.model, fire_params=CAMP_FIRE,
    )

    # ---- Step 4: Evaluate ----
    summary = evaluate_experiment(results)
    report = format_experiment_report(summary)

    # ---- Step 5: Save results ----
    args.output_dir.mkdir(exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

    # Save full results JSON
    results_path = args.output_dir / f"phase0_results_{timestamp}.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2, default=str)
    logger.info(f"Results saved to {results_path}")

    # Save evaluation summary
    summary_path = args.output_dir / f"phase0_evaluation_{timestamp}.json"
    with open(summary_path, "w") as f:
        json.dump(summary, f, indent=2, default=str)
    logger.info(f"Evaluation saved to {summary_path}")

    # Save human-readable report
    report_path = args.output_dir / f"phase0_report_{timestamp}.txt"
    with open(report_path, "w") as f:
        f.write(report)
    logger.info(f"Report saved to {report_path}")

    # Print report
    print("\n" + report)

    # Return success/failure
    if summary["success_criteria_met"]:
        print("\n*** PHASE 0 SUCCESS — Agent reasoning beats fixed formula ***")
        print("*** Green light for Phase 1: Full DINS run ***")
        return 0
    else:
        print("\n*** PHASE 0 DID NOT MEET SUCCESS CRITERIA ***")
        print("*** Review per-building analysis for insights ***")
        return 1


if __name__ == "__main__":
    sys.exit(main())
