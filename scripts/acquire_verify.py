#!/usr/bin/env python3
"""Verify the locked data manifest for the clean rebuild data layer."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_paths import (  # noqa: E402  (path bootstrap must precede import)
    legacy_relpath,
    resolve_data_path,
    resolve_manifest_path,
)

CAMP_FIRE_BOUNDS_WGS84 = {
    "min_lon": -121.95,
    "min_lat": 39.45,
    "max_lon": -121.15,
    "max_lat": 40.05,
}
DINS_SOURCE = resolve_data_path("raw/camp_fire_full_with_addresses.csv")
RASTER_SAMPLE_AUDIT_SCOPE = {
    "data/external/dem/paradise_dem_3dep.tif": "working DEM coverage for Camp Fire buildings",
    "data/external/landfire/fbfm40.tif": "working LANDFIRE fuel coverage",
    "data/external/ndvi/camp_fire_ndvi_pre.tif": "working pre-fire NDVI coverage",
    "data/external/nlcd/tree_canopy_cover.tif": "working NLCD canopy coverage",
}
RASTER_SAMPLE_AUDIT_EXCLUSIONS = {
    "data/external/dem/camp_fire_dem_10m.tif": (
        "secondary DEM acquisition artifact; the working DEM coverage gate uses "
        "data/external/dem/paradise_dem_3dep.tif"
    ),
    "data/external/mtbs/camp_fire_2018_burn_severity.tif": (
        "post-fire MTBS evaluation raster, not a live-fire input coverage layer"
    ),
    "data/external/mtbs/camp_fire_severity.tif": (
        "post-fire MTBS evaluation raster, not a live-fire input coverage layer"
    ),
    "data/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif": (
        "partial NAIP source tile for imagery crops; not a full-coverage flagship raster "
        "and excluded from the point-sampling coverage gate"
    ),
}


@dataclass(frozen=True)
class ManifestEntry:
    sha256: str
    path: str

    @property
    def absolute_path(self) -> Path:
        # Dual-layout: an event-pack entry (data/events/<event>/...) also
        # resolves at its legacy flat location on an unmigrated tree, and vice
        # versa; the hash check still pins the exact bytes either way.
        return resolve_data_path(self.path)

    @property
    def legacy_path(self) -> str:
        """The entry's legacy-form repo path, for layout-independent matching."""
        return "data/" + legacy_relpath(self.path)


def parse_manifest(path: Path) -> list[ManifestEntry]:
    entries: list[ManifestEntry] = []
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            digest, rel_path = line.split(maxsplit=1)
        except ValueError as exc:
            raise ValueError(f"{path}:{line_number}: expected '<sha256>  <path>'") from exc

        if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
            raise ValueError(f"{path}:{line_number}: invalid sha256 digest")
        if rel_path.startswith("/") or ".." in Path(rel_path).parts:
            raise ValueError(f"{path}:{line_number}: manifest path must stay under repo root")
        if not rel_path.startswith("data/"):
            raise ValueError(f"{path}:{line_number}: manifest path must start with data/")
        entries.append(ManifestEntry(sha256=digest, path=rel_path))

    if not entries:
        raise ValueError(f"{path}: manifest has no entries")
    return entries


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_within_bounds(lon: Any, lat: Any, bounds: dict[str, float]) -> bool:
    try:
        lon_value = float(lon)
        lat_value = float(lat)
    except (TypeError, ValueError):
        return False
    return (
        bounds["min_lon"] <= lon_value <= bounds["max_lon"]
        and bounds["min_lat"] <= lat_value <= bounds["max_lat"]
    )


def _display_path(path: Path) -> str:
    """Project-relative when possible; absolute otherwise (e.g. DATA_DIR override)."""
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def audit_dins_ground_truth() -> dict[str, object]:
    if not DINS_SOURCE.exists():
        return {"status": "skipped", "reason": f"{_display_path(DINS_SOURCE)} absent"}

    import pandas as pd

    df = pd.read_csv(DINS_SOURCE)
    incident_col = "* Incident Name"
    county_col = "County"
    unit_col = "* CAL FIRE Unit"
    lat_col = "Latitude"
    lon_col = "Longitude"

    incident_mask = df[incident_col].astype(str).str.strip().eq("Camp")
    county_mask = df[county_col].astype(str).str.strip().eq("Butte")
    unit_mask = df[unit_col].astype(str).str.strip().eq("BTU")
    bounds_mask = df.apply(
        lambda row: is_within_bounds(row[lon_col], row[lat_col], CAMP_FIRE_BOUNDS_WGS84),
        axis=1,
    )
    include_mask = incident_mask & county_mask & unit_mask & bounds_mask
    excluded = df.loc[~include_mask].copy()

    exclusion_rows = []
    for index, row in excluded.iterrows():
        exclusion_rows.append(
            {
                "row_index": int(index),
                "objectid": int(row["OBJECTID"]) if not pd.isna(row.get("OBJECTID")) else None,
                "incident_name": None if pd.isna(row.get(incident_col)) else str(row[incident_col]),
                "county": None if pd.isna(row.get(county_col)) else str(row[county_col]),
                "cal_fire_unit": None if pd.isna(row.get(unit_col)) else str(row[unit_col]),
                "latitude": None if pd.isna(row.get(lat_col)) else float(row[lat_col]),
                "longitude": None if pd.isna(row.get(lon_col)) else float(row[lon_col]),
            }
        )

    incident_counts = {
        str(key): int(value)
        for key, value in df[incident_col].fillna("<null>").value_counts().sort_index().items()
    }
    out_of_bounds_count = int((~bounds_mask).sum())

    return {
        "status": "reported",
        "source": _display_path(DINS_SOURCE),
        "total_rows": int(len(df)),
        "included_rows": int(include_mask.sum()),
        "excluded_rows": int((~include_mask).sum()),
        "out_of_bounds_rows": out_of_bounds_count,
        "incident_name_counts": incident_counts,
        "camp_fire_filter": {
            "incident_name": "Camp",
            "county": "Butte",
            "cal_fire_unit": "BTU",
            "bounds_wgs84": CAMP_FIRE_BOUNDS_WGS84,
        },
        "loader_exclusion_rule_for_r3": (
            "Use only rows where incident name is Camp, county is Butte, CAL FIRE unit is BTU, "
            "and Latitude/Longitude fall within the documented Camp Fire bounds."
        ),
        "loader_exclusions": exclusion_rows,
    }


def raster_entries(entries: list[ManifestEntry]) -> list[ManifestEntry]:
    # Scope keys are legacy-form paths; match on the entry's legacy form so the
    # audit covers the same rasters in both data layouts.
    return [
        entry
        for entry in entries
        if Path(entry.path).suffix.lower() in {".tif", ".tiff"}
        and entry.legacy_path in RASTER_SAMPLE_AUDIT_SCOPE
        and entry.absolute_path.exists()
    ]


def excluded_raster_entries(entries: list[ManifestEntry]) -> list[dict[str, str]]:
    excluded = []
    for entry in entries:
        if Path(entry.path).suffix.lower() not in {".tif", ".tiff"}:
            continue
        reason = RASTER_SAMPLE_AUDIT_EXCLUSIONS.get(entry.legacy_path)
        if reason:
            excluded.append({"path": entry.path, "reason": reason})
    return excluded


def camp_fire_points() -> list[tuple[float, float]]:
    import pandas as pd

    if not DINS_SOURCE.exists():
        return []
    df = pd.read_csv(DINS_SOURCE)
    mask = (
        df["* Incident Name"].astype(str).str.strip().eq("Camp")
        & df["County"].astype(str).str.strip().eq("Butte")
        & df["* CAL FIRE Unit"].astype(str).str.strip().eq("BTU")
    )
    rows = df.loc[mask & df["Latitude"].notna() & df["Longitude"].notna()]
    return [(float(row["Longitude"]), float(row["Latitude"])) for _, row in rows.iterrows()]


def is_nodata_value(value: Any, nodata: float | None) -> bool:
    import math
    import numpy as np

    if np.ma.is_masked(value):
        return True
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return False
    if math.isnan(numeric):
        return True
    if nodata is None:
        return False
    if math.isnan(float(nodata)):
        return math.isnan(numeric)
    return numeric == float(nodata)


def audit_rasters(entries: list[ManifestEntry]) -> list[dict[str, object]]:
    rasters = raster_entries(entries)
    points_wgs84 = camp_fire_points()
    if not rasters:
        return []

    import rasterio
    from rasterio.warp import transform, transform_bounds

    reports = []
    for entry in rasters:
        with rasterio.open(entry.absolute_path) as src:
            crs = src.crs
            if crs:
                bounds_wgs84 = transform_bounds(crs, "EPSG:4326", *src.bounds, densify_pts=21)
            else:
                bounds_wgs84 = tuple(src.bounds)

            overlap_points = [
                (lon, lat)
                for lon, lat in points_wgs84
                if bounds_wgs84[0] <= lon <= bounds_wgs84[2]
                and bounds_wgs84[1] <= lat <= bounds_wgs84[3]
            ]

            sampled = 0
            nodata_hits = 0
            outside_raster_bounds = 0
            sample_error = None
            if points_wgs84 and crs:
                lon_values = [point[0] for point in points_wgs84]
                lat_values = [point[1] for point in points_wgs84]
                xs, ys = transform("EPSG:4326", crs, lon_values, lat_values)
                raster_coords = list(zip(xs, ys))
                inside_flags = [
                    src.bounds.left <= x <= src.bounds.right
                    and src.bounds.bottom <= y <= src.bounds.top
                    for x, y in raster_coords
                ]
                inside_coords = [
                    coord for coord, inside in zip(raster_coords, inside_flags) if inside
                ]
                outside_raster_bounds = len(raster_coords) - len(inside_coords)
                try:
                    for sample in src.sample(inside_coords, masked=True):
                        sampled += 1
                        if any(is_nodata_value(value, src.nodata) for value in sample):
                            nodata_hits += 1
                except Exception as exc:
                    sample_error = str(exc)

            reports.append(
                {
                    "path": entry.path,
                    "crs": str(crs) if crs else None,
                    "nodata": src.nodata,
                    "bounds_native": [float(value) for value in src.bounds],
                    "bounds_wgs84": [float(value) for value in bounds_wgs84],
                    "camp_fire_points_total": len(points_wgs84),
                    "camp_fire_points_in_wgs84_bounds": len(overlap_points),
                    "sampled_points": sampled,
                    "outside_raster_bounds": outside_raster_bounds,
                    "nodata_hits": nodata_hits,
                    "sample_error": sample_error,
                }
            )
    return reports


def audit_data_layer(entries: list[ManifestEntry], *, quick: bool) -> dict[str, object]:
    if quick:
        return {"status": "skipped", "reason": "quick mode checks existence and sizes only"}
    try:
        raster_checks = audit_rasters(entries)
        raster_errors = [
            {"path": str(report["path"]), "sample_error": str(report["sample_error"])}
            for report in raster_checks
            if report.get("sample_error")
        ]
        return {
            "status": "error" if raster_errors else "reported",
            "dins_ground_truth": audit_dins_ground_truth(),
            "raster_sample_scope": RASTER_SAMPLE_AUDIT_SCOPE,
            "excluded_raster_sample_scope": excluded_raster_entries(entries),
            "raster_checks": raster_checks,
            "errors": raster_errors,
        }
    except Exception as exc:
        return {"status": "error", "error": str(exc)}


def verify_entries(entries: list[ManifestEntry], *, quick: bool) -> dict[str, object]:
    checked: list[dict[str, object]] = []
    missing: list[str] = []
    empty: list[str] = []
    mismatched: list[dict[str, str]] = []

    for entry in entries:
        path = entry.absolute_path
        if not path.exists():
            missing.append(entry.path)
            continue
        if not path.is_file():
            mismatched.append(
                {"path": entry.path, "expected": entry.sha256, "actual": "not-a-file"}
            )
            continue

        size = path.stat().st_size
        if size <= 0:
            empty.append(entry.path)

        actual = None
        if not quick:
            actual = sha256_file(path)
            if actual != entry.sha256:
                mismatched.append(
                    {"path": entry.path, "expected": entry.sha256, "actual": actual}
                )

        checked.append(
            {
                "path": entry.path,
                "bytes": size,
                "sha256": actual if actual is not None else entry.sha256,
            }
        )

    audit = audit_data_layer(entries, quick=quick)
    passed = not missing and not empty and not mismatched and audit.get("status") != "error"
    return {
        "mode": "quick" if quick else "full",
        "manifest_entries": len(entries),
        "checked": len(checked),
        "missing": missing,
        "empty": empty,
        "mismatched": mismatched,
        "audit": audit,
        "passed": passed,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--manifest",
        type=Path,
        default=None,
        help=(
            "Path to the sha256 manifest. Defaults to the camp2018 event-pack "
            "manifest (data/events/camp2018/MANIFEST.sha256), falling back to "
            "the legacy data/MANIFEST.sha256 on an unmigrated tree."
        ),
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Check existence and non-empty file sizes only; skip sha256 hashing.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit only the machine-readable JSON report.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.manifest is None:
        args.manifest = resolve_manifest_path("camp2018")
    manifest_path = args.manifest if args.manifest.is_absolute() else PROJECT_ROOT / args.manifest

    try:
        entries = parse_manifest(manifest_path)
        report = {
            "manifest": _display_path(manifest_path),
            **verify_entries(entries, quick=args.quick),
        }
    except Exception as exc:
        report = {
            "manifest": str(args.manifest),
            "mode": "quick" if args.quick else "full",
            "manifest_entries": 0,
            "checked": 0,
            "missing": [],
            "empty": [],
            "mismatched": [{"path": str(args.manifest), "expected": "parseable", "actual": str(exc)}],
            "passed": False,
        }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "PASS" if report["passed"] else "FAIL"
        print(f"data manifest verification: {status} ({report['mode']})")
        print(f"manifest: {report['manifest']}")
        print(f"entries: {report['manifest_entries']}; checked: {report['checked']}")
        if report["missing"]:
            print(f"missing: {len(report['missing'])}")
        if report["empty"]:
            print(f"empty: {len(report['empty'])}")
        if report["mismatched"]:
            print(f"mismatched: {len(report['mismatched'])}")
        print(json.dumps(report, indent=2))

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
