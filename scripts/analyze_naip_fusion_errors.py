#!/usr/bin/env python3
"""Generate the Step 8 NAIP fusion error-analysis findings document."""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import RESULTS_DIR
from src.validation.naip_error_analysis import (
    CUE_COLUMNS,
    confusion_counts,
    cue_means_by_group,
    load_predictions,
    load_vision_records,
    pairwise_ranking_stats,
    threshold_movement,
    top_examples,
    vision_limitations,
)


DEFAULT_PREDICTIONS_CSV = RESULTS_DIR / "naip_fusion_150_predictions.csv"
DEFAULT_VISION_JSONL = RESULTS_DIR / "naip_fusion_150_vision.jsonl"
DEFAULT_OUTPUT_MD = RESULTS_DIR / "naip_fusion_150_error_analysis.md"
DEFAULT_MOVERS_CSV = RESULTS_DIR / "naip_fusion_150_threshold_movers.csv"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions-csv", default=str(DEFAULT_PREDICTIONS_CSV))
    parser.add_argument("--vision-jsonl", default=str(DEFAULT_VISION_JSONL))
    parser.add_argument("--output-md", default=str(DEFAULT_OUTPUT_MD))
    parser.add_argument("--movers-csv", default=str(DEFAULT_MOVERS_CSV))
    args = parser.parse_args(argv)

    predictions = load_predictions(args.predictions_csv)
    vision_records = load_vision_records(args.vision_jsonl)

    output_md = Path(args.output_md)
    output_md.parent.mkdir(parents=True, exist_ok=True)
    output_md.write_text(
        build_markdown(predictions, vision_records, Path(args.predictions_csv), Path(args.vision_jsonl))
    )

    movement = threshold_movement(predictions)
    movers = predictions[
        predictions["building_id"].isin(movement["crossed_up"] + movement["crossed_down"])
    ].copy()
    if not movers.empty:
        movers[
            [
                "building_id",
                "ground_truth",
                "physics_score",
                "fused_risk_score",
                "score_shift",
                "baseline_error_type",
                "fused_error_type",
                "vision_feature_notes",
            ]
        ].to_csv(args.movers_csv, index=False)

    print(f"Wrote {output_md}")
    if not movers.empty:
        print(f"Wrote {args.movers_csv}")
    return 0


def build_markdown(predictions, vision_records, predictions_path: Path, vision_path: Path) -> str:
    baseline_cm = confusion_counts(predictions, "baseline_predicted_destroyed")
    fused_cm = confusion_counts(predictions, "fused_predicted_destroyed")
    movement = threshold_movement(predictions)
    baseline_pairs = pairwise_ranking_stats(predictions, "physics_score")
    fused_pairs = pairwise_ranking_stats(predictions, "fused_risk_score")
    cue_by_truth = cue_means_by_group(predictions, "ground_truth")
    limits = vision_limitations(vision_records)

    shifted_up_survivors = predictions[
        predictions["building_id"].isin(movement["survived_crossed_up"])
    ][
        [
            "building_id",
            "physics_score",
            "fused_risk_score",
            "score_shift",
            "vision_feature_notes",
        ]
    ]

    md = [
        "# Step 8: NAIP Fusion Error Analysis",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Executive Summary",
        "",
        (
            "The photo-enhanced fusion improved ranking quality, not the default "
            "0.50 threshold decision. On the same 150 Camp Fire buildings, fused AUC "
            "was 0.817 versus 0.668 for the same-row physics baseline, beating the "
            "0.739 flagship benchmark cited in Step 7. At threshold 0.50, recall stayed "
            "perfect for both models, but fusion added two survivor false positives, "
            "so precision moved from 0.714 to 0.704."
        ),
        "",
        (
            "The useful signal is concentrated in visual vegetation and exposure cues. "
            "Destroyed buildings received a larger average vision adjustment "
            f"({predictions.loc[predictions.ground_truth, 'score_shift'].mean():.3f}) "
            "than surviving buildings "
            f"({predictions.loc[~predictions.ground_truth, 'score_shift'].mean():.3f}). "
            "Dense/near vegetation, low defensible space, and overhanging canopy were "
            "the clearest differentiators. The hurt cases are also vegetation-driven: "
            "surviving buildings with moderate clearance but high vegetation crossed "
            "above 0.50 because the deterministic fusion can only add risk."
        ),
        "",
        (
            "Recommended next experiment: keep the saved vision extraction, but evaluate "
            "a calibrated or learned fusion layer with both positive and negative "
            "adjustments, using cross-validation across more than one fire/sample. "
            "Do not spend the next iteration on roof material extraction from NAIP; "
            "the saved vision records almost always mark roof material as not inferable."
        ),
        "",
        "## Inputs",
        "",
        f"- Predictions: `{display_path(predictions_path)}`",
        f"- Vision JSONL: `{display_path(vision_path)}`",
        "- No expensive vision calls were rerun for this analysis.",
        "",
        "## Threshold 0.50 Error Movement",
        "",
        "| Model | TP | FP | TN | FN |",
        "|---|---:|---:|---:|---:|",
        (
            f"| Baseline physics | {baseline_cm['tp']} | {baseline_cm['fp']} | "
            f"{baseline_cm['tn']} | {baseline_cm['fn']} |"
        ),
        (
            f"| Fused | {fused_cm['tp']} | {fused_cm['fp']} | "
            f"{fused_cm['tn']} | {fused_cm['fn']} |"
        ),
        "",
        (
            f"- Buildings crossing from below to above threshold: "
            f"{len(movement['crossed_up'])} "
            f"({len(movement['destroyed_crossed_up'])} destroyed, "
            f"{len(movement['survived_crossed_up'])} survived)."
        ),
        f"- Buildings crossing from above to below threshold: {len(movement['crossed_down'])}.",
        "- New fused false positives: "
        + (", ".join(movement["survived_crossed_up"]) or "none"),
        "- Baseline false negatives fixed by fusion: "
        + (", ".join(movement["destroyed_crossed_up"]) or "none; baseline recall was already 1.000"),
        "",
    ]

    if not shifted_up_survivors.empty:
        md += [
            "### New False Positives",
            "",
            markdown_table(shifted_up_survivors.round(4)),
            "",
        ]

    md += [
        "## Ranking Movement",
        "",
        (
            "AUC is equivalent to the probability that a random destroyed building "
            "scores above a random surviving building, with ties counted half. Fusion "
            "created many more correct destroyed-over-survivor pairs and broke many "
            "baseline ties."
        ),
        "",
        "| Score | Destroyed > survived | Ties | Destroyed < survived | AUC equivalent |",
        "|---|---:|---:|---:|---:|",
        (
            f"| Physics baseline | {baseline_pairs['wins']} | {baseline_pairs['ties']} | "
            f"{baseline_pairs['losses']} | {baseline_pairs['auc_equivalent']:.3f} |"
        ),
        (
            f"| Fused | {fused_pairs['wins']} | {fused_pairs['ties']} | "
            f"{fused_pairs['losses']} | {fused_pairs['auc_equivalent']:.3f} |"
        ),
        "",
        "### Destroyed Buildings Whose Ranking Improved",
        "",
        markdown_table(
            top_examples(
                predictions,
                truth=True,
                sort_col="rank_change",
                ascending=False,
                n=6,
            ).round(4)
        ),
        "",
        "### Destroyed Buildings Whose Relative Ranking Worsened",
        "",
        (
            "These buildings remained true positives at 0.50, but gained less visual "
            "risk than other buildings. Most have moderate or unknown visual cues rather "
            "than the low-clearance/high-canopy pattern."
        ),
        "",
        markdown_table(
            top_examples(
                predictions,
                truth=True,
                sort_col="rank_change",
                ascending=True,
                n=6,
            ).round(4)
        ),
        "",
        "### Surviving Buildings Pushed Upward",
        "",
        (
            "These are the main ways the photo features hurt. The fusion layer reads "
            "visible vegetation exposure as additive risk even when the building "
            "survived."
        ),
        "",
        markdown_table(
            top_examples(
                predictions,
                truth=False,
                sort_col="score_shift",
                ascending=False,
                n=6,
            ).round(4)
        ),
        "",
        "## Cue Associations",
        "",
        "Average numeric cue components by outcome:",
        "",
        markdown_table(cue_by_truth.rename(index={False: "survived", True: "destroyed"}), include_index=True),
        "",
        "Key readout:",
        "",
        "- Destroyed buildings had higher average low-defensible-space risk, vegetation-proximity risk, and overhanging-canopy risk.",
        "- Structure separation and access difficulty moved in the same direction but were weaker separators.",
        "- Roof complexity did not help; the average roof-complexity risk was small and higher for survivors in this sample.",
        "",
        "## Vision Reliability Caveats",
        "",
        f"- Vision confidence counts: `{limits['confidence']}`.",
        f"- Image quality counts: `{limits['image_quality']}`.",
        (
            f"- Roof material/roof inferability was unavailable for "
            f"{limits['roof_not_inferable']}/{len(vision_records)} records. Treat NAIP roof material as "
            "not inferable for this workflow unless a different sensor/source is added."
        ),
        f"- Common limitation mentions: `{limits['limitation_mentions']}`.",
        "",
        "## Method Caveats",
        "",
        "- Threshold tradeoff: the 0.50 cutoff is not calibrated for the fused score. Fusion improved AUC but slightly worsened precision at that cutoff.",
        "- Deterministic add-risk mapping: Step 6/7 fusion is upward-only and capped at 0.20, so it cannot lower risk for visually cleared or low-exposure properties.",
        "- Unknown/not-inferable values are neutral, not protective. That is conservative, but it leaves no way to reward visibly good mitigation.",
        "- Existing scorer caveat from Step 7 still applies: the run emitted the optional DEM import warning and used the same lat/lon physics path with default row terrain handling.",
        "- Perimeter/edge-distance behavior inherits the Step 7 setup. Negative `distance_to_edge_m` values appear in the prediction file and should be audited before interpreting edge-distance magnitude literally.",
        "- This is one 150-building Camp Fire sample with 100 destroyed and 50 survived buildings. The result is useful for prioritizing the next experiment, not for claiming deployed generalization.",
        "",
        "## Next Experiment",
        "",
        (
            "Use the cached 150-record vision JSONL as fixed inputs and compare: "
            "1) the current deterministic add-risk score, 2) a calibrated logistic model "
            "or isotonic calibration over physics score plus vision components, and "
            "3) an ablation that drops roof complexity and tests vegetation/defensible-space "
            "features only. The priority metric should be AUC plus precision/recall at "
            "an explicitly selected operating point, evaluated with cross-validation "
            "and then repeated on another fire or held-out geography."
        ),
        "",
        "## Cue Columns Used",
        "",
        ", ".join(f"`{col}`" for col in CUE_COLUMNS),
        "",
    ]
    return "\n".join(md)


def markdown_table(df, include_index: bool = False) -> str:
    """Render a small dataframe as a GitHub-flavored markdown table."""
    table = df.reset_index() if include_index else df.copy()
    headers = [str(column) for column in table.columns]
    rows = []
    for _, row in table.iterrows():
        rows.append([_format_cell(row[column]) for column in table.columns])
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def display_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def _format_cell(value) -> str:
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value).replace("|", "\\|")


if __name__ == "__main__":
    raise SystemExit(main())
