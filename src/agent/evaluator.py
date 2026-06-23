"""
Evaluate agent reasoning against ground truth and fixed formula.

Two evaluation dimensions:
1. Outcome Prediction — did the agent predict destroyed/survived correctly?
2. Failure Cause Identification — did the agent correctly identify WHY
   the fixed formula failed for this building?
"""

import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


# Known failure patterns of the fixed formula (from domain analysis)
KNOWN_FAILURE_PATTERNS = {
    "ember_underweighted": {
        "description": "Ember exposure at 5% (inside) or 15% (outside) vs 90% of actual ignitions",
        "keywords": ["ember", "spotting", "firebrand", "ignition source"],
        "applies_to": "false_negative",  # formula missed destruction
    },
    "cascade_underweighted_outside": {
        "description": "Cascade potential at 5% outside perimeter — misses structure-to-structure spread from edge",
        "keywords": ["cascade", "structure-to-structure", "neighbor", "adjacent", "radiant heat from structure"],
        "applies_to": "false_negative",
    },
    "canopy_interaction_missed": {
        "description": "High canopy + ember exposure interaction not captured by additive weights",
        "keywords": ["canopy", "ember", "interaction", "amplif", "crown fire"],
        "applies_to": "false_negative",
    },
    "distance_overweighted": {
        "description": "Distance at 35-40% dominates — buildings far from perimeter get low scores even with extreme ember/wind exposure",
        "keywords": ["distance", "overweight", "dominant", "too much weight"],
        "applies_to": "false_negative",
    },
    "survivor_inside_perimeter": {
        "description": "Building inside perimeter but survived — defensible space, fire-resistant construction, or local terrain shielding",
        "keywords": ["defensible space", "survived inside", "fire-resistant", "shield", "isolated", "clear", "low canopy", "fire resistance", "construction", "hardened", "concrete", "stucco", "class a", "crew"],
        "applies_to": "false_positive",
    },
    "urban_nonburnable_fallacy": {
        "description": "LANDFIRE marks urban as non-burnable but 79.5% of urban parcels were destroyed",
        "keywords": ["non-burnable", "urban", "LANDFIRE", "fuel model 91", "NB1"],
        "applies_to": "false_negative",
    },
    "terrain_shielding": {
        "description": "Local terrain feature (ridge, depression) shielded building from wind/fire",
        "keywords": ["terrain", "shield", "ridge", "depression", "lee side", "wind shadow"],
        "applies_to": "false_positive",
    },
    "low_density_survived": {
        "description": "Low building density = no cascade, building survived despite being in fire zone",
        "keywords": ["isolated", "low density", "no neighbors", "spacing", "no cascade"],
        "applies_to": "false_positive",
    },
    "wind_directionality_inside": {
        "description": "Upwind position inside perimeter reduces ember/heat flux — formula has 0% wind weight inside",
        "keywords": ["upwind", "wind direction", "wind exposure", "directional", "0% wind", "no weight on wind"],
        "applies_to": "false_positive",
    },
    "hardened_infrastructure": {
        "description": "Utility/infrastructure structures built from non-combustible materials (concrete, metal)",
        "keywords": ["hardened", "concrete", "metal", "utility", "infrastructure", "non-combustible", "vault", "pump"],
        "applies_to": "false_positive",
    },
    "suppression_edge": {
        "description": "Perimeter edge represents where fire was stopped by suppression, not a fire exposure boundary",
        "keywords": ["suppression", "stopped", "perimeter edge", "fire crew", "boundary", "firefight"],
        "applies_to": "false_positive",
    },
    "structural_vulnerability_missing": {
        "description": "No structural type modifier — mobile homes get same score as concrete buildings",
        "keywords": ["mobile home", "motor home", "structural vulnerability", "construction type", "structure type", "vinyl", "aluminum"],
        "applies_to": "false_negative",
    },
}


def evaluate_single_building(result: dict) -> dict:
    """
    Evaluate agent result for a single building.

    Args:
        result: Dict from run_agent_on_building() with assessment + ground truth.

    Returns:
        Evaluation dict with scores and analysis.
    """
    assessment = result.get("assessment", {})
    gt = result.get("ground_truth", {})
    building_id = result.get("building_id", "unknown")

    gt_destroyed = gt.get("is_destroyed", False)
    agent_prediction = assessment.get("predicted_outcome", "")
    agent_score = assessment.get("risk_score", 0.0)
    reasoning = assessment.get("reasoning", "")
    formula_critique = assessment.get("formula_critique", "")
    fixed_score = result.get("fixed_formula_score", 0.0)

    # Dimension 1: Outcome Prediction
    if agent_prediction == "destroyed":
        prediction_correct = gt_destroyed
    elif agent_prediction == "survived":
        prediction_correct = not gt_destroyed
    else:
        prediction_correct = False

    # Determine error type
    if gt_destroyed and fixed_score < 0.5:
        error_type = "false_negative"  # formula said safe, actually destroyed
    elif not gt_destroyed and fixed_score >= 0.5:
        error_type = "false_positive"  # formula said destroyed, actually survived
    else:
        error_type = "ambiguous"

    # Dimension 2: Failure Cause Identification
    combined_text = (reasoning + " " + formula_critique).lower()
    matched_patterns = []

    for pattern_name, pattern_info in KNOWN_FAILURE_PATTERNS.items():
        # Check if pattern applies to this error type
        if pattern_info["applies_to"] != error_type and error_type != "ambiguous":
            continue

        # Check keyword matches
        keyword_hits = sum(
            1 for kw in pattern_info["keywords"]
            if kw.lower() in combined_text
        )
        if keyword_hits >= 2:  # Need at least 2 keyword matches
            matched_patterns.append({
                "pattern": pattern_name,
                "description": pattern_info["description"],
                "keyword_hits": keyword_hits,
                "total_keywords": len(pattern_info["keywords"]),
            })

    # Score failure identification. One strongly matched physical failure mode
    # is enough; some failures are narrow but very clear, such as ember exposure.
    strong_match = any(p["keyword_hits"] >= 3 for p in matched_patterns)
    if len(matched_patterns) >= 2 or strong_match:
        failure_id_score = 1.0  # Correct — identified specific failure cause(s)
        failure_id_label = "CORRECT"
    elif len(matched_patterns) == 1:
        failure_id_score = 0.5  # Partial — right direction
        failure_id_label = "PARTIAL"
    else:
        failure_id_score = 0.0  # Incorrect — didn't identify the failure
        failure_id_label = "INCORRECT"

    return {
        "building_id": building_id,
        "error_type": error_type,
        "ground_truth_destroyed": gt_destroyed,
        "fixed_formula_score": fixed_score,
        "agent_risk_score": agent_score,
        "agent_prediction": agent_prediction,
        "prediction_correct": prediction_correct,
        "prediction_score": 1.0 if prediction_correct else 0.0,
        "failure_id_score": failure_id_score,
        "failure_id_label": failure_id_label,
        "matched_failure_patterns": matched_patterns,
        "agent_top_factors": assessment.get("top_risk_factors", []),
        "agent_confidence": assessment.get("confidence", "unknown"),
    }


def evaluate_experiment(results: list[dict]) -> dict:
    """
    Evaluate the full Phase 0 experiment.

    Args:
        results: List of dicts from run_phase0_experiment().

    Returns:
        Experiment evaluation summary.
    """
    evaluations = [evaluate_single_building(r) for r in results]

    n_total = len(evaluations)
    n_prediction_correct = sum(1 for e in evaluations if e["prediction_correct"])
    n_failure_correct = sum(1 for e in evaluations if e["failure_id_score"] == 1.0)
    n_failure_partial = sum(1 for e in evaluations if e["failure_id_score"] == 0.5)
    n_failure_incorrect = sum(1 for e in evaluations if e["failure_id_score"] == 0.0)

    total_failure_score = sum(e["failure_id_score"] for e in evaluations)

    # Success criteria: 7+/10 on failure cause identification
    success = n_failure_correct >= 7 or (n_failure_correct + n_failure_partial * 0.5) >= 7

    summary = {
        "experiment": "Phase 0 — Agent-Per-Building",
        "date": datetime.now(timezone.utc).isoformat(),
        "n_buildings": n_total,
        "prediction_accuracy": n_prediction_correct / n_total if n_total else 0,
        "failure_identification": {
            "correct": n_failure_correct,
            "partial": n_failure_partial,
            "incorrect": n_failure_incorrect,
            "total_score": total_failure_score,
            "max_score": n_total,
        },
        "success_criteria_met": success,
        "success_threshold": "7+/10 correct failure identification",
        "per_building": evaluations,
    }

    return summary


def format_experiment_report(summary: dict) -> str:
    """Format the experiment summary as a human-readable report."""
    lines = [
        "=" * 70,
        "EXPERIMENT REPORT: Phase 0 — Agent-Per-Building Reasoning",
        "=" * 70,
        f"Date: {summary['date']}",
        f"Buildings tested: {summary['n_buildings']}",
        "",
        "## Dimension 1: Outcome Prediction",
        f"  Accuracy: {summary['prediction_accuracy']:.0%} "
        f"({int(summary['prediction_accuracy'] * summary['n_buildings'])}/"
        f"{summary['n_buildings']})",
        "",
        "## Dimension 2: Failure Cause Identification",
        f"  Correct:   {summary['failure_identification']['correct']}/{summary['n_buildings']}",
        f"  Partial:   {summary['failure_identification']['partial']}/{summary['n_buildings']}",
        f"  Incorrect: {summary['failure_identification']['incorrect']}/{summary['n_buildings']}",
        f"  Score:     {summary['failure_identification']['total_score']:.1f}/"
        f"{summary['failure_identification']['max_score']}",
        "",
        f"## SUCCESS: {'YES' if summary['success_criteria_met'] else 'NO'}",
        f"  Criteria: {summary['success_threshold']}",
        "",
        "-" * 70,
        "## Per-Building Breakdown",
        "-" * 70,
    ]

    for e in summary["per_building"]:
        gt_label = "DESTROYED" if e["ground_truth_destroyed"] else "SURVIVED"
        lines.extend([
            "",
            f"### {e['building_id']} — Ground truth: {gt_label}",
            f"  Error type: {e['error_type']}",
            f"  Fixed formula score: {e['fixed_formula_score']:.4f}",
            f"  Agent risk score:    {e['agent_risk_score']:.4f}" if isinstance(e['agent_risk_score'], float) else f"  Agent risk score:    {e['agent_risk_score']}",
            f"  Agent prediction:    {e['agent_prediction']} "
            f"({'CORRECT' if e['prediction_correct'] else 'WRONG'})",
            f"  Failure ID:          {e['failure_id_label']} ({e['failure_id_score']:.1f}/1.0)",
            f"  Agent top factors:   {', '.join(e['agent_top_factors'][:3])}",
            f"  Agent confidence:    {e['agent_confidence']}",
        ])

        if e["matched_failure_patterns"]:
            lines.append("  Matched patterns:")
            for mp in e["matched_failure_patterns"]:
                lines.append(
                    f"    - {mp['pattern']}: {mp['description']} "
                    f"({mp['keyword_hits']}/{mp['total_keywords']} keywords)"
                )

    lines.extend(["", "=" * 70])
    return "\n".join(lines)
