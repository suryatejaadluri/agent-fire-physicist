"""
Generate triage reports for fire events.
"""

from pathlib import Path

import pandas as pd

from src.config import RESULTS_DIR


def generate_triage_report(scored_df: pd.DataFrame, fire_name: str = "Fire Event", output_path: Path = None) -> str:
    """
    Generate a triage report from scored buildings.

    Args:
        scored_df: DataFrame with physics_score, adjusted_score columns
        fire_name: Name of the fire event
        output_path: Where to save the report

    Returns:
        Report text.
    """
    if output_path is None:
        output_path = RESULTS_DIR / "triage_report.txt"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    score_col = "adjusted_score" if "adjusted_score" in scored_df.columns else "physics_score"

    # Sort by score descending
    sorted_df = scored_df.sort_values(score_col, ascending=False)

    lines = [
        "=" * 70,
        f"FIRE DAMAGE TRIAGE REPORT: {fire_name}",
        "Generated WITHOUT satellite imagery",
        "=" * 70,
        "",
        f"Total buildings analyzed: {len(scored_df)}",
    ]

    # Score distribution
    for label, threshold in [("CRITICAL (>0.8)", 0.8), ("HIGH (0.6-0.8)", 0.6), ("MEDIUM (0.4-0.6)", 0.4), ("LOW (<0.4)", 0)]:
        if threshold == 0:
            count = (sorted_df[score_col] < 0.4).sum()
        elif threshold == 0.8:
            count = (sorted_df[score_col] >= 0.8).sum()
        else:
            upper = {"HIGH (0.6-0.8)": 0.8, "MEDIUM (0.4-0.6)": 0.6}[label]
            count = ((sorted_df[score_col] >= threshold) & (sorted_df[score_col] < upper)).sum()
        lines.append(f"  {label}: {count} buildings")

    lines.append("")
    lines.append("-" * 70)
    lines.append("TOP 20 HIGHEST RISK BUILDINGS")
    lines.append("-" * 70)

    for i, (_, row) in enumerate(sorted_df.head(20).iterrows()):
        lat = row.get("lat", "?")
        lon = row.get("lon", "?")
        score = row.get(score_col, 0)
        confidence = row.get("confidence", 0)
        lines.append(f"{i+1:3d}. Score: {score:.3f} (conf: {confidence:.2f})  [{lat:.6f}, {lon:.6f}]")
        if "address" in row and pd.notna(row["address"]):
            lines.append(f"     {row['address']}")

    lines.append("")
    lines.append("=" * 70)

    report_text = "\n".join(lines)

    with open(output_path, "w") as f:
        f.write(report_text)

    print(f"Triage report saved to: {output_path}")
    return report_text
