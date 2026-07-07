#!/usr/bin/env python3
"""Evaluate whether frozen physics scores separate intermediate DINS damage.

This is an evaluation-only analysis. DINS damage classes are used only after the
frozen reconstruction engine has produced per-building exposure scores from
pre-fire and fire-time inputs.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from shapely.geometry import Point


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src import receipts  # noqa: E402

DEFAULT_RECEIPT = PROJECT_ROOT / "intermediate_damage_receipt.json"

DAMAGE_ORDER = {
    "No Damage": 0,
    "Affected (1-9%)": 1,
    "Affected (>0-10%)": 1,
    "Minor (10-25%)": 2,
    "Major (26-50%)": 3,
    "Major (25-50%)": 3,
    "Destroyed (>50%)": 4,
    "Destroyed": 4,
}
CLASS_NAMES = {
    0: "No Damage",
    1: "Affected",
    2: "Minor",
    3: "Major",
    4: "Destroyed",
}
INTERMEDIATE_ORDINALS = {1, 2, 3}
FRAGILE_N = 30


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_json_safe(v) for v in value]
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        if np.isnan(value):
            return None
        return float(value)
    if isinstance(value, np.ndarray):
        return [_json_safe(v) for v in value.tolist()]
    if not isinstance(value, str | bytes | bool | int | float) and pd.isna(value):
        return None
    return value


def repo_rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path.resolve())


def file_sha256(path: Path) -> str | None:
    if not path.exists() or not path.is_file():
        return None
    return receipts.sha256_file(path)


def camp_manifest_path() -> Path:
    # Camp manifest, dual-layout (event-pack first, legacy fallback); honours a
    # runtime DATA_DIR override set by set_data_dir.
    from src.data_paths import resolve_manifest_path

    return resolve_manifest_path("camp2018")


def manifest_hashes() -> dict[str, str]:
    # Keys are normalized to legacy form ("data/raw/...") so the receipt's
    # logical input paths match in both data layouts — the same pattern the
    # benchmark gate's ablation lane uses.
    manifest = camp_manifest_path()
    if not manifest.exists():
        return {}
    return {entry.legacy_path: entry.sha256 for entry in receipts.parse_manifest(manifest)}


def git_command(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def ember_wind_merged_into_main() -> bool:
    result = git_command(
        ["merge-base", "--is-ancestor", "origin/physics/ember-wind", "origin/main"]
    )
    return result.returncode == 0


def path_record(path: Path, rel_path: str, manifest: dict[str, str]) -> dict[str, Any]:
    actual = file_sha256(path) if path.exists() and path.is_file() else None
    expected = manifest.get(rel_path)
    return {
        "path": str(path),
        "manifest_path": rel_path,
        "exists": path.exists(),
        "manifest_sha256": expected,
        "actual_sha256": actual,
        "matches_manifest": bool(expected and actual == expected),
    }


def set_data_dir(data_dir: Path | None) -> None:
    if data_dir is not None:
        os.environ["DATA_DIR"] = str(data_dir.resolve())


def require_inputs() -> dict[str, Path]:
    from src.data_paths import resolve_data_path

    # resolve_data_path honours a runtime os.environ["DATA_DIR"] override (set by
    # set_data_dir) and is event-pack-first with a legacy fallback.
    paths = {
        "dins": resolve_data_path("raw/camp_fire_full_with_addresses.csv"),
        "perimeter": resolve_data_path("processed/camp_fire_final.geojson"),
        "dem": resolve_data_path("external/dem/paradise_dem_3dep.tif"),
        "fuel": resolve_data_path("external/landfire/fbfm40.tif"),
        "canopy": resolve_data_path("external/nlcd/tree_canopy_cover.tif"),
        "ndvi": resolve_data_path("external/ndvi/camp_fire_ndvi_pre.tif"),
    }
    missing = [f"{name}: {path}" for name, path in paths.items() if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "locked Camp Fire inputs are missing; set DATA_DIR to the locked data store:\n"
            + "\n".join(missing)
        )
    return paths


def damage_ordinal(damage: str) -> int | None:
    if damage in DAMAGE_ORDER:
        return DAMAGE_ORDER[damage]
    for known, ordinal in DAMAGE_ORDER.items():
        if known in damage:
            return ordinal
    return None


def raw_dins_filter_summary(path: Path) -> dict[str, Any]:
    from src.validation.ground_truth import _is_camp_fire_record

    raw = pd.read_csv(path)
    camp_mask = []
    parseable_damage_labels = []
    unknown_or_missing_damage = 0
    for _, row in raw.iterrows():
        try:
            lat = float(row.get("Latitude", 0))
            lon = float(row.get("Longitude", 0))
        except (TypeError, ValueError):
            camp_mask.append(False)
            continue
        row_dict = {str(key): "" if pd.isna(value) else str(value) for key, value in row.items()}
        is_camp = bool(lat and lon and _is_camp_fire_record(row_dict, lat, lon))
        camp_mask.append(is_camp)
        if is_camp:
            damage = row.get("* Damage")
            if pd.isna(damage) or str(damage).strip() == "" or str(damage).strip() == "Unknown":
                unknown_or_missing_damage += 1
            else:
                parseable_damage_labels.append(str(damage).strip())

    camp = raw[pd.Series(camp_mask, index=raw.index)]
    non_camp = raw[~pd.Series(camp_mask, index=raw.index)]
    non_camp_incidents = (
        non_camp.groupby(["* Incident Name", "County", "* CAL FIRE Unit"], dropna=False)
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .to_dict(orient="records")
    )
    unknown_labels = sorted(
        {label for label in parseable_damage_labels if damage_ordinal(label) is None}
    )
    return {
        "raw_records": int(len(raw)),
        "camp_filter_records": int(len(camp)),
        "excluded_by_camp_filter": int(len(non_camp)),
        "excluded_by_camp_filter_breakdown": non_camp_incidents,
        "camp_records_with_unknown_or_missing_damage": int(unknown_or_missing_damage),
        "unrecognized_camp_damage_labels": unknown_labels,
    }


def load_scored_data(paths: dict[str, Path], max_records: int | None = None) -> pd.DataFrame:
    import geopandas as gpd

    from src.config import CAMP_FIRE
    from src.engine.reconstructor import reconstruct_fire_exposure
    from src.spatial.analysis import load_fire_perimeter
    from src.validation.ground_truth import load_ground_truth

    gt_df = load_ground_truth(paths["dins"])
    if max_records is not None:
        gt_df = gt_df.head(max_records).copy()

    unknown = sorted({d for d in gt_df["damage"].unique() if damage_ordinal(str(d)) is None})
    if unknown:
        raise ValueError(f"unrecognized DINS damage labels: {unknown}")

    geometry = [Point(lon, lat) for lon, lat in zip(gt_df["lon"], gt_df["lat"], strict=True)]
    parcels_gdf = gpd.GeoDataFrame(gt_df, geometry=geometry, crs="EPSG:4326")
    fire_perimeter = load_fire_perimeter(paths["perimeter"])
    scores = reconstruct_fire_exposure(
        parcels_gdf=parcels_gdf,
        fire_perimeter=fire_perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=paths["dem"],
        fuel_path=paths["fuel"],
        canopy_path=paths["canopy"],
        ndvi_path=paths["ndvi"],
        mode="reconstruction",
    )

    df = pd.concat([gt_df.reset_index(drop=True), scores.reset_index(drop=True)], axis=1)
    df.attrs.update(gt_df.attrs)
    df["damage_ordinal"] = df["damage"].map(lambda value: damage_ordinal(str(value)))
    df["damage_class"] = df["damage_ordinal"].map(CLASS_NAMES)
    df["is_intermediate"] = df["damage_ordinal"].isin(INTERMEDIATE_ORDINALS)
    df["is_no_damage"] = df["damage_ordinal"] == 0
    df["is_destroyed_ordinal"] = df["damage_ordinal"] == 4
    return df


def auc_metric(scores: pd.Series, labels: pd.Series) -> dict[str, Any]:
    from sklearn.metrics import roc_auc_score

    valid = ~(scores.isna() | labels.isna())
    score_values = scores[valid].astype(float)
    label_values = labels[valid].astype(int)
    positives = int(label_values.sum())
    negatives = int(len(label_values) - positives)
    if positives == 0 or negatives == 0:
        return {
            "auc": None,
            "n": int(len(label_values)),
            "positives": positives,
            "negatives": negatives,
        }
    return {
        "auc": float(roc_auc_score(label_values, score_values)),
        "n": int(len(label_values)),
        "positives": positives,
        "negatives": negatives,
    }


def spearman_metric(scores: pd.Series, ordinal: pd.Series) -> dict[str, Any]:
    valid = ~(scores.isna() | ordinal.isna())
    score_values = scores[valid].astype(float)
    ordinal_values = ordinal[valid].astype(float)
    if len(score_values) < 2 or ordinal_values.nunique() < 2 or score_values.nunique() < 2:
        return {"spearman": None, "p_value": None, "n": int(len(score_values))}
    result = stats.spearmanr(score_values, ordinal_values)
    return {
        "spearman": float(np.ravel(result.statistic)[0]),
        "p_value": float(np.ravel(result.pvalue)[0]),
        "n": int(len(score_values)),
    }


def distribution(df: pd.DataFrame) -> list[dict[str, Any]]:
    counts = (
        df.groupby(["damage_ordinal", "damage_class", "damage"], dropna=False)
        .size()
        .reset_index(name="count")
        .sort_values(["damage_ordinal", "damage"])
    )
    rows = []
    total = len(df)
    for row in counts.to_dict(orient="records"):
        rows.append(
            {
                "ordinal": int(row["damage_ordinal"]),
                "class": row["damage_class"],
                "raw_damage_label": row["damage"],
                "count": int(row["count"]),
                "share": float(row["count"] / total) if total else None,
                "statistically_fragile": bool(row["count"] < FRAGILE_N),
            }
        )
    return rows


def class_score_summary(df: pd.DataFrame, score_col: str) -> list[dict[str, Any]]:
    rows = []
    for ordinal, group in df.groupby("damage_ordinal"):
        values = group[score_col].dropna().astype(float)
        rows.append(
            {
                "ordinal": int(ordinal),
                "class": CLASS_NAMES.get(int(ordinal), str(ordinal)),
                "n": int(len(values)),
                "mean": float(values.mean()) if len(values) else None,
                "median": float(values.median()) if len(values) else None,
                "std": float(values.std(ddof=0)) if len(values) else None,
            }
        )
    return rows


def component_metrics(df: pd.DataFrame, include_wind: bool) -> list[dict[str, Any]]:
    candidates = {
        "total_intensity": "intensity_score",
        "distance": "distance_score",
        "vegetation_canopy": "canopy_cover_pct",
        "vegetation_dryness": "vegetation_dryness",
        "ember_exposure": "ember_exposure",
        "radiant_heat": "estimated_heat_flux_kw",
        "fireline_intensity": "fireline_intensity_kw_m",
        "cascade": "cascade_potential",
        "structure_spacing": "building_spacing_score",
    }
    if include_wind:
        candidates["wind_exposure"] = "wind_exposure"
    non_destroyed = df[~df["is_destroyed_ordinal"]].copy()
    intermediate = df[df["is_intermediate"]].copy()
    binary = non_destroyed["is_intermediate"].astype(int)
    rows = []
    for name, col in candidates.items():
        if col not in df.columns:
            continue
        rows.append(
            {
                "component": name,
                "score_column": col,
                "intermediate_vs_no_damage": auc_metric(non_destroyed[col], binary),
                "spearman_non_destroyed_ordinal": spearman_metric(
                    non_destroyed[col], non_destroyed["damage_ordinal"]
                ),
                "spearman_intermediate_classes_only": spearman_metric(
                    intermediate[col], intermediate["damage_ordinal"]
                ),
                "class_score_summary": class_score_summary(non_destroyed, col),
            }
        )
    if not include_wind:
        rows.append(
            {
                "component": "wind_exposure",
                "status": "not_available",
                "reason": (
                    "origin/physics/ember-wind is not merged into origin/main; "
                    "wind dependency metrics were not claimed"
                ),
            }
        )
    return rows


def best_available_component(rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    ranked = [
        row
        for row in rows
        if row.get("status") != "not_available"
        and row.get("intermediate_vs_no_damage", {}).get("auc") is not None
    ]
    if not ranked:
        return None
    best = max(ranked, key=lambda row: row["intermediate_vs_no_damage"]["auc"])
    return {
        "component": best["component"],
        "score_column": best["score_column"],
        "criterion": "highest intermediate-vs-no-damage AUC among available components",
        "auc": best["intermediate_vs_no_damage"]["auc"],
        "n": best["intermediate_vs_no_damage"]["n"],
    }


def git_provenance() -> dict[str, Any]:
    def run_git(args: list[str]) -> str | None:
        result = git_command(args)
        if result.returncode != 0:
            return None
        return result.stdout.strip()

    return {
        "commit": run_git(["rev-parse", "HEAD"]),
        "branch": run_git(["branch", "--show-current"]),
        "dirty": bool(run_git(["status", "--porcelain"])),
        "origin_main": run_git(["rev-parse", "origin/main"]),
        "origin_physics_ember_wind": run_git(["rev-parse", "origin/physics/ember-wind"]),
    }


def build_receipt(df: pd.DataFrame, paths: dict[str, Path], args: argparse.Namespace) -> dict[str, Any]:
    manifest = manifest_hashes()
    raw_summary = raw_dins_filter_summary(paths["dins"])
    wind_dependency_available = ember_wind_merged_into_main()
    rel_paths = {
        "dins": "data/raw/camp_fire_full_with_addresses.csv",
        "perimeter": "data/processed/camp_fire_final.geojson",
        "dem": "data/external/dem/paradise_dem_3dep.tif",
        "fuel": "data/external/landfire/fbfm40.tif",
        "canopy": "data/external/nlcd/tree_canopy_cover.tif",
        "ndvi": "data/external/ndvi/camp_fire_ndvi_pre.tif",
    }
    non_destroyed = df[~df["is_destroyed_ordinal"]].copy()
    intermediate = df[df["is_intermediate"]].copy()
    intermediate_binary = non_destroyed["is_intermediate"].astype(int)
    components = component_metrics(df, include_wind=wind_dependency_available)

    fragile = [
        {
            "class": row["class"],
            "raw_damage_label": row["raw_damage_label"],
            "n": row["count"],
            "note": f"n < {FRAGILE_N}; treat metric claims for this class as fragile",
        }
        for row in distribution(df)
        if row["statistically_fragile"]
    ]

    return {
        "schema_version": 1,
        "analysis": "satellite_blind_spot_intermediate_damage",
        "experiment_name": "SATELLITE-BLIND-SPOT intermediate DINS damage",
        "timestamp_utc": receipts.generated_at(),
        "command": receipts.command_line(),
        "reproduction_commands": [
            "cd /Users/jarvis-ops/agent-fire-physicist && .venv/bin/python scripts/acquire_verify.py",
            (
                "/Users/jarvis-ops/agent-fire-physicist/.venv/bin/python "
                "scripts/analyze_intermediate_damage.py "
                "--data-dir /Users/jarvis-ops/agent-fire-physicist/data "
                "--receipt intermediate_damage_receipt.json"
            ),
        ],
        "data_dir": str(args.data_dir.resolve()) if args.data_dir else os.environ.get("DATA_DIR", "data"),
        "max_records": args.max_records,
        "inputs": {
            name: path_record(path, rel_paths[name], manifest) for name, path in paths.items()
        },
        "manifest_verification": {
            "manifest_path": repo_rel(camp_manifest_path()),
            "manifest_entry_count": len(manifest),
            "listed_analysis_inputs_match_manifest": all(
                path_record(path, rel_paths[name], manifest)["matches_manifest"]
                for name, path in paths.items()
            ),
            "full_verify_command": (
                "cd /Users/jarvis-ops/agent-fire-physicist && "
                ".venv/bin/python scripts/acquire_verify.py"
            ),
        },
        "exclusion": {
            "records_before_filter": int(raw_summary["raw_records"]),
            "records_after_filter": int(len(df)),
            "count": int(df.attrs.get("excluded_count", 0)),
            "rule": df.attrs.get("exclusion_rule"),
            "expected_documented_count": 29,
            "raw_filter_summary": raw_summary,
            "damage_label_exclusions": {
                "unknown_or_missing_camp_damage_count": raw_summary[
                    "camp_records_with_unknown_or_missing_damage"
                ],
                "unrecognized_camp_damage_labels": raw_summary[
                    "unrecognized_camp_damage_labels"
                ],
                "reason": "Rows without a recognized DINS damage label cannot enter label metrics.",
            },
        },
        "class_distribution": distribution(df),
        "sample_sizes": {
            "all_records": int(len(df)),
            "non_destroyed_records": int(len(non_destroyed)),
            "intermediate_records": int(len(intermediate)),
            "no_damage_records": int((df["damage_ordinal"] == 0).sum()),
            "destroyed_records": int((df["damage_ordinal"] == 4).sum()),
        },
        "metrics": {
            "score_column": "intensity_score",
            "intermediate_vs_no_damage_non_destroyed_auc": auc_metric(
                non_destroyed["intensity_score"], intermediate_binary
            ),
            "spearman_non_destroyed_ordinal": spearman_metric(
                non_destroyed["intensity_score"], non_destroyed["damage_ordinal"]
            ),
            "spearman_intermediate_classes_only": spearman_metric(
                intermediate["intensity_score"], intermediate["damage_ordinal"]
            ),
            "class_score_summary_non_destroyed": class_score_summary(
                non_destroyed, "intensity_score"
            ),
        },
        "component_metrics": components,
        "best_separating_component": best_available_component(components),
        "component_availability": {
            "ember_exposure": "available",
            "distance": "available",
            "vegetation": "available",
            "wind": "available" if wind_dependency_available else "not_available",
        },
        "dependency_notes": [
            (
                "Base branch is origin/main; origin/physics/ember-wind is "
                + ("merged into origin/main." if wind_dependency_available else "not merged into origin/main.")
            ),
            "This receipt uses only component columns present in the origin/main frozen engine.",
            (
                "Wind dependency metrics are included only if origin/physics/ember-wind is "
                "an ancestor of origin/main at run time."
            ),
        ],
        "statistical_fragility_notes": fragile,
        "attestations": {
            "no_training": True,
            "no_tuning": True,
            "no_threshold_chasing": True,
            "read_only_locked_data": True,
            "dins_damage_fields_evaluation_only": True,
            "no_post_fire_fields_as_product_inputs": True,
        },
        "honesty_notes": [
            "No thresholds were tuned for these metrics.",
            "DINS damage labels are used only for evaluation after frozen physics scores are computed.",
            "No post-fire fields are fed into the reconstruction engine inputs.",
        ],
        "provenance": {
            "git": git_provenance(),
            "analysis_script_sha256": file_sha256(Path(__file__).resolve()),
            "python": sys.version,
        },
    }


def print_summary(receipt: dict[str, Any]) -> None:
    print("\nIntermediate damage analysis")
    print("=" * 44)
    print("Class distribution:")
    for row in receipt["class_distribution"]:
        flag = " fragile" if row["statistically_fragile"] else ""
        print(f"  {row['raw_damage_label']}: {row['count']}{flag}")

    metrics = receipt["metrics"]
    auc = metrics["intermediate_vs_no_damage_non_destroyed_auc"]
    sp_all = metrics["spearman_non_destroyed_ordinal"]
    sp_mid = metrics["spearman_intermediate_classes_only"]
    print("\nMain metrics:")
    print(f"  Intermediate vs no-damage AUC: {auc['auc']} (n={auc['n']})")
    print(f"  Spearman non-destroyed ordinal: {sp_all['spearman']} (n={sp_all['n']})")
    print(f"  Spearman intermediate-only ordinal: {sp_mid['spearman']} (n={sp_mid['n']})")

    print("\nComponent AUCs:")
    for row in receipt["component_metrics"]:
        if row.get("status") == "not_available":
            print(f"  {row['component']}: not_available ({row['reason']})")
            continue
        comp_auc = row["intermediate_vs_no_damage"]["auc"]
        print(f"  {row['component']}: {comp_auc}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Locked data directory. Also supported through DATA_DIR.",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=DEFAULT_RECEIPT,
        help=f"Output receipt JSON path. Defaults to {repo_rel(DEFAULT_RECEIPT)}.",
    )
    parser.add_argument(
        "--max-records",
        type=int,
        help="Optional smoke-test row cap. Omit for result-claiming receipts.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    set_data_dir(args.data_dir)
    sys.path.insert(0, str(PROJECT_ROOT))

    try:
        paths = require_inputs()
        df = load_scored_data(paths, max_records=args.max_records)
        receipt = build_receipt(df, paths, args)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    output_path = args.receipt if args.receipt.is_absolute() else PROJECT_ROOT / args.receipt
    receipts.write_receipt(output_path, _json_safe(receipt), trailing_newline=False)
    print_summary(receipt)
    print(f"\nReceipt written: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
