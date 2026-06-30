"""
Data Quality Audit for GeoAI Triage Engine.

Runs BEFORE the reconstruction engine to validate all input data layers.
Checks CRS consistency, spatial extent alignment, APN matching quality,
raster coverage, and ground truth integrity.

Usage:
    python -m scripts.data_quality_audit
"""

import json
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    CAMP_FIRE,
    DAMAGE_LABELS,
    EXTERNAL_DIR,
    PROCESSED_DIR,
    RAW_DIR,
    RESULTS_DIR,
)
from src.validation.parcel_matching import normalize_apn


def audit_crs_consistency(report: dict) -> list[str]:
    """Assert all GeoDataFrames are EPSG:4326 before processing."""
    issues = []
    crs_report = {}

    geojson_files = {
        "fire_perimeter": PROCESSED_DIR / "camp_fire_final.geojson",
        "osm_buildings": PROCESSED_DIR / "camp_fire_area_buildings.geojson",
        "microsoft_buildings": EXTERNAL_DIR / "microsoft_buildings" / "camp_fire_buildings.geojson",
        "parcels": EXTERNAL_DIR / "butte_county_parcels.geojson",
    }

    for name, path in geojson_files.items():
        if not path.exists():
            crs_report[name] = {"status": "MISSING", "path": str(path)}
            continue

        gdf = gpd.read_file(path)
        epsg = gdf.crs.to_epsg() if gdf.crs else None

        if epsg == 4326:
            crs_report[name] = {"status": "OK", "crs": f"EPSG:{epsg}"}
        elif epsg is None:
            crs_report[name] = {"status": "WARNING", "crs": "None (no CRS set)"}
            issues.append(f"CRS: {name} has no CRS set")
        else:
            crs_report[name] = {"status": "FAIL", "crs": f"EPSG:{epsg}"}
            issues.append(f"CRS: {name} is EPSG:{epsg}, expected EPSG:4326")

    # Check projection to EPSG:32610 succeeds
    perimeter_path = geojson_files["fire_perimeter"]
    if perimeter_path.exists():
        try:
            gdf = gpd.read_file(perimeter_path)
            projected = gdf.to_crs("EPSG:32610")
            if projected.crs.to_epsg() != 32610:
                issues.append("CRS: Projection to EPSG:32610 produced unexpected CRS")
                crs_report["projection_32610"] = {"status": "FAIL"}
            else:
                crs_report["projection_32610"] = {"status": "OK"}
        except Exception as e:
            issues.append(f"CRS: Projection to EPSG:32610 failed: {e}")
            crs_report["projection_32610"] = {"status": "FAIL", "error": str(e)}

    report["crs_consistency"] = crs_report
    return issues


def audit_spatial_extent(report: dict) -> list[str]:
    """Validate spatial extent alignment between config bbox and fire perimeter."""
    issues = []
    extent_report = {}

    config_bbox = CAMP_FIRE["bbox"]
    extent_report["config_bbox"] = config_bbox

    perimeter_path = PROCESSED_DIR / "camp_fire_final.geojson"
    if not perimeter_path.exists():
        extent_report["status"] = "SKIPPED"
        extent_report["reason"] = "Fire perimeter file not found"
        report["spatial_extent"] = extent_report
        return issues

    gdf = gpd.read_file(perimeter_path)
    bounds = gdf.total_bounds  # [minx, miny, maxx, maxy] = [min_lon, min_lat, max_lon, max_lat]
    perimeter_extent = {
        "min_lon": float(bounds[0]),
        "min_lat": float(bounds[1]),
        "max_lon": float(bounds[2]),
        "max_lat": float(bounds[3]),
    }
    extent_report["fire_perimeter_extent"] = perimeter_extent

    # Check if config bbox covers fire perimeter
    covers = (
        config_bbox["min_lat"] <= perimeter_extent["min_lat"]
        and config_bbox["max_lat"] >= perimeter_extent["max_lat"]
        and config_bbox["min_lon"] <= perimeter_extent["min_lon"]
        and config_bbox["max_lon"] >= perimeter_extent["max_lon"]
    )
    extent_report["config_covers_perimeter"] = covers

    if not covers:
        gaps = {}
        if config_bbox["min_lat"] > perimeter_extent["min_lat"]:
            gaps["south"] = round(config_bbox["min_lat"] - perimeter_extent["min_lat"], 4)
        if config_bbox["max_lat"] < perimeter_extent["max_lat"]:
            gaps["north"] = round(perimeter_extent["max_lat"] - config_bbox["max_lat"], 4)
        if config_bbox["min_lon"] > perimeter_extent["min_lon"]:
            gaps["west"] = round(config_bbox["min_lon"] - perimeter_extent["min_lon"], 4)
        if config_bbox["max_lon"] < perimeter_extent["max_lon"]:
            gaps["east"] = round(perimeter_extent["max_lon"] - config_bbox["max_lon"], 4)
        extent_report["coverage_gaps"] = gaps
        issues.append(
            f"EXTENT: Config bbox does NOT cover fire perimeter. Gaps: {gaps}"
        )

    # Check DEM covers all GT parcel locations
    dem_path = EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif"
    if dem_path.exists():
        try:
            import rasterio

            with rasterio.open(dem_path) as src:
                dem_bounds = src.bounds
                extent_report["dem_bounds"] = {
                    "min_lon": dem_bounds.left,
                    "min_lat": dem_bounds.bottom,
                    "max_lon": dem_bounds.right,
                    "max_lat": dem_bounds.top,
                }
                dem_covers_perimeter = (
                    dem_bounds.left <= perimeter_extent["min_lon"]
                    and dem_bounds.right >= perimeter_extent["max_lon"]
                    and dem_bounds.bottom <= perimeter_extent["min_lat"]
                    and dem_bounds.top >= perimeter_extent["max_lat"]
                )
                extent_report["dem_covers_perimeter"] = dem_covers_perimeter
                if not dem_covers_perimeter:
                    issues.append("EXTENT: DEM does not cover full fire perimeter")
        except ImportError:
            extent_report["dem_status"] = "SKIPPED (rasterio not installed)"

    report["spatial_extent"] = extent_report
    return issues


def audit_apn_matching(report: dict) -> list[str]:
    """Audit APN matching quality in ground truth data."""
    issues = []
    apn_report = {}

    gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
    if not gt_path.exists():
        apn_report["status"] = "SKIPPED"
        apn_report["reason"] = "Ground truth CSV not found"
        report["apn_matching"] = apn_report
        return issues

    gt_df = pd.read_csv(gt_path)
    total = len(gt_df)
    apn_col = "APN (parcel)"

    if apn_col not in gt_df.columns:
        apn_report["status"] = "FAIL"
        apn_report["reason"] = f"Column '{apn_col}' not found"
        issues.append(f"APN: Column '{apn_col}' not in ground truth")
        report["apn_matching"] = apn_report
        return issues

    # Null APNs
    null_apns = gt_df[apn_col].isna().sum()
    apn_report["total_records"] = total
    apn_report["null_apns"] = int(null_apns)
    apn_report["null_rate"] = round(null_apns / total, 4) if total else 0

    # Check damage labels of null APN records
    if null_apns > 0:
        null_damage = gt_df[gt_df[apn_col].isna()]["* Damage"].value_counts().to_dict()
        apn_report["null_apn_damage_distribution"] = null_damage

    # Normalization: apply normalize_apn and check edge cases
    gt_df["apn_normalized"] = gt_df[apn_col].apply(normalize_apn)

    # Non-000 suffix APNs (won't normalize via the current logic)
    raw_apns = gt_df[apn_col].dropna().astype(str)
    four_part = raw_apns[raw_apns.str.count("-") == 3]
    non_000_suffix = four_part[~four_part.str.endswith("-000")]
    apn_report["non_000_suffix_count"] = int(len(non_000_suffix))
    if len(non_000_suffix) > 0:
        apn_report["non_000_suffix_examples"] = non_000_suffix.head(5).tolist()

    # Duplicate APNs (multi-unit parcels)
    apn_counts = gt_df["apn_normalized"].dropna().value_counts()
    duplicates = apn_counts[apn_counts > 1]
    apn_report["unique_apns"] = int(apn_counts.shape[0])
    apn_report["duplicate_apns"] = int(duplicates.shape[0])
    apn_report["records_with_duplicate_apn"] = int(duplicates.sum())

    # Match rate against parcels
    parcels_path = EXTERNAL_DIR / "butte_county_parcels.geojson"
    if parcels_path.exists():
        parcels = gpd.read_file(parcels_path)
        parcel_apns = set(parcels["PARCEL_APN"].dropna().unique())
        gt_apns = set(gt_df["apn_normalized"].dropna().unique())
        matched = gt_apns & parcel_apns
        apn_report["parcel_match_rate"] = round(len(matched) / len(gt_apns), 4) if gt_apns else 0
        apn_report["matched_to_parcels"] = len(matched)
        apn_report["unmatched_to_parcels"] = len(gt_apns - parcel_apns)

    # Format violations: APNs that don't match expected pattern (XXX-XXX-XXX or XXX-XXX-XXX-XXX)
    valid_pattern = raw_apns.str.match(r"^\d{3}-\d{3}-\d{3}(-\d{3})?$")
    format_violations = int((~valid_pattern).sum())
    apn_report["format_violations"] = format_violations
    if format_violations > 0:
        bad_apns = raw_apns[~valid_pattern].head(5).tolist()
        apn_report["format_violation_examples"] = bad_apns

    if null_apns > 20:
        issues.append(f"APN: {null_apns} null APNs in ground truth")
    if format_violations > 50:
        issues.append(f"APN: {format_violations} format violations")

    report["apn_matching"] = apn_report
    return issues


def audit_raster_coverage(report: dict) -> list[str]:
    """Check raster coverage for parcels/GT locations."""
    issues = []
    raster_report = {}

    gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
    if not gt_path.exists():
        raster_report["status"] = "SKIPPED"
        report["raster_coverage"] = raster_report
        return issues

    gt_df = pd.read_csv(gt_path)
    # Filter to valid lat/lon
    gt_df = gt_df[
        gt_df["Latitude"].notna()
        & gt_df["Longitude"].notna()
        & (gt_df["Latitude"] != 0)
        & (gt_df["Longitude"] != 0)
    ]

    rasters = {
        "dem": EXTERNAL_DIR / "dem" / "paradise_dem_3dep.tif",
        "fbfm40": EXTERNAL_DIR / "landfire" / "fbfm40.tif",
    }

    # Also check for canopy and NDVI if they exist
    for name in ["canopy", "ndvi"]:
        candidate = EXTERNAL_DIR / "landfire" / f"{name}.tif"
        if candidate.exists():
            rasters[name] = candidate

    try:
        import rasterio
    except ImportError:
        raster_report["status"] = "SKIPPED (rasterio not installed)"
        report["raster_coverage"] = raster_report
        return issues

    for name, path in rasters.items():
        if not path.exists():
            raster_report[name] = {"status": "MISSING", "path": str(path)}
            continue

        with rasterio.open(path) as src:
            bounds = src.bounds
            nodata = src.nodata
            raster_info = {
                "shape": list(src.shape),
                "bounds": {
                    "left": bounds.left,
                    "bottom": bounds.bottom,
                    "right": bounds.right,
                    "top": bounds.top,
                },
                "crs": str(src.crs),
                "nodata": nodata,
            }

            # Count parcels outside raster bounds
            from src.data.raster_utils import lonlat_to_raster_xy

            raster_xy = gt_df.apply(
                lambda row: lonlat_to_raster_xy(
                    row["Latitude"], row["Longitude"], src.crs
                ),
                axis=1,
                result_type="expand",
            )
            raster_xy.columns = ["x", "y"]
            outside = gt_df[
                (raster_xy["x"] < bounds.left)
                | (raster_xy["x"] > bounds.right)
                | (raster_xy["y"] < bounds.bottom)
                | (raster_xy["y"] > bounds.top)
            ]
            raster_info["parcels_outside_bounds"] = int(len(outside))
            raster_info["parcels_total"] = int(len(gt_df))

            if len(outside) > 0:
                pct = len(outside) / len(gt_df) * 100
                raster_info["outside_pct"] = round(pct, 2)
                if pct > 10:
                    issues.append(
                        f"RASTER: {name} — {len(outside)} parcels ({pct:.1f}%) outside bounds"
                    )

            # Sample nodata values at GT locations (check a subset)
            sample_size = min(200, len(gt_df))
            sample = gt_df.sample(sample_size, random_state=42)
            fallback_count = 0
            for _, row in sample.iterrows():
                try:
                    x, y = lonlat_to_raster_xy(row["Latitude"], row["Longitude"], src.crs)
                    r, c = rasterio.transform.rowcol(src.transform, x, y)
                    if 0 <= r < src.height and 0 <= c < src.width:
                        val = src.read(1, window=rasterio.windows.Window(c, r, 1, 1))[0, 0]
                        if nodata is not None and val == nodata:
                            fallback_count += 1
                        elif np.isnan(val):
                            fallback_count += 1
                except Exception:
                    fallback_count += 1

            raster_info["sampled_nodata_count"] = fallback_count
            raster_info["sampled_total"] = sample_size
            raster_report[name] = raster_info

    report["raster_coverage"] = raster_report
    return issues


def audit_ground_truth(report: dict) -> list[str]:
    """Validate ground truth data integrity."""
    issues = []
    gt_report = {}

    gt_path = RAW_DIR / "camp_fire_full_with_addresses.csv"
    if not gt_path.exists():
        gt_report["status"] = "SKIPPED"
        gt_report["reason"] = "Ground truth CSV not found"
        report["ground_truth"] = gt_report
        return issues

    gt_df = pd.read_csv(gt_path)
    gt_report["total_records"] = len(gt_df)

    # Check if x/y columns exist (should be dropped — invalid negative values)
    has_x = "x" in gt_df.columns
    has_y = "y" in gt_df.columns
    gt_report["has_xy_columns"] = has_x or has_y
    if has_x or has_y:
        present = [c for c in ["x", "y"] if c in gt_df.columns]
        issues.append(
            f"GT: Columns {present} still present — should be dropped (invalid negative values)"
        )

    # Validate lat/lon ranges
    lat_col = "Latitude"
    lon_col = "Longitude"
    if lat_col in gt_df.columns and lon_col in gt_df.columns:
        valid_lat = gt_df[lat_col].between(39.5, 40.0)
        valid_lon = gt_df[lon_col].between(-122.0, -121.0)
        null_lat = gt_df[lat_col].isna().sum()
        null_lon = gt_df[lon_col].isna().sum()

        gt_report["null_lat"] = int(null_lat)
        gt_report["null_lon"] = int(null_lon)
        gt_report["lat_out_of_range"] = int((~valid_lat & gt_df[lat_col].notna()).sum())
        gt_report["lon_out_of_range"] = int((~valid_lon & gt_df[lon_col].notna()).sum())

        if null_lat > 0 or null_lon > 0:
            issues.append(f"GT: {null_lat} null latitudes, {null_lon} null longitudes")
        if gt_report["lat_out_of_range"] > 0:
            issues.append(f"GT: {gt_report['lat_out_of_range']} records with lat outside [39.5, 40.0]")
        if gt_report["lon_out_of_range"] > 0:
            issues.append(f"GT: {gt_report['lon_out_of_range']} records with lon outside [-122.0, -121.0]")

    # Damage label distribution
    damage_col = "* Damage"
    if damage_col in gt_df.columns:
        damage_dist = gt_df[damage_col].value_counts().to_dict()
        gt_report["damage_distribution"] = damage_dist

        expected_labels = set(DAMAGE_LABELS.keys())
        actual_labels = set(gt_df[damage_col].dropna().unique())
        unexpected = actual_labels - expected_labels
        if unexpected:
            gt_report["unexpected_labels"] = list(unexpected)
            issues.append(f"GT: Unexpected damage labels: {unexpected}")
    else:
        issues.append(f"GT: Damage column '{damage_col}' not found")

    report["ground_truth"] = gt_report
    return issues


def run_audit() -> dict:
    """Run all data quality checks and produce a report."""
    report = {"fire": CAMP_FIRE["name"]}
    all_issues = []
    critical = False

    print("=" * 70)
    print("DATA QUALITY AUDIT — GeoAI Triage Engine")
    print("=" * 70)

    # 1. CRS Consistency
    print("\n[1/5] Checking CRS consistency...")
    issues = audit_crs_consistency(report)
    all_issues.extend(issues)
    for i in issues:
        print(f"  WARNING: {i}")
    if not issues:
        print("  OK")

    # 2. Spatial Extent Alignment
    print("\n[2/5] Checking spatial extent alignment...")
    issues = audit_spatial_extent(report)
    all_issues.extend(issues)
    for i in issues:
        print(f"  WARNING: {i}")
    if not issues:
        print("  OK")

    # 3. APN Matching Quality
    print("\n[3/5] Auditing APN matching quality...")
    issues = audit_apn_matching(report)
    all_issues.extend(issues)
    for i in issues:
        print(f"  WARNING: {i}")
    if not issues:
        print("  OK")

    # 4. Raster Coverage
    print("\n[4/5] Checking raster coverage...")
    issues = audit_raster_coverage(report)
    all_issues.extend(issues)
    for i in issues:
        print(f"  WARNING: {i}")
    if not issues:
        print("  OK")

    # 5. Ground Truth Integrity
    print("\n[5/5] Validating ground truth integrity...")
    issues = audit_ground_truth(report)
    all_issues.extend(issues)
    for i in issues:
        print(f"  WARNING: {i}")
    if not issues:
        print("  OK")

    # Summary
    report["total_issues"] = len(all_issues)
    report["issues"] = all_issues

    # Critical issues that should block processing
    critical_prefixes = ["CRS: ", "GT: Damage column"]
    critical_issues = [i for i in all_issues if any(i.startswith(p) for p in critical_prefixes)]
    report["critical_issues"] = len(critical_issues)
    critical = len(critical_issues) > 0

    print("\n" + "=" * 70)
    print(f"AUDIT COMPLETE: {len(all_issues)} issues found ({len(critical_issues)} critical)")
    print("=" * 70)

    if all_issues:
        print("\nAll issues:")
        for i, issue in enumerate(all_issues, 1):
            prefix = "CRITICAL" if issue in critical_issues else "WARNING"
            print(f"  [{prefix}] {i}. {issue}")

    # Save report
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    report_path = RESULTS_DIR / "data_quality_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2, default=str)
    print(f"\nReport saved to: {report_path}")

    if critical:
        print("\nAUDIT FAILED: Critical issues must be resolved before processing.")
        sys.exit(1)

    return report


if __name__ == "__main__":
    run_audit()
