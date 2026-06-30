#!/usr/bin/env python3
"""Acquire, verify, and lock data-layer artifacts with provenance manifests."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.data_quality_audit import audit_crs_consistency  # noqa: E402
from src.config import CAMP_FIRE, DATA_DIR  # noqa: E402

VECTOR_EXTENSIONS = {".geojson", ".json", ".gpkg", ".shp"}
CSV_EXTENSIONS = {".csv"}
DEFAULT_NULL_THRESHOLD = 0.90


@dataclass
class DatasetStats:
    crs: str | None
    bounds: dict[str, float] | None
    feature_count: int
    warnings: list[str]
    critical: list[str]
    details: dict[str, Any]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def rel_path(path: Path) -> str:
    absolute = path if path.is_absolute() else PROJECT_ROOT / path
    try:
        return str(absolute.relative_to(PROJECT_ROOT))
    except ValueError:
        pass
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def checksum_entries(paths: list[Path]) -> list[dict[str, Any]]:
    entries = []
    for path in paths:
        entries.append(
            {
                "path": rel_path(path),
                "sha256": sha256_file(path),
                "bytes": path.stat().st_size,
            }
        )
    return entries


def merge_bounds(existing: dict[str, float] | None, new: dict[str, float] | None) -> dict[str, float] | None:
    if not new:
        return existing
    if not existing:
        return new
    return {
        "min_lon": min(existing["min_lon"], new["min_lon"]),
        "min_lat": min(existing["min_lat"], new["min_lat"]),
        "max_lon": max(existing["max_lon"], new["max_lon"]),
        "max_lat": max(existing["max_lat"], new["max_lat"]),
    }


def bounds_from_sequence(bounds: Any) -> dict[str, float]:
    return {
        "min_lon": float(bounds[0]),
        "min_lat": float(bounds[1]),
        "max_lon": float(bounds[2]),
        "max_lat": float(bounds[3]),
    }


def bounds_within(bounds: dict[str, float], expected: dict[str, float]) -> bool:
    return (
        expected["min_lon"] <= bounds["min_lon"]
        and expected["max_lon"] >= bounds["max_lon"]
        and expected["min_lat"] <= bounds["min_lat"]
        and expected["max_lat"] >= bounds["max_lat"]
    )


def parse_expected_bounds(value: str | None) -> dict[str, float] | None:
    if not value:
        return None
    parsed = json.loads(value)
    required = {"min_lon", "min_lat", "max_lon", "max_lat"}
    missing = required - set(parsed)
    if missing:
        raise ValueError(f"Expected bounds missing keys: {sorted(missing)}")
    return {key: float(parsed[key]) for key in required}


def verify_vector(path: Path, null_threshold: float) -> DatasetStats:
    gdf = gpd.read_file(path)
    warnings: list[str] = []
    critical: list[str] = []
    details: dict[str, Any] = {"path": rel_path(path), "kind": "vector"}
    explicit_crs = True
    if path.suffix.lower() in {".geojson", ".json"}:
        try:
            explicit_crs = "crs" in json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            explicit_crs = False

    crs = f"EPSG:{gdf.crs.to_epsg()}" if gdf.crs and gdf.crs.to_epsg() else str(gdf.crs) if gdf.crs else None
    if crs is None or not explicit_crs:
        critical.append(f"CRS: {rel_path(path)} has no CRS set")
    elif crs != "EPSG:4326":
        critical.append(f"CRS: {rel_path(path)} is {crs}, expected EPSG:4326")

    invalid = int((~gdf.geometry.is_valid.fillna(False)).sum())
    empty = int(gdf.geometry.is_empty.fillna(True).sum())
    null_geometry = int(gdf.geometry.isna().sum())
    duplicate_geometries = int(gdf.geometry.astype(str).duplicated().sum())
    if invalid:
        critical.append(f"GEOMETRY: {rel_path(path)} has {invalid} invalid geometries")
    if empty or null_geometry:
        critical.append(f"GEOMETRY: {rel_path(path)} has {empty} empty and {null_geometry} null geometries")
    if duplicate_geometries:
        warnings.append(f"DUPLICATES: {rel_path(path)} has {duplicate_geometries} duplicate geometries")

    high_null_columns = {
        col: round(float(gdf[col].isna().mean()), 6)
        for col in gdf.columns
        if col != gdf.geometry.name and float(gdf[col].isna().mean()) > null_threshold
    }
    if high_null_columns:
        warnings.append(f"NULLS: {rel_path(path)} has columns above threshold {null_threshold}")

    details.update(
        {
            "feature_count": int(len(gdf)),
            "crs": crs,
            "explicit_crs": explicit_crs,
            "bounds": bounds_from_sequence(gdf.total_bounds) if len(gdf) else None,
            "invalid_geometries": invalid,
            "empty_geometries": empty,
            "null_geometries": null_geometry,
            "duplicate_geometries": duplicate_geometries,
            "high_null_columns": high_null_columns,
        }
    )
    return DatasetStats(crs, details["bounds"], int(len(gdf)), warnings, critical, details)


def verify_csv(path: Path, null_threshold: float) -> DatasetStats:
    df = pd.read_csv(path)
    warnings: list[str] = []
    critical: list[str] = []
    details: dict[str, Any] = {"path": rel_path(path), "kind": "csv"}
    lat_col = "lat" if "lat" in df.columns else "Latitude" if "Latitude" in df.columns else None
    lon_col = "lon" if "lon" in df.columns else "Longitude" if "Longitude" in df.columns else None

    bounds = None
    crs = None
    if lat_col and lon_col:
        crs = "EPSG:4326"
        valid = df[df[lat_col].notna() & df[lon_col].notna()]
        if len(valid):
            bounds = {
                "min_lon": float(valid[lon_col].min()),
                "min_lat": float(valid[lat_col].min()),
                "max_lon": float(valid[lon_col].max()),
                "max_lat": float(valid[lat_col].max()),
            }
            out_of_range = valid[
                ~valid[lat_col].between(-90, 90) | ~valid[lon_col].between(-180, 180)
            ]
            if len(out_of_range):
                critical.append(f"CRS: {rel_path(path)} has {len(out_of_range)} lat/lon rows outside WGS84 bounds")
    else:
        warnings.append(f"CRS: {rel_path(path)} has no lat/lon columns; CRS not inferred")

    high_null_columns = {
        col: round(float(df[col].isna().mean()), 6)
        for col in df.columns
        if float(df[col].isna().mean()) > null_threshold
    }
    if high_null_columns:
        warnings.append(f"NULLS: {rel_path(path)} has columns above threshold {null_threshold}")

    duplicate_rows = int(df.duplicated().sum())
    if duplicate_rows:
        warnings.append(f"DUPLICATES: {rel_path(path)} has {duplicate_rows} duplicate rows")

    details.update(
        {
            "feature_count": int(len(df)),
            "crs": crs,
            "bounds": bounds,
            "high_null_columns": high_null_columns,
            "duplicate_rows": duplicate_rows,
        }
    )
    return DatasetStats(crs, bounds, int(len(df)), warnings, critical, details)


def verify_files(
    paths: list[Path],
    null_threshold: float,
    expected_bounds: dict[str, float] | None = None,
) -> dict[str, Any]:
    warnings: list[str] = []
    critical: list[str] = []
    details: list[dict[str, Any]] = []
    bounds: dict[str, float] | None = None
    crs_values: set[str] = set()
    feature_count = 0

    if not paths:
        critical.append("SOURCE: no dataset files supplied")

    for path in paths:
        if not path.exists():
            critical.append(f"SOURCE: {path} does not exist")
            continue
        suffix = path.suffix.lower()
        if suffix in VECTOR_EXTENSIONS:
            stats = verify_vector(path, null_threshold)
        elif suffix in CSV_EXTENSIONS:
            stats = verify_csv(path, null_threshold)
        else:
            warnings.append(f"FORMAT: {rel_path(path)} has unsupported verification extension {suffix}")
            continue
        warnings.extend(stats.warnings)
        critical.extend(stats.critical)
        details.append(stats.details)
        bounds = merge_bounds(bounds, stats.bounds)
        if expected_bounds and stats.bounds and not bounds_within(stats.bounds, expected_bounds):
            critical.append(
                f"EXTENT: {rel_path(path)} bounds {stats.bounds} outside expected AOI {expected_bounds}"
            )
        if stats.crs:
            crs_values.add(stats.crs)
        feature_count += stats.feature_count

    project_crs_report: dict[str, Any] = {}
    project_crs_issues = audit_crs_consistency(project_crs_report)
    warnings.extend(f"PROJECT_AUDIT: {issue}" for issue in project_crs_issues)

    if len(crs_values) > 1:
        critical.append(f"CRS: mixed CRS values found: {sorted(crs_values)}")

    return {
        "critical": critical,
        "warnings": warnings,
        "bounds": bounds,
        "crs": sorted(crs_values)[0] if len(crs_values) == 1 else None,
        "feature_count": feature_count,
        "details": details,
        "project_crs_consistency": project_crs_report.get("crs_consistency", {}),
    }


def write_manifest(
    dataset: str,
    files: list[Path],
    verification: dict[str, Any],
    manifest_path: Path,
    source: str,
    source_urls: list[str],
    acquired_by: str,
    coverage_pct: float,
    rows_dropped: dict[str, Any],
    license_name: str,
    lock: bool,
    report_path: Path,
) -> dict[str, Any]:
    critical_count = len(verification["critical"])
    status = "fail" if critical_count else "warn" if verification["warnings"] else "pass"
    manifest = {
        "dataset": dataset,
        "source": source,
        "source_urls": source_urls,
        "acquired_utc": utc_now(),
        "acquired_by": acquired_by,
        "files": checksum_entries(files),
        "crs": verification["crs"],
        "bounds": verification["bounds"],
        "feature_count": verification["feature_count"],
        "coverage_pct": coverage_pct,
        "rows_dropped": rows_dropped,
        "verify": {
            "status": status,
            "critical": critical_count,
            "warnings": verification["warnings"],
            "report_path": rel_path(report_path),
        },
        "locked": bool(lock and critical_count == 0),
        "license": license_name,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def command_verify(args: argparse.Namespace) -> int:
    files = [Path(p) for p in args.file]
    report_path = Path(args.report_path)
    verification = verify_files(files, args.null_threshold, parse_expected_bounds(args.expected_bounds_json))
    report = {
        "dataset": args.dataset,
        "generated_utc": utc_now(),
        "files": [rel_path(path) for path in files],
        **verification,
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    rows_dropped = json.loads(args.rows_dropped_json) if args.rows_dropped_json else {"count": 0, "reason": ""}
    manifest = write_manifest(
        dataset=args.dataset,
        files=files,
        verification=verification,
        manifest_path=Path(args.manifest),
        source=args.source,
        source_urls=args.source_url,
        acquired_by=args.acquired_by,
        coverage_pct=args.coverage_pct,
        rows_dropped=rows_dropped,
        license_name=args.license,
        lock=args.lock,
        report_path=report_path,
    )
    print(json.dumps({"status": manifest["verify"]["status"], "manifest": rel_path(Path(args.manifest))}, indent=2))
    return 1 if manifest["verify"]["critical"] else 0


def clean_camp_fire(output_dir: Path, null_threshold: float) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    source_csv = DATA_DIR / "processed" / "camp_fire_clean.csv"
    source_perimeter = DATA_DIR / "processed" / "camp_fire_2018_perimeter.geojson"
    cleaned_csv = output_dir / "camp_fire_clean_layer1.csv"
    cleaned_perimeter = output_dir / "camp_fire_2018_perimeter_layer1.geojson"

    df = pd.read_csv(source_csv)
    input_rows = int(len(df))
    high_null_columns = [
        col for col in df.columns if float(df[col].isna().mean()) > null_threshold
    ]
    cleaned_df = df.drop(columns=high_null_columns)
    cleaned_df.to_csv(cleaned_csv, index=False)

    gdf = gpd.read_file(source_perimeter)
    input_features = int(len(gdf))
    duplicate_mask = gdf.geometry.astype(str).duplicated(keep="first")
    duplicate_geometries_dropped = int(duplicate_mask.sum())
    cleaned_gdf = gdf.loc[~duplicate_mask].copy()
    deduped_features = int(len(cleaned_gdf))
    if "incidentname" in cleaned_gdf.columns:
        camp_mask = cleaned_gdf["incidentname"].astype(str).str.upper().eq("CAMP")
        if "fireyear" in cleaned_gdf.columns:
            camp_mask &= cleaned_gdf["fireyear"].astype("Int64").eq(2018)
        cleaned_gdf = cleaned_gdf.loc[camp_mask].copy()
    if "latest" in cleaned_gdf.columns:
        latest_mask = cleaned_gdf["latest"].astype(str).str.upper().eq("Y")
        if latest_mask.any():
            cleaned_gdf = cleaned_gdf.loc[latest_mask].copy()
    if len(cleaned_gdf) > 1:
        sort_cols = [col for col in ["perimeterdatetime", "datecurrent"] if col in cleaned_gdf.columns]
        if sort_cols:
            cleaned_gdf = cleaned_gdf.sort_values(sort_cols).tail(1).copy()
    non_target_perimeters_dropped = deduped_features - int(len(cleaned_gdf))
    perimeter_high_null_columns = [
        col
        for col in cleaned_gdf.columns
        if col != cleaned_gdf.geometry.name and float(cleaned_gdf[col].isna().mean()) > null_threshold
    ]
    cleaned_gdf = cleaned_gdf.drop(columns=perimeter_high_null_columns)
    cleaned_gdf.to_file(cleaned_perimeter, driver="GeoJSON")

    report = {
        "generated_utc": utc_now(),
        "null_threshold": null_threshold,
        "inputs": {
            "csv": rel_path(source_csv),
            "perimeter": rel_path(source_perimeter),
        },
        "outputs": {
            "csv": rel_path(cleaned_csv),
            "perimeter": rel_path(cleaned_perimeter),
        },
        "csv": {
            "input_rows": input_rows,
            "output_rows": int(len(cleaned_df)),
            "rows_dropped": input_rows - int(len(cleaned_df)),
            "input_columns": int(len(df.columns)),
            "output_columns": int(len(cleaned_df.columns)),
            "columns_dropped": high_null_columns,
            "columns_dropped_count": int(len(high_null_columns)),
        },
        "perimeter": {
            "input_features": input_features,
            "output_features": int(len(cleaned_gdf)),
            "duplicate_geometries_dropped": duplicate_geometries_dropped,
            "non_target_perimeters_dropped": non_target_perimeters_dropped,
            "columns_dropped": perimeter_high_null_columns,
            "columns_dropped_count": int(len(perimeter_high_null_columns)),
        },
    }
    cleanup_report = output_dir / "cleanup_report.json"
    cleanup_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cleanup_report": rel_path(cleanup_report), **report}, indent=2))
    return report


def command_clean_camp_fire(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir)
    report = clean_camp_fire(output_dir, args.null_threshold)
    if not args.lock:
        return 0

    files = [
        output_dir / "camp_fire_clean_layer1.csv",
        output_dir / "camp_fire_2018_perimeter_layer1.geojson",
    ]
    verify_report_path = output_dir / "VERIFY_REPORT.json"
    rows_dropped = {
        "count": (
            report["csv"]["rows_dropped"]
            + report["perimeter"]["duplicate_geometries_dropped"]
            + report["perimeter"]["non_target_perimeters_dropped"]
        ),
        "reason": "Dropped duplicate and non-target perimeter geometries and removed high-null columns in derived outputs",
        "details": {
            "csv_rows_dropped": report["csv"]["rows_dropped"],
            "columns_dropped_count": report["csv"]["columns_dropped_count"],
            "columns_dropped": report["csv"]["columns_dropped"],
            "duplicate_perimeter_geometries_dropped": report["perimeter"]["duplicate_geometries_dropped"],
            "non_target_perimeters_dropped": report["perimeter"]["non_target_perimeters_dropped"],
            "perimeter_columns_dropped_count": report["perimeter"]["columns_dropped_count"],
            "perimeter_columns_dropped": report["perimeter"]["columns_dropped"],
        },
    }
    verification = verify_files(files, args.null_threshold, CAMP_FIRE["bbox"])
    coverage_pct = (
        args.coverage_pct
        if args.coverage_pct is not None
        else round((report["csv"]["output_rows"] / report["csv"]["input_rows"]) * 100, 6)
        if report["csv"]["input_rows"]
        else 0.0
    )
    verify_report_path.write_text(
        json.dumps(
            {
                "dataset": args.dataset,
                "generated_utc": utc_now(),
                "cleanup_report": report,
                **verification,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    manifest = write_manifest(
        dataset=args.dataset,
        files=files,
        verification=verification,
        manifest_path=output_dir / "MANIFEST.json",
        source="Derived from processed Camp Fire DINS and perimeter data",
        source_urls=[
            rel_path(DATA_DIR / "processed" / "camp_fire_clean.csv"),
            rel_path(DATA_DIR / "processed" / "camp_fire_2018_perimeter.geojson"),
        ],
        acquired_by=args.acquired_by,
        coverage_pct=coverage_pct,
        rows_dropped=rows_dropped,
        license_name=args.license,
        lock=True,
        report_path=verify_report_path,
    )
    return 1 if manifest["verify"]["critical"] else 0


def command_report(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    verify_report = json.loads((PROJECT_ROOT / manifest["verify"]["report_path"]).read_text(encoding="utf-8"))
    cleanup_report = verify_report.get("cleanup_report", {})
    lines = [
        "# Layer 1 Data Lock Evidence",
        "",
        f"Generated UTC: `{utc_now()}`",
        "",
        "## Dataset",
        "",
        f"- Manifest: `{rel_path(manifest_path)}`",
        f"- Dataset: `{manifest['dataset']}`",
        f"- Verify status: `{manifest['verify']['status']}`",
        f"- Locked: `{manifest['locked']}`",
        f"- CRS: `{manifest['crs']}`",
        f"- Feature count: `{manifest['feature_count']}`",
        f"- Coverage pct: `{manifest['coverage_pct']}`",
        f"- Critical findings: `{manifest['verify']['critical']}`",
        f"- Warning count: `{len(manifest['verify']['warnings'])}`",
        "",
        "## Cleanup Evidence",
        "",
    ]
    if cleanup_report:
        lines.extend(
            [
                f"- CSV input rows: `{cleanup_report['csv']['input_rows']}`",
                f"- CSV output rows: `{cleanup_report['csv']['output_rows']}`",
                f"- CSV columns dropped: `{cleanup_report['csv']['columns_dropped_count']}`",
                f"- Dropped columns: `{', '.join(cleanup_report['csv']['columns_dropped'])}`",
                f"- Perimeter input features: `{cleanup_report['perimeter']['input_features']}`",
                f"- Perimeter output features: `{cleanup_report['perimeter']['output_features']}`",
                f"- Duplicate perimeter geometries dropped: `{cleanup_report['perimeter']['duplicate_geometries_dropped']}`",
                f"- Non-target perimeter features dropped: `{cleanup_report['perimeter']['non_target_perimeters_dropped']}`",
                f"- Perimeter columns dropped: `{cleanup_report['perimeter']['columns_dropped_count']}`",
            ]
        )
    lines.extend(["", "## Commands", ""])
    lines.extend(f"- `{command}`" for command in args.command)
    Path(args.output).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"report": args.output}, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command_name", required=True)

    verify = subparsers.add_parser("verify", help="Verify files and write a manifest.")
    verify.add_argument("--dataset", required=True)
    verify.add_argument("--file", action="append", required=True)
    verify.add_argument("--manifest", required=True)
    verify.add_argument("--report-path", required=True)
    verify.add_argument("--source", required=True)
    verify.add_argument("--source-url", action="append", default=[])
    verify.add_argument("--acquired-by", default="scripts/acquire_verify.py")
    verify.add_argument("--coverage-pct", type=float, default=0.0)
    verify.add_argument("--rows-dropped-json")
    verify.add_argument("--license", default="unknown")
    verify.add_argument("--null-threshold", type=float, default=DEFAULT_NULL_THRESHOLD)
    verify.add_argument("--expected-bounds-json")
    verify.add_argument("--lock", action="store_true")
    verify.set_defaults(func=command_verify)

    clean = subparsers.add_parser("clean-camp-fire", help="Write derived Camp Fire Layer 1 cleaned files.")
    clean.add_argument("--output-dir", default=str(DATA_DIR / "processed" / "camp_fire_layer1_clean"))
    clean.add_argument("--dataset", default="camp_fire_layer1_clean")
    clean.add_argument("--null-threshold", type=float, default=DEFAULT_NULL_THRESHOLD)
    clean.add_argument("--coverage-pct", type=float)
    clean.add_argument("--acquired-by", default="scripts/acquire_verify.py clean-camp-fire")
    clean.add_argument("--license", default="source-derived; see upstream CAL FIRE/NIFC terms")
    clean.add_argument("--lock", action="store_true")
    clean.set_defaults(func=command_clean_camp_fire)

    report = subparsers.add_parser("write-report", help="Write tracked markdown evidence from a manifest.")
    report.add_argument("--manifest", required=True)
    report.add_argument("--output", required=True)
    report.add_argument("--command", action="append", required=True)
    report.set_defaults(func=command_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
