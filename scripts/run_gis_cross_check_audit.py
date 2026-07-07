#!/usr/bin/env python3
"""CRS-aware GIS cross-check audit for the locked Camp Fire data layer."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_paths import (  # noqa: E402  (path bootstrap must precede import)
    legacy_relpath,
    resolve_data_path,
    resolve_manifest_path,
)

DINS_SOURCE = resolve_data_path("raw/camp_fire_full_with_addresses.csv")
DEFAULT_JSON_OUTPUT = PROJECT_ROOT / "derived" / "gis_cross_check_audit.json"
POINTS_CRS = "EPSG:4326"
COMMON_BOUNDS_CRS = "EPSG:5070"
ON_RASTER_THRESHOLD = 0.99

FULL_COVERAGE_RASTERS = {
    "data/external/dem/paradise_dem_3dep.tif": "Paradise-area 3DEP DEM",
    "data/external/landfire/fbfm40.tif": "LANDFIRE FBFM40 fuels",
    "data/external/ndvi/camp_fire_ndvi_pre.tif": "pre-fire Sentinel-2 NDVI",
    "data/external/nlcd/tree_canopy_cover.tif": "NLCD tree canopy cover",
}

FLAGSHIP_RASTER_BOUND_LABELS = {
    "data/external/dem/paradise_dem_3dep.tif": "Paradise-area 3DEP DEM",
    "data/external/landfire/fbfm40.tif": "LANDFIRE FBFM40 fuels",
    "data/external/ndvi/camp_fire_ndvi_pre.tif": "pre-fire Sentinel-2 NDVI",
    "data/external/nlcd/tree_canopy_cover.tif": "NLCD tree canopy cover",
}

VECTOR_EXTENT_FILES = {
    "camp_fire_final_perimeter": "data/processed/camp_fire_final.geojson",
    "camp_fire_2018_perimeter": "data/processed/camp_fire_2018_perimeter.geojson",
    "camp_fire_area_buildings": "data/processed/camp_fire_area_buildings.geojson",
    "microsoft_buildings": "data/external/microsoft_buildings/camp_fire_buildings.geojson",
}

FLAGSHIP_BOUNDS_RELATIONSHIPS = {
    ("data/external/dem/paradise_dem_3dep.tif", "camp_fire_final_perimeter"): 0.85,
    ("data/external/dem/paradise_dem_3dep.tif", "camp_fire_area_buildings"): 0.85,
    ("data/external/dem/paradise_dem_3dep.tif", "microsoft_buildings"): 0.95,
    ("data/external/landfire/fbfm40.tif", "camp_fire_final_perimeter"): 0.70,
    ("data/external/landfire/fbfm40.tif", "camp_fire_area_buildings"): 0.70,
    ("data/external/landfire/fbfm40.tif", "microsoft_buildings"): 0.70,
    ("data/external/ndvi/camp_fire_ndvi_pre.tif", "camp_fire_final_perimeter"): 0.95,
    ("data/external/ndvi/camp_fire_ndvi_pre.tif", "camp_fire_area_buildings"): 0.95,
    ("data/external/ndvi/camp_fire_ndvi_pre.tif", "microsoft_buildings"): 0.95,
    ("data/external/nlcd/tree_canopy_cover.tif", "camp_fire_final_perimeter"): 0.70,
    ("data/external/nlcd/tree_canopy_cover.tif", "camp_fire_area_buildings"): 0.70,
    ("data/external/nlcd/tree_canopy_cover.tif", "microsoft_buildings"): 0.70,
}

PARADISE_SPOT = {
    "name": "Paradise Station 1",
    "lon": -121.6219,
    "lat": 39.7596,
    "expected_min_m": 500.0,
    "expected_max_m": 600.0,
    "raster": "data/external/dem/paradise_dem_3dep.tif",
}


@dataclass(frozen=True)
class VectorExtent:
    name: str
    path: str
    crs: str
    bounds: tuple[float, float, float, float]


@dataclass(frozen=True)
class BoundsCheck:
    raster: str
    raster_crs: str | None
    vector: str
    vector_crs: str
    common_crs: str
    raster_bounds_common_crs: tuple[float, float, float, float] | None
    vector_bounds_common_crs: tuple[float, float, float, float] | None
    overlap_area: float
    vector_coverage_rate: float
    expected_relationship: str
    threshold: float | None
    status: str
    message: str


@dataclass(frozen=True)
class SampleCheck:
    raster: str
    label: str
    crs: str | None
    points_total: int
    on_raster_points: int
    outside_raster_points: int
    on_raster_rate: float
    nodata_hits: int
    valid_value_points: int
    valid_value_rate: float
    threshold: float
    enforced: bool
    status: str
    sample_error: str | None


@dataclass(frozen=True)
class SpotCheck:
    raster: str
    name: str
    lon: float
    lat: float
    value_m: float | None
    expected_min_m: float
    expected_max_m: float
    status: str
    message: str


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    rel = candidate.as_posix()
    if rel == "data" or rel.startswith("data/"):
        # Locked data resolves dual-layout (event-pack first, legacy fallback).
        return resolve_data_path(rel)
    return PROJECT_ROOT / candidate


def display_path(path: Path) -> str:
    """Project-relative when possible; absolute otherwise (e.g. DATA_DIR override)."""
    try:
        return str(path.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(path)


def parse_manifest_rasters(path: Path | None = None) -> list[str]:
    """Raster entries of the locked Camp manifest, in legacy-form repo paths.

    Legacy form keeps the audit's scope tables (keyed by pre-migration paths)
    layout-independent; ``repo_path`` resolves each one back to the file's
    actual on-disk location in either layout.
    """
    if path is None:
        path = resolve_manifest_path("camp2018")
    rasters: list[str] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        if not raw_line.strip():
            continue
        _, rel_path = raw_line.split(maxsplit=1)
        if Path(rel_path).suffix.lower() in {".tif", ".tiff"}:
            rasters.append("data/" + legacy_relpath(rel_path))
    return rasters


def iter_positions(coordinates: Any):
    if isinstance(coordinates, (list, tuple)):
        if (
            len(coordinates) >= 2
            and isinstance(coordinates[0], (int, float))
            and isinstance(coordinates[1], (int, float))
        ):
            yield float(coordinates[0]), float(coordinates[1])
        else:
            for item in coordinates:
                yield from iter_positions(item)


def geojson_bounds(path: Path) -> tuple[float, float, float, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    xs: list[float] = []
    ys: list[float] = []

    def add_geometry(geometry: dict[str, Any] | None) -> None:
        if not geometry:
            return
        for x, y in iter_positions(geometry.get("coordinates")):
            xs.append(x)
            ys.append(y)

    if data.get("type") == "FeatureCollection":
        for feature in data.get("features", []):
            add_geometry(feature.get("geometry"))
    elif data.get("type") == "Feature":
        add_geometry(data.get("geometry"))
    else:
        add_geometry(data)

    if not xs or not ys:
        raise ValueError(f"{path} has no GeoJSON coordinates")
    return min(xs), min(ys), max(xs), max(ys)


def load_ground_truth_points(path: Path = DINS_SOURCE) -> list[tuple[float, float]]:
    points: list[tuple[float, float]] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                lon = float(row["Longitude"])
                lat = float(row["Latitude"])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(lon) and math.isfinite(lat):
                points.append((lon, lat))
    return points


def points_bounds(points: list[tuple[float, float]]) -> tuple[float, float, float, float]:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return min(xs), min(ys), max(xs), max(ys)


def load_vector_extents(points: list[tuple[float, float]]) -> list[VectorExtent]:
    extents = [
        VectorExtent(
            name="ground_truth_points",
            path=display_path(DINS_SOURCE),
            crs=POINTS_CRS,
            bounds=points_bounds(points),
        )
    ]
    for name, rel_path in VECTOR_EXTENT_FILES.items():
        path = repo_path(rel_path)
        if path.exists():
            extents.append(
                VectorExtent(name=name, path=rel_path, crs=POINTS_CRS, bounds=geojson_bounds(path))
            )
    return extents


def bbox_area(bounds: tuple[float, float, float, float]) -> float:
    left, bottom, right, top = bounds
    return max(0.0, right - left) * max(0.0, top - bottom)


def bbox_intersection_area(
    first: tuple[float, float, float, float],
    second: tuple[float, float, float, float],
) -> float:
    left = max(first[0], second[0])
    bottom = max(first[1], second[1])
    right = min(first[2], second[2])
    top = min(first[3], second[3])
    return bbox_area((left, bottom, right, top))


def bounds_polygon_in_common_crs(bounds: tuple[float, float, float, float], crs: Any):
    from pyproj import Transformer
    from shapely.geometry import box
    from shapely.ops import transform as transform_geometry

    polygon = box(*bounds)
    if str(crs) == COMMON_BOUNDS_CRS:
        return polygon
    transformer = Transformer.from_crs(crs, COMMON_BOUNDS_CRS, always_xy=True)
    return transform_geometry(transformer.transform, polygon)


def is_nodata_value(value: Any, nodata: float | None) -> bool:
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
    nodata_value = float(nodata)
    if math.isnan(nodata_value):
        return math.isnan(numeric)
    return numeric == nodata_value


def sample_raster_points(
    raster_path: Path,
    points: list[tuple[float, float]],
    *,
    label: str = "",
    points_crs: str = POINTS_CRS,
    threshold: float = ON_RASTER_THRESHOLD,
    enforced: bool = True,
    transform_points: bool = True,
) -> SampleCheck:
    import rasterio
    from rasterio.warp import transform

    with rasterio.open(raster_path) as src:
        raster_crs = src.crs
        if raster_crs is None:
            return SampleCheck(
                raster=str(raster_path),
                label=label,
                crs=None,
                points_total=len(points),
                on_raster_points=0,
                outside_raster_points=len(points),
                on_raster_rate=0.0,
                nodata_hits=0,
                valid_value_points=0,
                valid_value_rate=0.0,
                threshold=threshold,
                enforced=enforced,
                status="FAIL" if enforced else "INFO",
                sample_error="raster has no CRS",
            )

        lon_values = [point[0] for point in points]
        lat_values = [point[1] for point in points]
        if transform_points:
            xs, ys = transform(points_crs, raster_crs, lon_values, lat_values)
        else:
            xs, ys = lon_values, lat_values

        raster_coords = list(zip(xs, ys))
        inside_flags = [
            src.bounds.left <= x <= src.bounds.right and src.bounds.bottom <= y <= src.bounds.top
            for x, y in raster_coords
        ]
        inside_coords = [coord for coord, inside in zip(raster_coords, inside_flags) if inside]

        nodata_hits = 0
        valid_value_points = 0
        sample_error = None
        try:
            for sample in src.sample(inside_coords, masked=True):
                if any(is_nodata_value(value, src.nodata) for value in sample):
                    nodata_hits += 1
                else:
                    valid_value_points += 1
        except Exception as exc:  # pragma: no cover - exercised against some real partial rasters
            sample_error = str(exc)

    points_total = len(points)
    on_raster_points = len(inside_coords) if sample_error is None else 0
    outside_raster_points = points_total - on_raster_points
    on_raster_rate = on_raster_points / points_total if points_total else 0.0
    valid_value_rate = valid_value_points / on_raster_points if on_raster_points else 0.0
    passed = sample_error is None and on_raster_rate >= threshold
    status = "PASS" if passed else ("FAIL" if enforced else "INFO")

    return SampleCheck(
        raster=str(raster_path),
        label=label,
        crs=str(raster_crs),
        points_total=points_total,
        on_raster_points=on_raster_points,
        outside_raster_points=outside_raster_points,
        on_raster_rate=on_raster_rate,
        nodata_hits=nodata_hits,
        valid_value_points=valid_value_points,
        valid_value_rate=valid_value_rate,
        threshold=threshold,
        enforced=enforced,
        status=status,
        sample_error=sample_error,
    )


def run_bounds_checks(
    rasters: list[str],
    vector_extents: list[VectorExtent],
    *,
    relationships: dict[tuple[str, str], float] | None = None,
) -> list[BoundsCheck]:
    import rasterio

    relationship_map = relationships if relationships is not None else FLAGSHIP_BOUNDS_RELATIONSHIPS
    checks: list[BoundsCheck] = []
    for raster_rel in rasters:
        raster_path = repo_path(raster_rel)
        if not raster_path.exists():
            continue
        with rasterio.open(raster_path) as src:
            for vector in vector_extents:
                if src.crs is None:
                    checks.append(
                        BoundsCheck(
                            raster=raster_rel,
                            raster_crs=None,
                            vector=vector.name,
                            vector_crs=vector.crs,
                            common_crs=COMMON_BOUNDS_CRS,
                            raster_bounds_common_crs=None,
                            vector_bounds_common_crs=None,
                            overlap_area=0.0,
                            vector_coverage_rate=0.0,
                            expected_relationship="raster must declare a CRS",
                            threshold=1.0,
                            status="FAIL",
                            message="raster has no CRS",
                        )
                    )
                    continue
                raster_polygon = bounds_polygon_in_common_crs(tuple(src.bounds), src.crs)
                vector_polygon = bounds_polygon_in_common_crs(vector.bounds, vector.crs)
                overlap = raster_polygon.intersection(vector_polygon).area
                area = vector_polygon.area
                coverage = overlap / area if area else 0.0
                threshold = relationship_map.get((raster_rel, vector.name))
                if threshold is None:
                    status = "INFO"
                    relationship = "no declared expected spatial relationship"
                    message = "bounds compared in common CRS; no pass/fail expectation declared"
                elif coverage >= threshold:
                    status = "PASS"
                    relationship = "expected overlap"
                    message = f"coverage meets declared threshold {threshold:.0%}"
                else:
                    status = "FAIL"
                    relationship = "expected overlap"
                    message = f"coverage below declared threshold {threshold:.0%}"
                checks.append(
                    BoundsCheck(
                        raster=raster_rel,
                        raster_crs=str(src.crs),
                        vector=vector.name,
                        vector_crs=vector.crs,
                        common_crs=COMMON_BOUNDS_CRS,
                        raster_bounds_common_crs=tuple(
                            float(value) for value in raster_polygon.bounds
                        ),
                        vector_bounds_common_crs=tuple(
                            float(value) for value in vector_polygon.bounds
                        ),
                        overlap_area=overlap,
                        vector_coverage_rate=coverage,
                        expected_relationship=relationship,
                        threshold=threshold,
                        status=status,
                        message=message,
                    )
                )
    return checks


def run_sample_checks(points: list[tuple[float, float]]) -> list[SampleCheck]:
    checks: list[SampleCheck] = []
    for raster_rel, label in FULL_COVERAGE_RASTERS.items():
        path = repo_path(raster_rel)
        if not path.exists():
            checks.append(
                SampleCheck(
                    raster=raster_rel,
                    label=label,
                    crs=None,
                    points_total=len(points),
                    on_raster_points=0,
                    outside_raster_points=len(points),
                    on_raster_rate=0.0,
                    nodata_hits=0,
                    valid_value_points=0,
                    valid_value_rate=0.0,
                    threshold=ON_RASTER_THRESHOLD,
                    enforced=True,
                    status="FAIL",
                    sample_error="raster is missing",
                )
            )
            continue
        check = sample_raster_points(
            path,
            points,
            label=label,
            threshold=ON_RASTER_THRESHOLD,
            enforced=True,
        )
        checks.append(
            SampleCheck(
                raster=raster_rel,
                label=check.label,
                crs=check.crs,
                points_total=check.points_total,
                on_raster_points=check.on_raster_points,
                outside_raster_points=check.outside_raster_points,
                on_raster_rate=check.on_raster_rate,
                nodata_hits=check.nodata_hits,
                valid_value_points=check.valid_value_points,
                valid_value_rate=check.valid_value_rate,
                threshold=check.threshold,
                enforced=check.enforced,
                status=check.status,
                sample_error=check.sample_error,
            )
        )
    return checks


def run_paradise_dem_spot_check() -> SpotCheck:
    import rasterio
    from rasterio.warp import transform

    raster_rel = PARADISE_SPOT["raster"]
    path = repo_path(str(raster_rel))
    if not path.exists():
        return SpotCheck(
            raster=str(raster_rel),
            name=str(PARADISE_SPOT["name"]),
            lon=float(PARADISE_SPOT["lon"]),
            lat=float(PARADISE_SPOT["lat"]),
            value_m=None,
            expected_min_m=float(PARADISE_SPOT["expected_min_m"]),
            expected_max_m=float(PARADISE_SPOT["expected_max_m"]),
            status="FAIL",
            message="spot-check raster is missing",
        )

    with rasterio.open(path) as src:
        xs, ys = transform(
            POINTS_CRS,
            src.crs,
            [float(PARADISE_SPOT["lon"])],
            [float(PARADISE_SPOT["lat"])],
        )
        value = list(src.sample([(xs[0], ys[0])], masked=True))[0][0]
    value_m = None if is_nodata_value(value, None) else float(value)
    expected_min = float(PARADISE_SPOT["expected_min_m"])
    expected_max = float(PARADISE_SPOT["expected_max_m"])
    passed = value_m is not None and expected_min <= value_m <= expected_max
    return SpotCheck(
        raster=str(raster_rel),
        name=str(PARADISE_SPOT["name"]),
        lon=float(PARADISE_SPOT["lon"]),
        lat=float(PARADISE_SPOT["lat"]),
        value_m=value_m,
        expected_min_m=expected_min,
        expected_max_m=expected_max,
        status="PASS" if passed else "FAIL",
        message="Paradise DEM elevation is physically plausible" if passed else "unexpected DEM value",
    )


def build_report() -> dict[str, Any]:
    points = load_ground_truth_points()
    vector_extents = load_vector_extents(points)
    manifest_rasters = parse_manifest_rasters()
    rasters = [raster for raster in manifest_rasters if raster in FLAGSHIP_RASTER_BOUND_LABELS]
    bounds_checks = run_bounds_checks(rasters, vector_extents)
    sample_checks = run_sample_checks(points)
    spot_check = run_paradise_dem_spot_check()

    failed_samples = [check for check in sample_checks if check.enforced and check.status != "PASS"]
    failed_bounds = [check for check in bounds_checks if check.status == "FAIL"]
    passed = not failed_bounds and not failed_samples and spot_check.status == "PASS"

    return {
        "audit": "gis_cross_check",
        "method": (
            "CRS-aware bounds checks plus point sampling after reprojecting WGS84 ground-truth "
            "points into each raster CRS."
        ),
        "passed": passed,
        "points": {
            "source": display_path(DINS_SOURCE),
            "crs": POINTS_CRS,
            "count": len(points),
        },
        "thresholds": {"on_raster_rate": ON_RASTER_THRESHOLD},
        "scope": {
            "bounds_rasters": FLAGSHIP_RASTER_BOUND_LABELS,
            "manifest_rasters_not_bound_gated": [
                raster for raster in manifest_rasters if raster not in FLAGSHIP_RASTER_BOUND_LABELS
            ],
            "bounds_common_crs": COMMON_BOUNDS_CRS,
            "bounds_relationships": [
                {"raster": raster, "vector": vector, "threshold": threshold}
                for (raster, vector), threshold in sorted(FLAGSHIP_BOUNDS_RELATIONSHIPS.items())
            ],
        },
        "bounds_checks": [asdict(check) for check in bounds_checks],
        "sample_checks": [asdict(check) for check in sample_checks],
        "spot_checks": [asdict(spot_check)],
    }


def pct(value: float) -> str:
    return f"{value * 100:.3f}%"


def print_table(report: dict[str, Any]) -> None:
    status = "PASS" if report["passed"] else "FAIL"
    print(f"GIS cross-check audit: {status}")
    print(f"method: {report['method']}")
    print(
        "points: "
        f"{report['points']['count']} from {report['points']['source']} "
        f"({report['points']['crs']})"
    )
    print()
    print("CRS-aware bounds checks")
    print("raster | vector | raster CRS | common CRS | vector coverage | threshold | status")
    for check in report["bounds_checks"]:
        threshold = "n/a" if check["threshold"] is None else pct(check["threshold"])
        print(
            f"{check['raster']} | {check['vector']} | {check['raster_crs']} | "
            f"{check['common_crs']} | {pct(check['vector_coverage_rate'])} | "
            f"{threshold} | {check['status']}"
        )
    print()
    print("Sample-based raster alignment checks")
    print("raster | points | on-raster | on-raster rate | nodata hits | valid rate | status")
    for check in report["sample_checks"]:
        print(
            f"{check['raster']} | {check['points_total']} | {check['on_raster_points']} | "
            f"{pct(check['on_raster_rate'])} | {check['nodata_hits']} | "
            f"{pct(check['valid_value_rate'])} | {check['status']}"
        )
    print()
    print("Physical sanity checks")
    print("check | value | expected | status")
    for check in report["spot_checks"]:
        value = "n/a" if check["value_m"] is None else f"{check['value_m']:.1f} m"
        expected = f"{check['expected_min_m']:.0f}-{check['expected_max_m']:.0f} m"
        print(f"{check['name']} DEM elevation | {value} | {expected} | {check['status']}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json-output",
        type=Path,
        default=DEFAULT_JSON_OUTPUT,
        help="Where to write the machine-readable JSON report.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print only the machine-readable JSON report to stdout.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = build_report()

    json_output = repo_path(args.json_output)
    json_output.parent.mkdir(parents=True, exist_ok=True)
    json_output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_table(report)
        print()
        try:
            output_label = json_output.relative_to(PROJECT_ROOT)
        except ValueError:
            output_label = json_output
        print(f"JSON report: {output_label}")

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
