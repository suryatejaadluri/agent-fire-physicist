"""
Batch runner for Step 5: NAIP vision extraction on 10 edge-case buildings.

The model call is delegated to src.agent.vision_runner.run_vision_on_building.
This module only joins scenario metadata after the call, writes JSONL, and
summarizes extraction quality. Labels are never passed to the vision prompt.
"""

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from src.agent.naip_loader import DEFAULT_SIZE_M
from src.agent.schemas import VISION_FEATURE_GROUPS
from src.agent.vision_runner import DEFAULT_MODEL, DEFAULT_TIMEOUT_MS
from src.agent.vision_runner import run_vision_on_building as _run_vision

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_INPUT_CSV = PROJECT_ROOT / "data" / "test_buildings_10.csv"
DEFAULT_RESULTS_DIR = PROJECT_ROOT / "results"
DEFAULT_JSONL = "edge_vision_10_results.jsonl"
DEFAULT_REPORT = "edge_vision_10_quality_report.md"

STEP4_BASELINE = {
    "slice": "B001-B010 hard slice",
    "auc": 0.120,
    "precision_at_0_5": 0.000,
    "recall_at_0_5": 0.000,
}


def load_edge_cases(input_csv=DEFAULT_INPUT_CSV):
    """Load B001-B010 metadata from the scenario table."""
    rows = []
    with Path(input_csv).open(newline="") as f:
        for row in csv.DictReader(f):
            scenario_num = int(row["scenario_num"])
            if 1 <= scenario_num <= 10:
                rows.append(
                    {
                        "building_id": f"B{scenario_num:03d}",
                        "scenario_num": scenario_num,
                        "objectid": row["objectid"],
                        "lat": _to_float(row.get("lat")),
                        "lon": _to_float(row.get("lon")),
                        "label": {
                            "damage": row.get("damage", ""),
                            "damage_score": _to_int(row.get("damage_score")),
                            "is_destroyed": row.get("damage_score") == "4",
                        },
                    }
                )
    rows.sort(key=lambda r: r["scenario_num"])
    return rows


def run_batch(
    rows,
    run_vision=_run_vision,
    size_m=DEFAULT_SIZE_M,
    crop_dir=None,
    model=DEFAULT_MODEL,
    timeout_ms=DEFAULT_TIMEOUT_MS,
):
    """Run the existing single-building vision runner for each edge case."""
    return [
        run_one(
            meta,
            run_vision=run_vision,
            size_m=size_m,
            crop_dir=crop_dir,
            model=model,
            timeout_ms=timeout_ms,
        )
        for meta in rows
    ]


def run_one(
    meta,
    run_vision=_run_vision,
    size_m=DEFAULT_SIZE_M,
    crop_dir=None,
    model=DEFAULT_MODEL,
    timeout_ms=DEFAULT_TIMEOUT_MS,
):
    """Run vision for one metadata row and attach join keys/labels afterward."""
    building_id = meta["building_id"]
    crop_descriptor = f"2018 NAIP {size_m}m pre-fire crop"
    vision = run_vision(
        building_id,
        size_m=size_m,
        crop_dir=crop_dir,
        model=model,
        timeout_ms=timeout_ms,
        crop_descriptor=crop_descriptor,
    )
    return {
        "building_id": building_id,
        "scenario_num": meta["scenario_num"],
        "objectid": meta["objectid"],
        "lat": meta["lat"],
        "lon": meta["lon"],
        "ok": bool(vision.get("ok")),
        "errors": list(vision.get("errors") or []),
        "crop_path": vision.get("crop_path", ""),
        "model": vision.get("model", model),
        "extraction": vision.get("extraction", {}),
        "label": meta["label"],
    }


def write_jsonl(records, path):
    """Write one machine-readable record per building."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    with tmp.open("w") as f:
        for rec in records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    tmp.replace(p)
    return p


def summarize_records(records):
    """Compute compact quality summaries for report generation."""
    confidence = Counter()
    errors = Counter()
    inferable = {group: 0 for group in VISION_FEATURE_GROUPS}
    not_inferable = {group: 0 for group in VISION_FEATURE_GROUPS}
    limitations = Counter()

    for rec in records:
        ex = rec.get("extraction") or {}
        if rec.get("ok"):
            confidence[ex.get("confidence", "missing")] += 1
        for err in rec.get("errors") or []:
            errors[_classify_error(err)] += 1
        for group in VISION_FEATURE_GROUPS:
            if _group_inferable(group, ex.get(group)):
                inferable[group] += 1
            else:
                not_inferable[group] += 1
        for limitation in ex.get("limitations") or []:
            limitations[str(limitation)] += 1

    return {
        "total": len(records),
        "success_count": sum(1 for r in records if r.get("ok")),
        "failure_count": sum(1 for r in records if not r.get("ok")),
        "confidence": dict(confidence),
        "errors": dict(errors),
        "inferable": inferable,
        "not_inferable": not_inferable,
        "limitations": limitations.most_common(10),
    }


def generate_quality_report(records, path, run_note=""):
    """Write the Step 5 Markdown quality report."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    summary = summarize_records(records)
    lines = [
        "# Step 5: NAIP Vision Extraction on 10 Edge-Case Buildings",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Scope",
        "",
        (
            "Ran the pre-fire NAIP image reader on B001-B010 using the default "
            "100m crop. The vision prompt received only the building id and "
            "crop image/descriptor; labels below were joined after extraction "
            "for offline quality analysis."
        ),
        "",
        "## Step 4 Comparison Context",
        "",
        (
            f"Tabular-only hard-slice baseline on {STEP4_BASELINE['slice']}: "
            f"AUC {STEP4_BASELINE['auc']:.3f}, precision "
            f"{STEP4_BASELINE['precision_at_0_5']:.3f}, recall "
            f"{STEP4_BASELINE['recall_at_0_5']:.3f} at threshold 0.5."
        ),
        "No fused scores or rescoring were computed in this step.",
        "",
        "## Run Status",
        "",
        f"- Total buildings: {summary['total']}",
        f"- Schema-valid successes: {summary['success_count']}",
        f"- Failures: {summary['failure_count']}",
    ]
    if run_note:
        lines.append(f"- Run note: {run_note}")

    lines.extend(
        [
            "",
            "## Parse and Schema Failures",
            "",
        ]
    )
    if summary["errors"]:
        lines.extend(f"- {k}: {v}" for k, v in sorted(summary["errors"].items()))
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            "## Confidence Distribution",
            "",
        ]
    )
    if summary["confidence"]:
        lines.extend(f"- {k}: {v}" for k, v in sorted(summary["confidence"].items()))
    else:
        lines.append("- No successful extractions")

    lines.extend(["", "## Feature Inferability", ""])
    for group in VISION_FEATURE_GROUPS:
        lines.append(
            f"- {group}: inferable {summary['inferable'][group]}, "
            f"not inferable/unknown {summary['not_inferable'][group]}"
        )

    lines.extend(["", "## Important Limitations", ""])
    if summary["limitations"]:
        lines.extend(f"- {text} ({count})" for text, count in summary["limitations"])
    else:
        lines.append("- No limitations were returned.")

    lines.extend(["", "## Per-Building Summary", ""])
    for rec in sorted(records, key=lambda r: r["scenario_num"]):
        lines.append(_building_summary_line(rec))

    p.write_text("\n".join(lines) + "\n")
    return p


def _building_summary_line(rec):
    ex = rec.get("extraction") or {}
    parts = [
        f"- {rec['building_id']} (scenario {rec['scenario_num']}, objectid "
        f"{rec['objectid']}): {'ok' if rec.get('ok') else 'failed'}",
        f"confidence={ex.get('confidence', 'missing')}",
    ]
    for group in VISION_FEATURE_GROUPS:
        group_obj = ex.get(group)
        parts.append(f"{group}={_compact_group_value(group, group_obj)}")
    if rec.get("errors"):
        parts.append(f"errors={'; '.join(rec['errors'])}")
    label = rec.get("label") or {}
    parts.append(f"offline_label={label.get('damage', '')}")
    return "; ".join(parts)


def _compact_group_value(group, value):
    if not isinstance(value, dict):
        return "missing"
    if group == "roof":
        inferable = value.get("roof_inferable")
        material = value.get("material")
        if material:
            return f"roof_inferable={inferable}, material={material}"
        return f"roof_inferable={inferable}"
    return value.get("rating") or value.get("status") or "unknown"


def _group_inferable(group, value):
    if not isinstance(value, dict):
        return False
    if group == "roof":
        return value.get("roof_inferable") is True
    rating = value.get("rating")
    return rating not in (None, "", "unknown", "not_inferable", "unusable")


def _classify_error(error):
    lowered = str(error).lower()
    if "parse" in lowered or "json" in lowered:
        return "parse_failure"
    if "missing required key" in lowered or "must be" in lowered:
        return "schema_failure"
    if "crop not found" in lowered:
        return "missing_crop"
    return "runner_failure"


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", default=str(DEFAULT_INPUT_CSV))
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS_DIR))
    parser.add_argument("--jsonl-name", default=DEFAULT_JSONL)
    parser.add_argument("--report-name", default=DEFAULT_REPORT)
    parser.add_argument("--crop-dir", default=None)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--timeout-ms", type=int, default=DEFAULT_TIMEOUT_MS)
    parser.add_argument("--run-note", default="")
    args = parser.parse_args(argv)

    rows = load_edge_cases(args.input_csv)
    results_dir = Path(args.results_dir)
    jsonl_path = results_dir / args.jsonl_name
    records = []
    for row in rows:
        rec = run_one(
            row,
            crop_dir=args.crop_dir,
            model=args.model,
            timeout_ms=args.timeout_ms,
        )
        records.append(rec)
        print(f"{rec['building_id']}: {'ok' if rec.get('ok') else 'failed'}", flush=True)
    jsonl_path = write_jsonl(records, jsonl_path)
    report_path = generate_quality_report(
        records, results_dir / args.report_name, run_note=args.run_note
    )
    print(f"Wrote {jsonl_path}")
    print(f"Wrote {report_path}")
    print(
        f"{sum(1 for r in records if r.get('ok'))}/{len(records)} "
        "schema-valid extractions"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
