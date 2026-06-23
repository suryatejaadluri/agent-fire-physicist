#!/usr/bin/env python3
"""
Test harness for evaluating agent accuracy on 10 edge-case buildings.

Loads test buildings, pre-computed v2/v3 features, and ground truth.
Formats prompts, runs evaluation, and computes metrics.

Usage:
    # Output formatted prompts as JSON (no API key needed)
    python src/agent/test_harness.py --prompts-only

    # Evaluate with pre-computed predictions
    python src/agent/test_harness.py --predictions results/predictions.json

    # Full run with Claude API
    python src/agent/test_harness.py --run --model claude-sonnet-4-6-20250514
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import argparse
import json
import csv
import logging
from datetime import datetime, timezone
from typing import Optional

from src.agent.prompt_v2 import build_visual_vulnerability_context

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def load_ground_truth():
    """Load ground truth mapping building_id -> actual outcome (1=destroyed, 0=survived)."""
    gt_path = DATA_DIR / "ground_truth.json"
    with open(gt_path) as f:
        return json.load(f)


def load_test_buildings_csv():
    """Load test buildings from CSV with all columns including construction details."""
    csv_path = DATA_DIR / "test_buildings_10.csv"
    buildings = []
    with open(csv_path) as f:
        reader = csv.DictReader(f)
        for row in reader:
            buildings.append(row)
    return buildings


def load_v2_features():
    """Load pre-computed v2 features JSON."""
    feat_path = DATA_DIR / "test_buildings_10_features_v2.json"
    with open(feat_path) as f:
        return json.load(f)


def load_v3_features():
    """Load v3 features JSON if available."""
    feat_path = DATA_DIR / "test_buildings_10_features_v3.json"
    if feat_path.exists():
        with open(feat_path) as f:
            return json.load(f)
    return None


def load_visual_vulnerability(path: Path):
    """
    Load optional visual vulnerability features keyed by building_id.

    Accepts either:
    - {"1": {...}, "2": {...}}
    - [{"building_id": 1, ...}, {"building_id": 2, ...}]
    """
    with open(path) as f:
        raw = json.load(f)

    if isinstance(raw, dict):
        records = raw.get("buildings", raw)
        if isinstance(records, list):
            return _index_visual_records(records)
        return {str(building_id): features for building_id, features in records.items()}

    if isinstance(raw, list):
        return _index_visual_records(raw)

    raise ValueError("Visual vulnerability JSON must be an object or list")


def _index_visual_records(records):
    indexed = {}
    for record in records:
        building_id = record.get("building_id")
        if building_id is None:
            raise ValueError("Visual vulnerability record missing building_id")
        indexed[str(building_id)] = record
    return indexed


def get_dins_construction_details(csv_row):
    """Extract DINS construction details from the test CSV row."""
    details = {}

    # Raw DINS fields
    exterior_siding = csv_row.get("exterior_siding", "").strip()
    roof = csv_row.get("roof", "").strip()

    if exterior_siding:
        details["exterior_siding"] = exterior_siding
    if roof:
        details["roof_material"] = roof

    # Binary vulnerability flags
    bool_fields = {
        "roof_combustible": "roof_is_combustible",
        "eaves_open": "eaves_are_open",
        "has_combustible_deck": "has_combustible_deck",
        "single_pane_windows": "has_single_pane_windows",
        "combustible_siding": "has_combustible_siding",
        "has_combustible_fence": "has_combustible_fence",
    }

    for csv_key, detail_key in bool_fields.items():
        val = csv_row.get(csv_key, "").strip()
        if val and val.lower() not in ("nan", ""):
            details[detail_key] = val.lower() == "true"

    # Vulnerability score
    vuln = csv_row.get("vulnerability_score", "").strip()
    if vuln and vuln != "nan":
        details["dins_vulnerability_score"] = int(float(vuln))

    return details


def format_building_prompt(building_features, csv_row, system_prompt,
                           include_construction=True,
                           visual_vulnerability=None):
    """
    Format a single building's features into a prompt for the agent.

    Returns a dict with system_prompt, user_message, and metadata.
    Does NOT include ground truth damage labels.
    """
    features = building_features["features"]
    building_id = building_features["building_id"]
    address = building_features.get("address", "")
    scenario = building_features.get("scenario", "")

    # Build the user message with all feature data
    lines = []
    lines.append("## Fire Event: Camp Fire (November 8, 2018)")
    lines.append("- Wind: 35.8 km/h from 54 deg (NE Diablo winds)")
    lines.append("- Peak spread rate: 80 football fields per minute")
    lines.append("- Max spotting distance: 6.3 km")
    lines.append("- Total area burned: 153,336 acres")
    lines.append("- Structures destroyed: 18,804")
    lines.append("")
    lines.append("## Building Under Analysis: %d" % building_id)
    lines.append("- Address: %s" % address)
    lines.append("")

    # Fire exposure
    fe = features.get("fire_exposure", {})
    lines.append("### Fire Exposure")
    lines.append("- Inside perimeter: %s" % fe.get("inside_perimeter"))
    dist = fe.get("distance_to_edge_m", 0)
    lines.append("- Distance to perimeter edge: %.1f m (%s by %.0f m)" % (
        abs(dist), "inside" if dist < 0 else "outside", abs(dist)))

    # Use v3 exposure annotations if available, otherwise compute inline
    if fe.get("exposure_class"):
        lines.append("- Exposure class: %s" % fe["exposure_class"])
        if fe.get("estimated_exposure_duration_hours"):
            lines.append("- Estimated exposure duration: %.1f hours" % fe["estimated_exposure_duration_hours"])
        if fe.get("exposure_note"):
            lines.append("- %s" % fe["exposure_note"])
    elif dist < 0:
        abs_dist = abs(dist)
        if abs_dist > 3000:
            lines.append("- **DEEP INTERIOR**: %.1f km inside perimeter = HOURS of sustained fire exposure" % (abs_dist / 1000))
            lines.append("  Even fire-resistant buildings face prolonged ember bombardment and radiant heat")
        elif abs_dist > 1000:
            lines.append("- INTERIOR: %.1f km inside = extended fire exposure period" % (abs_dist / 1000))

    lines.append("- Nearest perimeter bearing: %.1f deg" % fe.get("nearest_perimeter_bearing_deg", 0))
    lines.append("")

    # v3: Defense actions
    defense = features.get("defense_actions", {})
    if defense.get("action"):
        lines.append("### Defense Actions")
        lines.append("- Action: %s" % defense["action"])
        if defense.get("note"):
            lines.append("- %s" % defense["note"])
        lines.append("")

    # v3: Wildland exposure flag
    wildland = features.get("wildland_exposure", {})
    if wildland.get("isolated_in_wildland"):
        lines.append("### Wildland Exposure WARNING")
        lines.append("- %s" % wildland.get("note", "Isolated building in wildland fuel"))
        lines.append("")

    # Terrain
    terrain = features.get("terrain", {})
    lines.append("### Terrain")
    if terrain.get("note"):
        lines.append("- NOTE: %s" % terrain["note"])
    else:
        lines.append("- Elevation: %.1f m" % (terrain.get("elevation_m") or 0))
        lines.append("- Slope: %.1f degrees" % (terrain.get("slope_degrees") or 0))
        lines.append("- Aspect: %.1f degrees" % (terrain.get("aspect_degrees") or 0))
        lines.append("- Terrain class: %s" % terrain.get("terrain_class", "unknown"))
    lines.append("")

    # Vegetation
    veg = features.get("vegetation", {})
    lines.append("### Vegetation & Fuel")
    lines.append("- Fuel model: %s" % veg.get("fuel_model_name", "unknown"))
    spread = veg.get("spread_rate_m_per_min") or 0
    lines.append("- Spread rate: %.1f m/min" % spread)
    lines.append("- Flame length: %.1f m" % (veg.get("flame_length_m") or 0))
    lines.append("- Ember generation potential: %s" % veg.get("ember_generation", "unknown"))
    lines.append("- NDVI: %.4f" % (veg.get("ndvi") or 0))
    lines.append("- Canopy cover: %.0f%%" % (veg.get("canopy_cover_pct") or 0))

    # Flag direct wildland exposure for isolated edge buildings
    if spread > 2.0 and features.get("neighborhood", {}).get("neighbors_within_100m", 0) == 0:
        lines.append("- **WARNING**: Fast-spreading wildland fuel (%.1f m/min) with NO neighboring structures" % spread)
        lines.append("  This building faces DIRECT wildfire exposure with no urban buffer")
    lines.append("")

    # Wind
    wind = features.get("wind", {})
    lines.append("### Wind Exposure")
    lines.append("- Wind speed: %.1f km/h" % (wind.get("wind_speed_kmh") or 0))
    lines.append("- Wind direction: %.0f degrees" % (wind.get("wind_direction_deg") or 0))
    lines.append("- Is downwind: %s" % wind.get("is_downwind", False))
    lines.append("- Wind alignment score: %.3f" % (wind.get("wind_alignment_score") or 0))
    lines.append("- Ember reach estimate: %.0f m" % (wind.get("ember_reach_estimate_m") or 0))
    lines.append("")

    # Building characteristics
    bldg = features.get("building", {})
    lines.append("### Building Characteristics")
    lines.append("- Year built: %s" % bldg.get("year_built"))
    lines.append("- Code era: %s" % bldg.get("code_era"))
    lines.append("- Era survival rate: %.3f" % (bldg.get("era_survival_rate") or 0))
    lines.append("- Structure type: %s" % bldg.get("structure_type"))

    # NSI enrichment
    nsi = features.get("nsi_enrichment", {})
    if nsi.get("construction_material"):
        lines.append("- NSI construction material: %s" % nsi["construction_material"])
    if nsi.get("foundation_type"):
        lines.append("- NSI foundation type: %s" % nsi["foundation_type"])
        # Highlight slab foundations as protective
        if nsi["foundation_type"] == "Slab":
            lines.append("  (Slab foundations resist ember intrusion better than crawlspace)")
    if nsi.get("num_stories"):
        lines.append("- Stories: %s" % nsi["num_stories"])
    if nsi.get("sqft"):
        lines.append("- Square footage: %.0f" % nsi["sqft"])
    if nsi.get("nsi_reliable") is not None:
        lines.append("- NSI match reliable: %s (distance: %.1f m)" % (
            nsi.get("nsi_reliable"), nsi.get("nsi_match_distance_m", 0)))
    if nsi.get("note"):
        lines.append("- NSI note: %s" % nsi["note"])
    lines.append("")

    # DINS construction details - prefer v3 features if available, fall back to CSV
    dins_v3 = features.get("dins_construction", {})
    if include_construction:
        if dins_v3:
            # Use v3 enriched DINS data
            lines.append("### DINS Construction Assessment")
            if dins_v3.get("field_inspected"):
                lines.append("- **Assessment status: FIELD-INSPECTED** (detailed construction data available)")
                details = dins_v3.get("details", {})
                for key, val in details.items():
                    nice_key = key.replace("_", " ").title()
                    lines.append("- %s: %s" % (nice_key, val))
                lines.append("- Vulnerability score: %s (measured)" % dins_v3.get("vulnerability_score_raw", "unknown"))
            else:
                lines.append("- **Assessment status: NOT INSPECTED** (construction details were not recorded)")
                lines.append("- %s" % dins_v3.get("note", ""))
            lines.append("")
        else:
            # Fall back to CSV-based extraction
            dins_details = get_dins_construction_details(csv_row)
            if dins_details:
                lines.append("### DINS Construction Assessment")
                has_real_data = bool(dins_details.get("exterior_siding") or dins_details.get("roof_material"))
                if has_real_data:
                    lines.append("- **Assessment status: FIELD-INSPECTED** (detailed construction data available)")
                    for key, val in dins_details.items():
                        nice_key = key.replace("_", " ").title()
                        lines.append("- %s: %s" % (nice_key, val))
                else:
                    lines.append("- **Assessment status: NOT INSPECTED** (construction details were not recorded)")
                    lines.append("- NOTE: DINS inspectors often skipped detailed assessment of surviving structures.")
                    lines.append("  Only 15%% of survived buildings have construction data. The vulnerability score")
                    lines.append("  of %d is a DEFAULT for missing data, not a measured value." % dins_details.get("dins_vulnerability_score", 0))
                    lines.append("  Do NOT assume this building has good construction just because binary flags show False.")
                    for key, val in dins_details.items():
                        if "vulnerability" not in key:
                            nice_key = key.replace("_", " ").title()
                            lines.append("- %s: %s (DEFAULT - not inspected)" % (nice_key, val))
                lines.append("")

    # v3: Construction quality assessment
    cq = features.get("construction_quality", {})
    if cq:
        lines.append("### Construction Quality Assessment")
        if cq.get("material_class"):
            lines.append("- Material class: %s" % cq["material_class"].upper())
            lines.append("  %s" % cq.get("material_note", ""))
        if cq.get("foundation_class"):
            lines.append("- Foundation class: %s" % cq["foundation_class"].upper())
            lines.append("  %s" % cq.get("foundation_note", ""))
        lines.append("")

    visual_ctx = build_visual_vulnerability_context(visual_vulnerability)
    if visual_ctx:
        lines.append(visual_ctx.rstrip())
        lines.append("")

    # Neighborhood
    nbr = features.get("neighborhood", {})
    lines.append("### Neighborhood Context")
    lines.append("- Neighbors within 10m: %s" % nbr.get("neighbors_within_10m", 0))
    lines.append("- Neighbors within 30m: %s" % nbr.get("neighbors_within_30m", 0))
    lines.append("- Neighbors within 100m: %s" % nbr.get("neighbors_within_100m", 0))
    lines.append("- Mean distance to 5 nearest: %.1f m" % (nbr.get("mean_distance_5nn_m") or 0))
    min_sep = nbr.get("min_separation_m")
    if min_sep is not None:
        lines.append("- Min separation: %.1f m" % min_sep)
        if min_sep > 20:
            lines.append("  (Above 20m critical radiant heat threshold)")
    else:
        lines.append("- Min separation: N/A")
    lines.append("- Destroyed within 100m: %s" % nbr.get("neighbors_destroyed_within_100m", 0))
    dest_frac = nbr.get("destruction_fraction_100m") or 0
    lines.append("- Destruction fraction (100m): %.1f%%" % (dest_frac * 100))

    # Contextualize destruction fraction with separation
    if dest_frac > 0.9 and min_sep is not None and min_sep > 20:
        lines.append("  **HIGH destruction BUT adequate separation (%.1fm > 20m) reduces radiant heat transfer**" % min_sep)
    elif dest_frac > 0.9:
        lines.append("  **EXTREME neighborhood destruction**")
    adj_destroyed = nbr.get("any_adjacent_destroyed", False)
    lines.append("- Any adjacent destroyed: %s" % adj_destroyed)
    if dest_frac > 0.8 and not adj_destroyed:
        lines.append("  (No IMMEDIATELY adjacent structure was destroyed — all destroyed buildings are 20m+ away)")
    lines.append("- Position: %s" % nbr.get("position", "unknown"))
    if nbr.get("note"):
        lines.append("- Note: %s" % nbr["note"])
    lines.append("")

    # Neighbor quality
    nq = features.get("neighbor_quality", {})
    if nq.get("neighbors_count"):
        lines.append("### Neighbor Quality")
        lines.append("- Mean year built: %s" % nq.get("neighbors_mean_year_built"))
        lines.append("- Pct pre-1997: %s%%" % nq.get("neighbors_pct_pre1997"))
        lines.append("- Pct post-2008: %s%%" % nq.get("neighbors_pct_post2008"))
        lines.append("- Mean vulnerability: %s" % nq.get("neighbors_mean_vulnerability"))
        lines.append("- Pct mobile home: %s%%" % nq.get("neighbors_pct_mobile_home"))
        lines.append("")

    # Defensible space
    ds = features.get("defensible_space", {})
    lines.append("### Defensible Space (NDVI-based)")
    lines.append("- Zone 0 (0-5m): NDVI %.4f" % (ds.get("ndvi_zone0_5m") or 0))
    lines.append("- Zone 1 (5-15m): NDVI %.4f" % (ds.get("ndvi_zone1_15m") or 0))
    lines.append("- Zone 2 (15-30m): NDVI %.4f" % (ds.get("ndvi_zone2_30m") or 0))
    lines.append("- Zone 3 (30-100m): NDVI %.4f" % (ds.get("ndvi_zone3_100m") or 0))
    lines.append("- Clearance score: %.3f (1.0 = excellent clearance)" % (ds.get("clearance_score") or 0))
    lines.append("")

    lines.append("Analyze this building. Provide your structured JSON assessment with risk_score, predicted_outcome, and reasoning.")

    user_message = "\n".join(lines)

    return {
        "building_id": building_id,
        "address": address,
        "system_prompt": system_prompt,
        "user_message": user_message,
        "metadata": {
            "scenario": scenario,
            "structure_type": bldg.get("structure_type", ""),
            "year_built": bldg.get("year_built"),
        }
    }


def compute_metrics(predictions, ground_truth):
    """
    Compute accuracy and AUC from predictions vs ground truth.

    Args:
        predictions: dict of building_id -> risk_score (0-1)
        ground_truth: dict of building_id -> actual outcome (1=destroyed, 0=survived)

    Returns:
        Dict with accuracy (at 0.5 threshold), AUC, and per-building results.
    """
    results = []
    y_true = []
    y_scores = []

    for bid, gt in sorted(ground_truth.items()):
        bid_str = str(bid)
        score = predictions.get(bid_str, predictions.get(int(bid_str) if bid_str.isdigit() else bid_str, None))
        if score is None:
            logger.warning("No prediction for building %s" % bid_str)
            continue

        gt_val = int(gt)
        predicted = 1 if score >= 0.5 else 0
        correct = predicted == gt_val

        results.append({
            "building_id": bid_str,
            "ground_truth": gt_val,
            "predicted_score": score,
            "predicted_label": predicted,
            "correct": correct,
        })

        y_true.append(gt_val)
        y_scores.append(score)

    # Accuracy at 0.5 threshold
    n_correct = sum(1 for r in results if r["correct"])
    accuracy = n_correct / len(results) if results else 0.0

    # AUC (manual computation without sklearn)
    auc = compute_auc_manual(y_true, y_scores)

    # Find misses
    misses = [r for r in results if not r["correct"]]

    return {
        "accuracy_at_0.5": accuracy,
        "n_correct": n_correct,
        "n_total": len(results),
        "auc": auc,
        "per_building": results,
        "misses": misses,
    }


def compute_auc_manual(y_true, y_scores):
    """Compute AUC-ROC without sklearn using the Wilcoxon-Mann-Whitney statistic."""
    if not y_true or not y_scores:
        return 0.0

    pos_scores = [s for s, y in zip(y_scores, y_true) if y == 1]
    neg_scores = [s for s, y in zip(y_scores, y_true) if y == 0]

    if not pos_scores or not neg_scores:
        return 0.0

    n_concordant = 0
    n_tied = 0
    n_total = len(pos_scores) * len(neg_scores)

    for ps in pos_scores:
        for ns in neg_scores:
            if ps > ns:
                n_concordant += 1
            elif ps == ns:
                n_tied += 1

    auc = (n_concordant + 0.5 * n_tied) / n_total
    return round(auc, 4)


def main():
    parser = argparse.ArgumentParser(description="Test harness for agent accuracy evaluation")
    parser.add_argument("--prompts-only", action="store_true",
                        help="Output formatted prompts as JSON (no API key needed)")
    parser.add_argument("--predictions", type=Path, default=None,
                        help="Path to predictions JSON (building_id -> risk_score)")
    parser.add_argument("--system-prompt", type=str, default=None,
                        help="Custom system prompt (default: built-in SYSTEM_PROMPT)")
    parser.add_argument("--output", type=Path, default=None,
                        help="Output path for prompts/results JSON")
    parser.add_argument("--include-construction", action="store_true", default=True,
                        help="Include DINS construction details in prompts (default: True)")
    parser.add_argument("--no-construction", action="store_true",
                        help="Exclude DINS construction details from prompts")
    parser.add_argument("--use-v3", action="store_true",
                        help="Use v3 features if available")
    parser.add_argument("--visual-vulnerability", type=Path, default=None,
                        help="Optional JSON file of visual vulnerability features keyed by building_id")
    args = parser.parse_args()

    # Load data
    ground_truth = load_ground_truth()
    csv_buildings = load_test_buildings_csv()

    if args.use_v3:
        features = load_v3_features()
        if features is None:
            logger.warning("v3 features not found, falling back to v2")
            features = load_v2_features()
        else:
            logger.info("Using v3 features")
    else:
        features = load_v2_features()

    # Get system prompt
    if args.system_prompt:
        with open(args.system_prompt) as f:
            system_prompt = f.read()
    else:
        from src.agent.prompt import SYSTEM_PROMPT
        system_prompt = SYSTEM_PROMPT

    include_construction = not args.no_construction
    visual_by_building = {}
    if args.visual_vulnerability:
        visual_by_building = load_visual_vulnerability(args.visual_vulnerability)
        logger.info("Loaded visual vulnerability features for %d buildings",
                    len(visual_by_building))

    if args.prompts_only:
        # Format prompts and output as JSON
        prompts = []
        for feat, csv_row in zip(features, csv_buildings):
            building_id = str(feat["building_id"])
            prompt = format_building_prompt(
                feat, csv_row, system_prompt,
                include_construction=include_construction,
                visual_vulnerability=visual_by_building.get(building_id),
            )
            prompts.append(prompt)

        output = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "n_buildings": len(prompts),
            "system_prompt": system_prompt,
            "include_construction_details": include_construction,
            "visual_vulnerability_path": (
                str(args.visual_vulnerability) if args.visual_vulnerability else None
            ),
            "buildings": prompts,
        }

        output_path = args.output or DATA_DIR / "test_prompts.json"
        with open(output_path, "w") as f:
            json.dump(output, f, indent=2)
        logger.info("Prompts written to %s" % output_path)

        # Also print a summary
        print("\nGenerated prompts for %d buildings:" % len(prompts))
        for p in prompts:
            print("  Building %s: %s (%d chars)" % (
                p["building_id"], p["address"], len(p["user_message"])))

        print("\nGround truth: %s" % ground_truth)
        return

    elif args.predictions:
        # Evaluate pre-computed predictions
        with open(args.predictions) as f:
            predictions = json.load(f)

        metrics = compute_metrics(predictions, ground_truth)

        print("\n" + "=" * 60)
        print("EVALUATION RESULTS")
        print("=" * 60)
        print("Accuracy (0.5 threshold): %.0f%% (%d/%d)" % (
            metrics["accuracy_at_0.5"] * 100,
            metrics["n_correct"],
            metrics["n_total"],
        ))
        print("AUC-ROC: %.4f" % metrics["auc"])
        print()

        print("Per-building:")
        for r in metrics["per_building"]:
            gt_label = "DESTROYED" if r["ground_truth"] == 1 else "SURVIVED"
            pred_label = "destroyed" if r["predicted_label"] == 1 else "survived"
            status = "OK" if r["correct"] else "MISS"
            print("  B%s: GT=%s, pred=%.2f (%s) [%s]" % (
                r["building_id"], gt_label, r["predicted_score"], pred_label, status))

        if metrics["misses"]:
            print("\nMISSES:")
            for m in metrics["misses"]:
                gt_label = "DESTROYED" if m["ground_truth"] == 1 else "SURVIVED"
                print("  Building %s: GT=%s, predicted %.2f" % (
                    m["building_id"], gt_label, m["predicted_score"]))

        output_path = args.output or Path("results/test_harness_eval.json")
        output_path.parent.mkdir(exist_ok=True)
        with open(output_path, "w") as f:
            json.dump(metrics, f, indent=2)
        logger.info("Results written to %s" % output_path)

    else:
        parser.print_help()
        print("\nExamples:")
        print("  python src/agent/test_harness.py --prompts-only")
        print("  python src/agent/test_harness.py --predictions results/predictions.json")


if __name__ == "__main__":
    main()
