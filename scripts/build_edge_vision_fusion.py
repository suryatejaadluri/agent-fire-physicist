"""Build Step 6 feature-fusion artifacts for the 10 NAIP edge cases.

Inputs:
- results/naip_tabular_edge_baseline_report.md from Step 4
- results/edge_vision_10_results.jsonl from Step 5

Outputs:
- results/edge_fusion_10_features.csv
- results/edge_fusion_10_report.md

This script constructs features without labels. Ground truth from the Step 4
report is joined only into the Markdown report for offline inspection.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.engine.vision_fusion import (
    COMPONENT_WEIGHTS,
    MAX_VISION_ADJUSTMENT,
    fuse_tabular_vision,
    join_labels_for_reporting,
    load_vision_jsonl,
)


DEFAULT_BASELINE_REPORT = PROJECT_ROOT / "results" / "naip_tabular_edge_baseline_report.md"
DEFAULT_VISION_JSONL = PROJECT_ROOT / "results" / "edge_vision_10_results.jsonl"
DEFAULT_FEATURE_CSV = PROJECT_ROOT / "results" / "edge_fusion_10_features.csv"
DEFAULT_REPORT = PROJECT_ROOT / "results" / "edge_fusion_10_report.md"


def parse_step4_baseline_table(path: str | Path) -> pd.DataFrame:
    """Parse the Step 4 Markdown score table into a DataFrame."""
    rows = []
    in_table = False
    for line in Path(path).read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("| Building | Ground truth |"):
            in_table = True
            continue
        if not in_table:
            continue
        if stripped.startswith("|---"):
            continue
        if not stripped.startswith("|"):
            if rows:
                break
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) != 8:
            continue
        rows.append(
            {
                "building_id": cells[0],
                "ground_truth": _to_bool(cells[1]),
                "error_type": cells[2],
                "lat": float(cells[3]),
                "lon": float(cells[4]),
                "physics_score": float(cells[5]),
                "tabular_predicted_destroyed": _to_bool(cells[6]),
                "distance_to_edge_m": float(cells[7]),
            }
        )
    if not rows:
        raise ValueError(f"could not find Step 4 per-building table in {path}")
    return pd.DataFrame(rows)


def build_feature_rows(baseline_df: pd.DataFrame, vision_records: list[dict]) -> pd.DataFrame:
    """Build label-free fused feature/profile rows."""
    tabular_inputs = baseline_df[
        ["building_id", "lat", "lon", "physics_score", "distance_to_edge_m"]
    ].copy()
    fused = fuse_tabular_vision(tabular_inputs, vision_records)
    ordered_cols = [
        "building_id",
        "lat",
        "lon",
        "distance_to_edge_m",
        "physics_score",
        "vision_ok",
        "vision_confidence",
        "vision_image_quality",
        "vision_reliability_multiplier",
        "vision_defensible_space_risk",
        "vision_vegetation_proximity_risk",
        "vision_overhanging_canopy_risk",
        "vision_structure_separation_risk",
        "vision_access_difficulty_risk",
        "vision_roof_complexity_risk",
        "vision_raw_adjustment",
        "vision_risk_adjustment",
        "fused_risk_score",
        "fused_score_formula",
        "vision_feature_notes",
    ]
    return fused[ordered_cols]


def write_feature_csv(rows: pd.DataFrame, path: str | Path) -> Path:
    """Write label-free feature/profile rows for Step 7."""
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(output, index=False)
    return output


def generate_fusion_report(
    feature_rows: pd.DataFrame,
    baseline_df: pd.DataFrame,
    path: str | Path,
    feature_csv_path: str | Path,
) -> Path:
    """Write the Step 6 Markdown strategy report."""
    labels = baseline_df[
        ["building_id", "ground_truth", "error_type", "tabular_predicted_destroyed"]
    ].copy()
    reporting = join_labels_for_reporting(feature_rows, labels)
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        feature_csv_display = Path(feature_csv_path).resolve().relative_to(PROJECT_ROOT)
    except ValueError:
        feature_csv_display = Path(feature_csv_path)

    lines = [
        "# Step 6: Feature Fusion of NAIP Vision Cues + Tabular Features",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Scope",
        "",
        (
            "Built a deterministic feature-fusion layer for the same B001-B010 "
            "hard edge-case buildings. This step creates reusable feature rows "
            "and an illustrative fused risk component; it does not run the full "
            "150-building validation and does not claim a final AUC improvement."
        ),
        "",
        "## No-Leakage Guard",
        "",
        (
            "Feature construction uses only Step 4 tabular/physics columns "
            "(location, distance-to-edge, physics score) and Step 5 pre-fire "
            "NAIP extraction fields. Label/outcome columns are rejected by "
            "`fuse_tabular_vision`; labels are joined only in this report after "
            "feature construction for offline inspection."
        ),
        "",
        "## Vision Cues Converted to Numeric Components",
        "",
        "- Defensible space: low clearance -> 1.0 risk, moderate -> 0.5, high -> 0.0.",
        "- Vegetation near structure: dense vegetation or high proximity -> 1.0 risk; sparse/moderate -> partial risk.",
        "- Overhanging canopy: explicit yes -> 1.0 risk; unknown is neutral.",
        "- Structure separation: <10m or low separation -> high risk; 10-30m/moderate -> partial risk.",
        "- Access: low visible access -> high difficulty risk; moderate -> partial risk; high -> neutral.",
        "- Roof complexity: complex visible roof -> risk; unknown/not-inferable roof details are neutral.",
        "",
        "## Conservative Strategy",
        "",
        (
            "Unknown and not-inferable vision values map to neutral rather than "
            "penalty values. The weighted vision adjustment is multiplied by "
            "model confidence and image quality, then capped at "
            f"{MAX_VISION_ADJUSTMENT:.2f}. Component weights are fixed, "
            "transparent constants rather than learned from 10 examples."
        ),
        "",
        "### Component Weights",
        "",
    ]
    for name, weight in COMPONENT_WEIGHTS.items():
        lines.append(f"- {name}: {weight:.2f}")

    lines.extend(
        [
            "",
            "## Output Artifact for Step 7",
            "",
            (
                f"Step 7 should use `{feature_csv_display.as_posix()}` as the "
                "label-free fused feature/profile input. Validation labels should "
                "be joined only inside the Step 7 evaluator."
            ),
            "",
            "## Per-Building Offline Summary",
            "",
            "| Building | Physics score | Vision adjustment | Fused risk | Main photo clues | Offline ground truth | Step 4 error type |",
            "|---|---:|---:|---:|---|---:|---|",
        ]
    )
    for row in reporting.sort_values("building_id").itertuples(index=False):
        lines.append(
            "| {building_id} | {physics_score:.3f} | {vision_risk_adjustment:.3f} | "
            "{fused_risk_score:.3f} | {vision_feature_notes} | {ground_truth} | "
            "{error_type} |".format(**row._asdict())
        )

    output.write_text("\n".join(lines) + "\n")
    return output


def build_artifacts(
    baseline_report: str | Path = DEFAULT_BASELINE_REPORT,
    vision_jsonl: str | Path = DEFAULT_VISION_JSONL,
    feature_csv: str | Path = DEFAULT_FEATURE_CSV,
    report: str | Path = DEFAULT_REPORT,
) -> tuple[Path, Path]:
    """Build the Step 6 CSV and Markdown artifacts."""
    baseline_df = parse_step4_baseline_table(baseline_report)
    vision_records = load_vision_jsonl(vision_jsonl)
    feature_rows = build_feature_rows(baseline_df, vision_records)
    csv_path = write_feature_csv(feature_rows, feature_csv)
    report_path = generate_fusion_report(feature_rows, baseline_df, report, csv_path)
    return csv_path, report_path


def _to_bool(value: str) -> bool:
    lowered = str(value).strip().lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    raise ValueError(f"expected boolean text, got {value!r}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-report", default=str(DEFAULT_BASELINE_REPORT))
    parser.add_argument("--vision-jsonl", default=str(DEFAULT_VISION_JSONL))
    parser.add_argument("--feature-csv", default=str(DEFAULT_FEATURE_CSV))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    args = parser.parse_args(argv)

    csv_path, report_path = build_artifacts(
        baseline_report=args.baseline_report,
        vision_jsonl=args.vision_jsonl,
        feature_csv=args.feature_csv,
        report=args.report,
    )
    print(f"Wrote {csv_path}")
    print(f"Wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
