"""
Generate validation reports.
"""

import json
from pathlib import Path
from datetime import datetime

from src.config import RESULTS_DIR


def generate_validation_report(metrics: dict, output_path: Path = None) -> str:
    """
    Generate a text validation report from metrics.

    Args:
        metrics: Dict with all validation metrics
        output_path: Where to save the report

    Returns:
        Report text.
    """
    if output_path is None:
        output_path = RESULTS_DIR / f"validation_report_{datetime.now():%Y%m%d_%H%M%S}.txt"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        "=" * 70,
        "GEOAI TRIAGE ENGINE - VALIDATION REPORT",
        f"Generated: {datetime.now():%Y-%m-%d %H:%M:%S}",
        "=" * 70,
        "",
    ]

    if "n_predictions" in metrics:
        lines.append(f"Predictions: {metrics['n_predictions']}")
        lines.append(f"Matched to ground truth: {metrics.get('n_matched', 'N/A')}")
        lines.append(f"Match rate: {metrics.get('match_rate', 0):.1%}")
        lines.append(f"Precision (destroyed): {metrics.get('precision_destroyed', 0):.1%}")
        lines.append(f"Precision (any damage): {metrics.get('precision_any_damage', 0):.1%}")
        lines.append("")

    if "score_separation" in metrics:
        lines.append(f"Score separation (destroyed - survived): {metrics['score_separation']:.3f}")
        lines.append(f"T-test p-value: {metrics.get('p_value', 'N/A')}")
        lines.append(f"Spearman correlation: {metrics.get('spearman_corr', 'N/A')}")
        lines.append("")

    if "precision_at_k" in metrics:
        lines.append("Precision at top K%:")
        for k, v in metrics["precision_at_k"].items():
            lines.append(f"  Top {k}%: {v['precision']:.1%} ({v['destroyed']}/{v['count']})")
        lines.append("")

    if "f1" in metrics:
        lines.append(f"F1 Score: {metrics['f1']:.1%}")
        lines.append(f"Accuracy: {metrics.get('accuracy', 0):.1%}")

    lines.append("=" * 70)

    report_text = "\n".join(lines)

    with open(output_path, "w") as f:
        f.write(report_text)

    # Also save as JSON
    json_path = output_path.with_suffix(".json")
    with open(json_path, "w") as f:
        json.dump(metrics, f, indent=2, default=str)

    print(f"Report saved to: {output_path}")
    return report_text
