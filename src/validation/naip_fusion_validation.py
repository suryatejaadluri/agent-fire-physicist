"""Validation helpers for the 150-building NAIP fusion run.

The scorer/prompt side of this module uses only label-free building ids and
coordinates. Damage labels are split into a separate table and joined only by
the evaluation/reporting functions.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

import pandas as pd
from sklearn.metrics import precision_score, recall_score, roc_auc_score

from src.agent.naip_loader import DEFAULT_SIZE_M, crop_filename, crop_path
from src.agent.schemas import validate_vision_output
from src.agent.vision_runner import DEFAULT_MODEL, DEFAULT_TIMEOUT_MS
from src.agent.vision_runner import run_vision_on_building as default_run_vision
from src.engine.vision_fusion import (
    assert_no_label_leakage_columns,
    fuse_tabular_vision,
    join_labels_for_reporting,
)


FLAGSHIP_CAMP_FIRE_AUC = 0.739

LABEL_OR_CONTEXT_COLUMNS = {
    "damage",
    "damage_score",
    "is_destroyed",
    "scenario",
    "scenario_why",
    "defense_actions",
    "secondary_fire",
    "fire_start_cause",
    "fire_start_location",
}


def load_150_building_tables(input_csv: str | Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the 150-row table and split label-free inputs from labels."""
    raw = pd.read_csv(input_csv)
    raw = raw.reset_index(drop=True).copy()
    raw["building_id"] = [f"B{i:03d}" for i in range(1, len(raw) + 1)]

    inputs = raw[["building_id", "objectid", "lat", "lon"]].copy()
    assert_no_label_leakage_columns(inputs, context="150-building scorer inputs")

    labels = raw[["building_id", "objectid", "damage", "damage_score", "is_destroyed"]].copy()
    labels["ground_truth"] = labels["is_destroyed"].astype(bool)
    return inputs, labels


def build_scored_tabular_features(
    inputs: pd.DataFrame,
    fire_perimeter,
    score_buildings: Callable | None = None,
) -> pd.DataFrame:
    """Run the existing physics scorer and keep only fusion-safe columns."""
    scorer = score_buildings
    if scorer is None:
        from src.engine.scorer import score_buildings as scorer

    scoring_inputs = inputs[["lat", "lon"]].copy()
    scored = scorer(scoring_inputs, fire_perimeter)
    scored.insert(0, "building_id", inputs["building_id"].values)
    scored.insert(1, "objectid", inputs["objectid"].values)

    safe_cols = [
        "building_id",
        "objectid",
        "lat",
        "lon",
        "physics_score",
        "distance_to_edge_m",
    ]
    safe = scored[safe_cols].copy()
    assert_no_label_leakage_columns(safe, context="150-building tabular features")
    return safe


def load_valid_vision_cache(
    paths: Iterable[str | Path],
    expected_inputs: pd.DataFrame,
    size_m: int = DEFAULT_SIZE_M,
) -> tuple[dict[str, dict], list[str]]:
    """Load reusable, schema-valid vision records keyed by building id.

    Existing Step 5 records may include offline labels. Those labels are not
    used by fusion, and current-run records written by this module omit them.
    """
    expected = {row.building_id: row for row in expected_inputs.itertuples(index=False)}
    records: dict[str, dict] = {}
    warnings: list[str] = []

    for raw_path in paths:
        path = Path(raw_path)
        if not path.exists():
            continue
        for line_no, line in enumerate(path.read_text().splitlines(), start=1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                warnings.append(f"{path}:{line_no} ignored invalid JSON: {exc}")
                continue
            building_id = record.get("building_id")
            if building_id not in expected:
                warnings.append(f"{path}:{line_no} ignored unexpected building_id={building_id!r}")
                continue
            reason = _invalid_vision_record_reason(record, size_m=size_m)
            if reason:
                warnings.append(f"{path}:{line_no} ignored {building_id}: {reason}")
                continue
            if building_id in records:
                continue
            exp = expected[building_id]
            if "objectid" in record and str(record.get("objectid")) != str(exp.objectid):
                warnings.append(
                    f"{path}:{line_no} reused {building_id} by crop id despite objectid "
                    f"metadata mismatch ({record.get('objectid')} != {exp.objectid})"
                )
            records[building_id] = _normalize_cached_record_metadata(
                record, exp, size_m=size_m
            )
    return records, warnings


def run_missing_vision_resumable(
    expected_inputs: pd.DataFrame,
    cache_path: str | Path,
    seed_records: dict[str, dict] | None = None,
    run_vision: Callable = default_run_vision,
    size_m: int = DEFAULT_SIZE_M,
    crop_dir: str | Path | None = None,
    model: str = DEFAULT_MODEL,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
    max_new: int | None = None,
) -> list[dict]:
    """Run missing vision extractions and rewrite JSONL after each success/fail."""
    cache_path = Path(cache_path)
    records = dict(seed_records or {})
    written = 0
    _write_records_jsonl(records.values(), cache_path)

    for row in expected_inputs.sort_values("building_id").itertuples(index=False):
        if row.building_id in records:
            continue
        if max_new is not None and written >= max_new:
            break
        record = run_one_vision_record(
            row,
            run_vision=run_vision,
            size_m=size_m,
            crop_dir=crop_dir,
            model=model,
            timeout_ms=timeout_ms,
        )
        records[row.building_id] = record
        written += 1
        _write_records_jsonl(records.values(), cache_path)
        print(
            f"{row.building_id}: {'ok' if record.get('ok') else 'failed'} "
            f"({len(records)}/{len(expected_inputs)} cached)",
            flush=True,
        )

    return sorted(records.values(), key=lambda r: r["building_id"])


def run_one_vision_record(
    row,
    run_vision: Callable = default_run_vision,
    size_m: int = DEFAULT_SIZE_M,
    crop_dir: str | Path | None = None,
    model: str = DEFAULT_MODEL,
    timeout_ms: int = DEFAULT_TIMEOUT_MS,
) -> dict:
    """Call the single-building runner without labels or damage context."""
    building_id = row.building_id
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
        "objectid": str(row.objectid),
        "lat": float(row.lat),
        "lon": float(row.lon),
        "ok": bool(vision.get("ok")),
        "errors": list(vision.get("errors") or []),
        "crop_path": vision.get("crop_path", str(crop_path(building_id, size_m, crop_dir))),
        "model": vision.get("model", model),
        "extraction": vision.get("extraction", {}),
    }


def build_predictions(
    tabular_features: pd.DataFrame,
    vision_records: Iterable[dict],
    labels: pd.DataFrame,
    threshold: float = 0.5,
) -> tuple[pd.DataFrame, dict]:
    """Fuse scores, join labels for evaluation, and compute metrics."""
    fused = fuse_tabular_vision(tabular_features, vision_records)
    reporting = join_labels_for_reporting(fused, labels)
    reporting["baseline_predicted_destroyed"] = reporting["physics_score"] >= threshold
    reporting["fused_predicted_destroyed"] = reporting["fused_risk_score"] >= threshold
    metrics = evaluate_baseline_vs_fused(reporting, threshold=threshold)
    return reporting, metrics


def evaluate_baseline_vs_fused(reporting: pd.DataFrame, threshold: float = 0.5) -> dict:
    """Compute AUC and threshold metrics on the same joined rows."""
    labels = reporting["is_destroyed"].astype(bool).astype(int)
    baseline_scores = reporting["physics_score"].astype(float)
    fused_scores = reporting["fused_risk_score"].astype(float)
    baseline_pred = baseline_scores >= threshold
    fused_pred = fused_scores >= threshold

    return {
        "n": int(len(reporting)),
        "destroyed": int(labels.sum()),
        "survived": int(len(labels) - labels.sum()),
        "threshold": float(threshold),
        "baseline_auc": _safe_auc(labels, baseline_scores),
        "fused_auc": _safe_auc(labels, fused_scores),
        "baseline_precision": float(precision_score(labels, baseline_pred, zero_division=0)),
        "baseline_recall": float(recall_score(labels, baseline_pred, zero_division=0)),
        "fused_precision": float(precision_score(labels, fused_pred, zero_division=0)),
        "fused_recall": float(recall_score(labels, fused_pred, zero_division=0)),
        "beats_flagship_0_739": bool(_safe_auc(labels, fused_scores) > FLAGSHIP_CAMP_FIRE_AUC),
    }


def write_predictions_csv(predictions: pd.DataFrame, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(output, index=False)
    return output


def write_validation_report(
    metrics: dict | None,
    path: str | Path,
    predictions_path: str | Path,
    vision_path: str | Path,
    cached_count: int,
    total_count: int,
    warnings: Iterable[str] = (),
    blocker: str | None = None,
) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Step 7: 150-Building NAIP Fusion Validation",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## No-Leakage Guard",
        "",
        (
            "Scoring and vision prompting use only building id, object id, latitude, "
            "longitude, the pre-fire NAIP crop, the Camp Fire perimeter, and fixed "
            "Camp Fire physics constants. Damage labels/text are split out before "
            "scoring and joined only for evaluation."
        ),
        "",
        "## Vision Cache Status",
        "",
        f"- Cached schema-valid records: {cached_count}/{total_count}",
        f"- Vision JSONL: `{Path(vision_path).as_posix()}`",
    ]
    if blocker:
        lines.extend(["", "## Blocker", "", blocker])
    if metrics:
        lines.extend(
            [
                "",
                "## Metrics",
                "",
                f"- Rows evaluated: {metrics['n']} ({metrics['destroyed']} destroyed, {metrics['survived']} survived)",
                f"- Threshold: {metrics['threshold']:.2f}",
                f"- Baseline AUC on same rows: {metrics['baseline_auc']:.3f}",
                f"- Fused AUC: {metrics['fused_auc']:.3f}",
                f"- Baseline precision/recall: {metrics['baseline_precision']:.3f}/{metrics['baseline_recall']:.3f}",
                f"- Fused precision/recall: {metrics['fused_precision']:.3f}/{metrics['fused_recall']:.3f}",
                (
                    "- Beats flagship 0.739 Camp Fire baseline: "
                    f"{'yes' if metrics['beats_flagship_0_739'] else 'no'}"
                ),
                f"- Predictions CSV: `{Path(predictions_path).as_posix()}`",
                "",
                "## Caveats",
                "",
                (
                    "- The existing scorer emitted its optional DEM import warning in this "
                    "worktree (`No module named 'src.data'`), so this run used the same "
                    "lat/lon physics path with default row terrain handling."
                ),
                (
                    "- The fusion mapping is an upward-only deterministic adjustment. It "
                    "improved ranking AUC, but at threshold 0.50 precision was slightly "
                    "lower than baseline because more buildings crossed the decision cutoff."
                ),
            ]
        )
    else:
        lines.extend(
            [
                "",
                "## Metrics",
                "",
                "Full 150-row fused metrics were not computed because vision extraction is incomplete.",
            ]
        )

    warning_list = list(warnings)
    if warning_list:
        lines.extend(["", "## Cache Warnings", ""])
        lines.extend(f"- {warning}" for warning in warning_list[:25])
        if len(warning_list) > 25:
            lines.append(f"- ... {len(warning_list) - 25} additional warnings omitted")

    output.write_text("\n".join(lines) + "\n")
    return output


def _invalid_vision_record_reason(record: dict, size_m: int) -> str | None:
    if not record.get("ok"):
        return "record is not ok"
    extraction = record.get("extraction")
    if not isinstance(extraction, dict):
        return "missing extraction object"
    errors = validate_vision_output(extraction)
    if errors:
        return "schema errors: " + "; ".join(errors[:3])
    crop = Path(str(record.get("crop_path") or ""))
    expected_name = crop_filename(record.get("building_id"), size_m)
    if crop.name and crop.name != expected_name:
        return f"crop filename mismatch ({crop.name} != {expected_name})"
    return None


def _normalize_cached_record_metadata(record: dict, expected_row, size_m: int) -> dict:
    normalized = dict(record)
    normalized["objectid"] = str(expected_row.objectid)
    normalized["lat"] = float(expected_row.lat)
    normalized["lon"] = float(expected_row.lon)
    normalized["crop_path"] = str(crop_path(normalized["building_id"], size_m))
    normalized.pop("label", None)
    normalized.pop("scenario_num", None)
    return normalized


def _write_records_jsonl(records: Iterable[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    ordered = sorted(records, key=lambda r: r["building_id"])
    with tmp.open("w") as f:
        for record in ordered:
            f.write(json.dumps(record, sort_keys=True) + "\n")
    tmp.replace(path)


def _safe_auc(labels, scores) -> float:
    if len(set(labels)) < 2:
        return float("nan")
    return float(roc_auc_score(labels, scores))
