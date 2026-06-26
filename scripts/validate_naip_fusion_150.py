#!/usr/bin/env python3
"""Run the Step 7 150-building NAIP fusion validation.

This is intentionally resumable. Vision records are cached in JSONL and the
cache is rewritten after every building so an interrupted OpenClaw run can be
continued without repeating valid image calls.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.agent.naip_loader import DEFAULT_CROP_DIR, DEFAULT_SIZE_M
from src.agent.vision_runner import DEFAULT_MODEL, DEFAULT_TIMEOUT_MS
from src.config import PROCESSED_DIR, RESULTS_DIR
from src.spatial.analysis import load_fire_perimeter
from src.validation.naip_fusion_validation import (
    build_predictions,
    build_scored_tabular_features,
    load_150_building_tables,
    load_valid_vision_cache,
    run_missing_vision_resumable,
    write_predictions_csv,
    write_validation_report,
)


DEFAULT_INPUT_CSV = PROJECT_ROOT / "data" / "test_buildings_150.csv"
DEFAULT_PERIMETER = PROCESSED_DIR / "camp_fire_final.geojson"
DEFAULT_VISION_JSONL = RESULTS_DIR / "naip_fusion_150_vision.jsonl"
DEFAULT_PREDICTIONS_CSV = RESULTS_DIR / "naip_fusion_150_predictions.csv"
DEFAULT_REPORT = RESULTS_DIR / "naip_fusion_150_validation_report.md"
DEFAULT_SEED_JSONL = RESULTS_DIR / "edge_vision_10_results.jsonl"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", default=str(DEFAULT_INPUT_CSV))
    parser.add_argument("--perimeter", default=str(DEFAULT_PERIMETER))
    parser.add_argument("--vision-jsonl", default=str(DEFAULT_VISION_JSONL))
    parser.add_argument("--predictions-csv", default=str(DEFAULT_PREDICTIONS_CSV))
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument(
        "--seed-vision-jsonl",
        action="append",
        default=[str(DEFAULT_SEED_JSONL)],
        help="Existing JSONL cache to reuse when records are schema-valid.",
    )
    parser.add_argument("--crop-dir", default=str(DEFAULT_CROP_DIR))
    parser.add_argument("--size-m", type=int, default=DEFAULT_SIZE_M)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout-ms", type=int, default=DEFAULT_TIMEOUT_MS)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument(
        "--max-new-vision",
        type=int,
        default=None,
        help="Limit new OpenClaw calls for resumable/partial runs.",
    )
    parser.add_argument(
        "--skip-vision",
        action="store_true",
        help="Only reuse existing cache and write a progress/blocker report.",
    )
    args = parser.parse_args(argv)

    inputs, labels = load_150_building_tables(args.input_csv)
    cache_sources = [args.vision_jsonl, *args.seed_vision_jsonl]
    reusable, warnings = load_valid_vision_cache(
        cache_sources,
        expected_inputs=inputs,
        size_m=args.size_m,
    )

    max_new = 0 if args.skip_vision else args.max_new_vision
    vision_records = run_missing_vision_resumable(
        inputs,
        cache_path=args.vision_jsonl,
        seed_records=reusable,
        size_m=args.size_m,
        crop_dir=args.crop_dir,
        model=args.model,
        timeout_ms=args.timeout_ms,
        max_new=max_new,
    )
    valid_count = len(vision_records)
    total = len(inputs)

    metrics = None
    blocker = None
    if valid_count == total:
        perimeter = load_fire_perimeter(Path(args.perimeter))
        tabular = build_scored_tabular_features(inputs, perimeter)
        predictions, metrics = build_predictions(
            tabular,
            vision_records,
            labels,
            threshold=args.threshold,
        )
        write_predictions_csv(predictions, args.predictions_csv)
    else:
        missing = sorted(set(inputs["building_id"]) - {r["building_id"] for r in vision_records})
        blocker = (
            f"Vision extraction is incomplete: {valid_count}/{total} valid records are cached. "
            f"Missing {len(missing)} buildings, first missing ids: {', '.join(missing[:15])}. "
            "Rerun this script without `--skip-vision` or with a larger `--max-new-vision` "
            "to continue from the JSONL cache."
        )

    write_validation_report(
        metrics=metrics,
        path=args.report,
        predictions_path=args.predictions_csv,
        vision_path=args.vision_jsonl,
        cached_count=valid_count,
        total_count=total,
        warnings=warnings,
        blocker=blocker,
    )

    if metrics:
        print(f"Fused AUC: {metrics['fused_auc']:.3f}")
        print(f"Baseline AUC: {metrics['baseline_auc']:.3f}")
        print(
            "Fused precision/recall at "
            f"{metrics['threshold']:.2f}: {metrics['fused_precision']:.3f}/"
            f"{metrics['fused_recall']:.3f}"
        )
        print(
            "Beats 0.739 flagship: "
            f"{'yes' if metrics['beats_flagship_0_739'] else 'no'}"
        )
    else:
        print(blocker)
    print(f"Wrote {args.vision_jsonl}")
    print(f"Wrote {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
