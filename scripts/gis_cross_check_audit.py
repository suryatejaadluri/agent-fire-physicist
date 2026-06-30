#!/usr/bin/env python3
"""Structured geospatial QA audit for vector/raster datasets."""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


VECTOR_EXTS = {".shp", ".geojson", ".gpkg", ".parquet", ".fgb"}
RASTER_EXTS = {".tif", ".tiff", ".img", ".vrt"}
JSON_EXTS = {".json"}


@dataclass
class Finding:
    severity: str
    check: str
    dataset: str
    message: str
    evidence: dict[str, Any]
    recommendation: str


def import_optional(name: str):
    try:
        return __import__(name)
    except Exception:
        return None


def discover_inputs(path: Path) -> list[Path]:
    if path.is_file():
        return [path]
    files: list[Path] = []
    for ext in sorted(VECTOR_EXTS | RASTER_EXTS):
        files.extend(path.rglob(f"*{ext}"))
    for candidate in path.rglob("*.json"):
        if looks_like_geojson(candidate):
            files.append(candidate)
    return sorted(set(files))


def looks_like_geojson(path: Path) -> bool:
    try:
        with path.open("r", encoding="utf-8") as f:
            head = json.load(f)
    except Exception:
        return False
    return isinstance(head, dict) and head.get("type") in {"FeatureCollection", "Feature", "GeometryCollection", "Point", "LineString", "Polygon", "MultiPoint", "MultiLineString", "MultiPolygon"}


def severity_rank(severity: str) -> int:
    return {"fail": 0, "warn": 1, "info": 2}.get(severity, 3)


def status_from_findings(findings: list[Finding], skipped: list[str]) -> str:
    if any(f.severity == "fail" for f in findings):
        return "fail"
    if any(f.severity == "warn" for f in findings):
        return "warn"
    if skipped and not findings:
        return "warn"
    return "pass"


def finite_bounds(bounds: Any) -> bool:
    try:
        return all(math.isfinite(float(v)) for v in bounds)
    except Exception:
        return False


def audit_vector(path: Path, expected_crs: str | None, baseline: dict[str, Any] | None) -> tuple[dict[str, Any], list[Finding], list[str]]:
    gpd = import_optional("geopandas")
    findings: list[Finding] = []
    skipped: list[str] = []
    meta: dict[str, Any] = {"path": str(path), "kind": "vector", "format": path.suffix.lower()}

    if gpd is None:
        skipped.append(f"vector:{path}: geopandas unavailable")
        return meta, findings, skipped

    try:
        gdf = gpd.read_file(path)
    except Exception as exc:
        findings.append(Finding("fail", "read_vector", str(path), "Could not read vector dataset.", {"error": str(exc)}, "Verify format, driver support, and file sidecars."))
        return meta, findings, skipped

    meta.update(
        {
            "feature_count": int(len(gdf)),
            "columns": list(map(str, gdf.columns)),
            "crs": str(gdf.crs) if gdf.crs else None,
            "bounds": [float(x) for x in gdf.total_bounds] if len(gdf) else None,
            "geometry_type_counts": {str(k): int(v) for k, v in gdf.geom_type.value_counts(dropna=False).to_dict().items()},
        }
    )

    if gdf.crs is None:
        findings.append(Finding("fail", "crs", str(path), "Vector dataset has no CRS.", {}, "Assign or recover CRS before joins, overlays, or distance/area calculations."))
    elif expected_crs and expected_crs.lower() not in str(gdf.crs).lower():
        findings.append(Finding("warn", "crs", str(path), "Vector CRS differs from expected CRS.", {"observed": str(gdf.crs), "expected": expected_crs}, "Reproject derived copy or update expected CRS if intentional."))

    if len(gdf) == 0:
        findings.append(Finding("fail", "feature_count", str(path), "Vector dataset has zero features.", {}, "Confirm source export and filters."))
        return meta, findings, skipped

    if meta["bounds"] and not finite_bounds(meta["bounds"]):
        findings.append(Finding("fail", "bounds", str(path), "Vector bounds contain non-finite values.", {"bounds": meta["bounds"]}, "Inspect invalid coordinates and repair upstream."))

    empty_count = int(gdf.geometry.is_empty.fillna(True).sum())
    null_geom_count = int(gdf.geometry.isna().sum())
    invalid_count = int((~gdf.geometry.is_valid.fillna(False)).sum())
    if empty_count or null_geom_count:
        findings.append(Finding("fail", "geometry", str(path), "Vector contains empty or null geometries.", {"empty": empty_count, "null": null_geom_count}, "Filter or repair derived copy before spatial analysis."))
    if invalid_count:
        findings.append(Finding("warn", "topology", str(path), "Vector contains invalid geometries.", {"invalid": invalid_count}, "Investigate invalidity reasons and repair only in a derived output."))

    duplicate_geom_count = int(gdf.geometry.astype(str).duplicated().sum())
    if duplicate_geom_count:
        findings.append(Finding("warn", "duplicates", str(path), "Vector contains duplicate geometry WKT strings.", {"duplicates": duplicate_geom_count}, "Check whether duplicates are expected or duplicate buildings/parcels."))

    numeric_null_rates = {}
    for col in gdf.columns:
        if col == gdf.geometry.name:
            continue
        null_rate = float(gdf[col].isna().mean()) if len(gdf) else 0.0
        if null_rate > 0.5:
            numeric_null_rates[col] = round(null_rate, 3)
    if numeric_null_rates:
        findings.append(Finding("warn", "attribute_nulls", str(path), "Columns have high null rates.", numeric_null_rates, "Confirm schema expectations before feature engineering or joins."))

    if baseline:
        expected_cols = set(baseline.get("columns", []))
        if expected_cols:
            observed = set(map(str, gdf.columns))
            missing = sorted(expected_cols - observed)
            extra = sorted(observed - expected_cols)
            if missing or extra:
                findings.append(Finding("warn", "schema_drift", str(path), "Attribute schema differs from baseline.", {"missing": missing, "extra": extra}, "Update ingestion mapping or baseline schema intentionally."))

    return meta, findings, skipped


def audit_raster(path: Path, expected_crs: str | None) -> tuple[dict[str, Any], list[Finding], list[str]]:
    rasterio = import_optional("rasterio")
    findings: list[Finding] = []
    skipped: list[str] = []
    meta: dict[str, Any] = {"path": str(path), "kind": "raster", "format": path.suffix.lower()}

    if rasterio is None:
        skipped.append(f"raster:{path}: rasterio unavailable")
        return meta, findings, skipped

    try:
        with rasterio.open(path) as src:
            crs = str(src.crs) if src.crs else None
            meta.update(
                {
                    "width": src.width,
                    "height": src.height,
                    "count": src.count,
                    "crs": crs,
                    "bounds": [float(src.bounds.left), float(src.bounds.bottom), float(src.bounds.right), float(src.bounds.top)],
                    "resolution": [float(abs(src.transform.a)), float(abs(src.transform.e))],
                    "nodata": src.nodata,
                }
            )
    except Exception as exc:
        findings.append(Finding("fail", "read_raster", str(path), "Could not read raster dataset.", {"error": str(exc)}, "Verify raster path, driver support, and file integrity."))
        return meta, findings, skipped

    if meta.get("crs") is None:
        findings.append(Finding("fail", "crs", str(path), "Raster dataset has no CRS.", {}, "Assign or recover CRS before sampling or alignment checks."))
    elif expected_crs and expected_crs.lower() not in str(meta["crs"]).lower():
        findings.append(Finding("warn", "crs", str(path), "Raster CRS differs from expected CRS.", {"observed": meta["crs"], "expected": expected_crs}, "Warp a derived copy or update expected CRS if intentional."))

    if meta.get("width", 0) <= 0 or meta.get("height", 0) <= 0:
        findings.append(Finding("fail", "raster_dimensions", str(path), "Raster has invalid dimensions.", {"width": meta.get("width"), "height": meta.get("height")}, "Regenerate raster export."))
    if meta.get("nodata") is None:
        findings.append(Finding("info", "nodata", str(path), "Raster does not declare a nodata value.", {}, "Confirm whether all pixels are valid before zonal statistics."))

    return meta, findings, skipped


def overlap_ratio(a: list[float], b: list[float]) -> float:
    left = max(a[0], b[0])
    bottom = max(a[1], b[1])
    right = min(a[2], b[2])
    top = min(a[3], b[3])
    if right <= left or top <= bottom:
        return 0.0
    inter = (right - left) * (top - bottom)
    area_a = max((a[2] - a[0]) * (a[3] - a[1]), 0.0)
    return inter / area_a if area_a else 0.0


def geometry_overlap_ratio(vector: dict[str, Any], raster: dict[str, Any]) -> tuple[float | None, str | None]:
    gpd = import_optional("geopandas")
    if gpd is None:
        return None, "geopandas unavailable"

    try:
        from shapely.geometry import box

        gdf = gpd.read_file(vector["path"])
        gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty]
        if len(gdf) == 0:
            return None, "vector has no non-empty geometries"

        if vector.get("crs") and raster.get("crs") and vector.get("crs") != raster.get("crs"):
            gdf = gdf.to_crs(raster["crs"])

        raster_box = box(*raster["bounds"])
        total_area = float(gdf.geometry.area.sum())
        if total_area <= 0:
            return None, "vector geometry area is zero"

        overlap_area = float(gdf.geometry.intersection(raster_box).area.sum())
    except Exception as exc:  # pragma: no cover - depends on local GIS drivers
        return None, str(exc)

    return max(min(overlap_area / total_area, 1.0), 0.0), None


def transform_bounds(
    bounds: list[float],
    source_crs: str | None,
    target_crs: str | None,
) -> tuple[list[float] | None, str | None]:
    if not source_crs or not target_crs or source_crs == target_crs:
        return bounds, None

    pyproj = import_optional("pyproj")
    if pyproj is None:
        return None, "pyproj unavailable"

    try:
        transformer = pyproj.Transformer.from_crs(source_crs, target_crs, always_xy=True)
        left, bottom, right, top = bounds
        xs = []
        ys = []
        steps = 16
        for idx in range(steps + 1):
            t = idx / steps
            x_bottom = left + (right - left) * t
            x_top = x_bottom
            y_left = bottom + (top - bottom) * t
            y_right = y_left
            points = [
                transformer.transform(x_bottom, bottom),
                transformer.transform(x_top, top),
                transformer.transform(left, y_left),
                transformer.transform(right, y_right),
            ]
            for x, y in points:
                xs.append(float(x))
                ys.append(float(y))
        transformed = [min(xs), min(ys), max(xs), max(ys)]
    except Exception as exc:  # pragma: no cover - depends on pyproj internals
        return None, str(exc)

    if not finite_bounds(transformed):
        return None, "transformed bounds contain non-finite values"
    return transformed, None


def alignment_findings(datasets: list[dict[str, Any]]) -> list[Finding]:
    findings: list[Finding] = []
    vectors = [d for d in datasets if d.get("kind") == "vector" and d.get("bounds")]
    rasters = [d for d in datasets if d.get("kind") == "raster" and d.get("bounds")]
    for vector in vectors:
        for raster in rasters:
            if vector.get("crs") and raster.get("crs") and vector.get("crs") != raster.get("crs"):
                findings.append(Finding("info", "raster_vector_crs", vector["path"], "Vector CRS differs from raster CRS; audit will reproject before checking coverage.", {"vector_crs": vector.get("crs"), "raster": raster["path"], "raster_crs": raster.get("crs")}, "Ensure downstream raster sampling also transforms coordinates before sampling."))
            vector_bounds, transform_error = transform_bounds(vector["bounds"], vector.get("crs"), raster.get("crs"))
            if transform_error:
                findings.append(Finding("fail", "raster_vector_alignment", vector["path"], "Could not transform vector bounds into raster CRS.", {"raster": raster["path"], "vector_crs": vector.get("crs"), "raster_crs": raster.get("crs"), "error": transform_error}, "Install pyproj and verify CRS definitions before checking raster coverage."))
                continue
            if vector_bounds is None:
                continue
            ratio, ratio_error = geometry_overlap_ratio(vector, raster)
            method = "geometry_area"
            if ratio is None:
                ratio = overlap_ratio(vector_bounds, raster["bounds"])
                method = "bounds_extent"
                if ratio_error:
                    findings.append(Finding("warn", "raster_vector_alignment_method", vector["path"], "Could not compute geometry overlap; falling back to bounds overlap.", {"raster": raster["path"], "error": ratio_error}, "Install GeoPandas/Shapely support or verify vector readability for geometry-aware coverage checks."))
            if ratio < 0.95:
                findings.append(Finding("warn" if ratio else "fail", "raster_vector_alignment", vector["path"], "Vector geometry is not fully covered by raster extent.", {"raster": raster["path"], "vector_overlap_ratio": round(ratio, 4), "overlap_method": method, "comparison_crs": raster.get("crs")}, "Check CRS, raster tile coverage, and crop bounds."))
    return findings


def load_baseline(path: str | None) -> dict[str, Any] | None:
    if not path:
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def write_markdown(report: dict[str, Any], output: Path) -> None:
    lines = [
        "# Cross-Check Audit Report",
        "",
        f"Status: {report['status']}",
        "",
        "## Summary",
        "",
        report["summary"],
        "",
        "## Datasets",
        "",
    ]
    for ds in report["datasets"]:
        lines.append(f"- `{ds['path']}` ({ds.get('kind')}, CRS={ds.get('crs')})")
    lines.extend(["", "## Findings", ""])
    if report["findings"]:
        for f in report["findings"]:
            lines.append(f"- **{f['severity']}** `{f['check']}` `{f['dataset']}`: {f['message']} Recommendation: {f['recommendation']}")
    else:
        lines.append("- No findings.")
    lines.extend(["", "## Checks Skipped", ""])
    if report["checks_skipped"]:
        lines.extend(f"- {item}" for item in report["checks_skipped"])
    else:
        lines.append("- None")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, help="Dataset file or directory to audit.")
    parser.add_argument("--output", required=True, help="Markdown report path.")
    parser.add_argument("--json-output", required=True, help="JSON report path.")
    parser.add_argument("--baseline-schema")
    parser.add_argument("--expected-crs")
    parser.add_argument("--raster", action="append", default=[])
    parser.add_argument("--vector", action="append", default=[])
    args = parser.parse_args(argv)

    baseline = load_baseline(args.baseline_schema)
    paths = discover_inputs(Path(args.input))
    paths.extend(Path(p) for p in args.raster)
    paths.extend(Path(p) for p in args.vector)
    paths = sorted(set(paths))

    datasets: list[dict[str, Any]] = []
    findings: list[Finding] = []
    skipped: list[str] = []

    if not paths:
        findings.append(Finding("fail", "inventory", args.input, "No geospatial datasets found.", {}, "Check input path or supported extensions."))

    for path in paths:
        suffix = path.suffix.lower()
        if suffix in VECTOR_EXTS or (suffix in JSON_EXTS and looks_like_geojson(path)):
            meta, f, s = audit_vector(path, args.expected_crs, baseline)
        elif suffix in RASTER_EXTS:
            meta, f, s = audit_raster(path, args.expected_crs)
        else:
            continue
        datasets.append(meta)
        findings.extend(f)
        skipped.extend(s)

    findings.extend(alignment_findings(datasets))
    findings = sorted(findings, key=lambda f: (severity_rank(f.severity), f.check, f.dataset))
    status = status_from_findings(findings, skipped)
    summary = f"Inspected {len(datasets)} dataset(s); found {len(findings)} issue(s); skipped {len(skipped)} check(s)."
    report = {
        "status": status,
        "summary": summary,
        "datasets": datasets,
        "findings": [asdict(f) for f in findings],
        "checks_run": ["inventory", "crs", "geometry", "topology", "attribute_schema", "raster_metadata", "raster_vector_alignment"],
        "checks_skipped": skipped,
        "artifacts": {"markdown": args.output, "json": args.json_output},
    }

    json_path = Path(args.json_output)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown(report, Path(args.output))
    print(json.dumps({"status": status, "markdown": args.output, "json": args.json_output}, indent=2))
    return 1 if status == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
