#!/usr/bin/env python3
"""Acquire public LA 2025 Palisades/Eaton validation data.

This script writes only explicit outputs under data/external/la2025/ and never
updates the locked Camp Fire manifest. DINS damage attributes are acquired for
evaluation labels only; scoring inputs are built from point geometry and
pre-fire/public physical rasters.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from scripts.acquire._guard import guard_manifest_locked_output, resolve_repo_path  # noqa: E402


LA_ROOT = REPO_ROOT / "data" / "external" / "la2025"
LA_MANIFEST = REPO_ROOT / "data" / "MANIFEST-la2025.sha256"
FRAP_PERIMETERS = (
    "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
    "California_Historic_Fire_Perimeters/FeatureServer/0"
)
LA_DISSOLVED_PERIMETERS = (
    "https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/"
    "Palisades_and_Eaton_Dissolved_Fire_Perimeters_as_of_20250121/FeatureServer"
)
LANDFIRE_FBFM40 = (
    "https://lfps.usgs.gov/arcgis/rest/services/Landfire_LF2024/"
    "LF2024_FBFM40_CONUS/ImageServer"
)
USGS_3DEP_ELEVATION = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer"
NLCD_TCC = (
    "https://imagery.geoplatform.gov/iipp/rest/services/Vegetation/"
    "USFS_EDW_NLCD_TCC_CONUS/ImageServer"
)


@dataclass(frozen=True)
class FireSpec:
    key: str
    name: str
    dins_url: str
    frap_name: str
    fallback_layer: int
    bbox: tuple[float, float, float, float]


FIRES: dict[str, FireSpec] = {
    "palisades": FireSpec(
        key="palisades",
        name="Palisades",
        dins_url=(
            "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
            "DINS_2025_Palisades_Public_View/FeatureServer/0"
        ),
        frap_name="PALISADES",
        fallback_layer=1,
        bbox=(-118.75, 33.98, -118.40, 34.13),
    ),
    "eaton": FireSpec(
        key="eaton",
        name="Eaton",
        dins_url=(
            "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/"
            "DINS_2025_Eaton_Public_View/FeatureServer/0"
        ),
        frap_name="EATON",
        fallback_layer=0,
        bbox=(-118.23, 34.11, -117.98, 34.25),
    ),
}

POST_FIRE_FIELD_TOKENS = (
    "damage",
    "destroy",
    "inspect",
    "condition",
    "construction",
    "roof",
    "deck",
    "siding",
    "window",
    "contain",
    "severity",
    "burn",
)


def repo_relative(path: Path) -> str:
    """Return the logical repo path, preserving symlinked data roots.

    The review harness can symlink ``data/external/la2025`` to the shared local
    data store. In that case the bytes live outside this worktree, but the
    manifest path is still the logical repo path.
    """

    absolute = path if path.is_absolute() else REPO_ROOT / path
    try:
        return str(absolute.absolute().relative_to(REPO_ROOT.absolute()))
    except ValueError:
        real = absolute.resolve()
        try:
            return str((LA_ROOT / real.relative_to(LA_ROOT.resolve())).relative_to(REPO_ROOT))
        except ValueError:
            raise


def require_la_path(path: Path) -> Path:
    resolved = resolve_repo_path(path)
    try:
        resolved.resolve().relative_to(LA_ROOT.resolve())
    except ValueError as exc:
        raise SystemExit(f"LA output must be under {repo_relative(LA_ROOT)}: {path}") from exc
    guard_manifest_locked_output(resolved, update_manifest=False)
    return resolved


def request_json(url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    import requests

    response = requests.get(url, params=params or {}, timeout=120)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"ArcGIS error from {url}: {data['error']}")
    return data


def query_arcgis_geojson(url: str, params: dict[str, Any]) -> dict[str, Any]:
    import requests

    response = requests.get(f"{url.rstrip('/')}/query", params=params, timeout=180)
    response.raise_for_status()
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"ArcGIS query error from {url}: {data['error']}")
    return data


def layer_info(url: str) -> dict[str, Any]:
    return request_json(url, {"f": "json"})


def query_all_features(url: str, *, where: str, out_fields: str = "*") -> dict[str, Any]:
    info = layer_info(url)
    max_records = int(info.get("maxRecordCount") or 2000)
    object_id_field = info.get("objectIdField") or info.get("objectIdFieldName") or "OBJECTID"
    count_data = query_arcgis_geojson(
        url,
        {
            "f": "json",
            "where": where,
            "returnCountOnly": "true",
        },
    )
    total = int(count_data.get("count") or 0)
    features: list[dict[str, Any]] = []
    for offset in range(0, total, max_records):
        page = query_arcgis_geojson(
            url,
            {
                "f": "geojson",
                "where": where,
                "outFields": out_fields,
                "returnGeometry": "true",
                "outSR": 4326,
                "orderByFields": object_id_field,
                "resultOffset": offset,
                "resultRecordCount": max_records,
            },
        )
        features.extend(page.get("features", []))

    return {
        "type": "FeatureCollection",
        "features": features,
        "metadata": {
            "source_url": url,
            "where": where,
            "retrieved_at": retrieval_timestamp(),
            "reported_count": total,
            "downloaded_count": len(features),
            "fields": [field.get("name") for field in info.get("fields", [])],
        },
    }


def retrieval_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def damage_to_label(value: Any) -> bool | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == "unknown":
        return None
    return "destroyed" in text.lower()


def extract_dins_points(fire: FireSpec, data: dict[str, Any], output: Path) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    min_lon, min_lat, max_lon, max_lat = fire.bbox
    for feature in data.get("features", []):
        props = feature.get("properties") or {}
        geom = feature.get("geometry") or {}
        coords = geom.get("coordinates") or []
        if len(coords) < 2:
            excluded.append({"objectid": props.get("OBJECTID"), "reason": "missing point geometry"})
            continue
        lon, lat = float(coords[0]), float(coords[1])
        if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
            excluded.append(
                {
                    "objectid": props.get("OBJECTID"),
                    "reason": "outside per-fire bbox",
                    "lon": lon,
                    "lat": lat,
                }
            )
            continue
        label = damage_to_label(props.get("DAMAGE"))
        if label is None:
            excluded.append({"objectid": props.get("OBJECTID"), "reason": "missing damage label"})
            continue
        rows.append(
            {
                "fire": fire.key,
                "source_objectid": props.get("OBJECTID"),
                "source_globalid": props.get("GLOBALID"),
                "lon": lon,
                "lat": lat,
                "damage_label": props.get("DAMAGE"),
                "is_destroyed": int(label),
            }
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "fire",
                "source_objectid",
                "source_globalid",
                "lon",
                "lat",
                "damage_label",
                "is_destroyed",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)

    return {
        "fire": fire.key,
        "source": data.get("metadata", {}).get("source_url"),
        "input_features": len(data.get("features", [])),
        "written_points": len(rows),
        "excluded_count": len(excluded),
        "excluded": excluded[:200],
        "bbox_wgs84": list(fire.bbox),
        "leakage_rule": (
            "DINS DAMAGE is retained only as evaluation label damage_label/is_destroyed; "
            "it is not passed to the engine scoring input."
        ),
    }


def acquire_dins(fire: FireSpec, fire_dir: Path) -> dict[str, Any]:
    raw_geojson = fire_dir / f"{fire.key}_dins_raw.geojson"
    points_csv = fire_dir / f"{fire.key}_dins_points.csv"
    data = query_all_features(fire.dins_url, where="1=1")
    write_json(raw_geojson, data)
    point_report = extract_dins_points(fire, data, points_csv)
    return {
        "raw_geojson": repo_relative(raw_geojson),
        "points_csv": repo_relative(points_csv),
        "point_report": point_report,
        "metadata": data.get("metadata", {}),
    }


def acquire_perimeter(fire: FireSpec, fire_dir: Path) -> dict[str, Any]:
    perimeter_path = fire_dir / f"{fire.key}_frap_perimeter.geojson"
    where = f"FIRE_NAME = '{fire.frap_name}' AND YEAR_ = 2025"
    data = query_all_features(FRAP_PERIMETERS, where=where)
    source = "CAL FIRE FRAP California Historic Fire Perimeters"
    fallback = None
    if not data.get("features"):
        fallback_url = f"{LA_DISSOLVED_PERIMETERS}/{fire.fallback_layer}"
        data = query_all_features(fallback_url, where="1=1")
        source = "LA County dissolved NIFC FIRIS derivative"
        fallback = {
            "reason": "FRAP query returned no features",
            "caveat": (
                "LA County metadata notes dissolved FIRIS perimeters and an Eaton "
                "record excluded because destroyed DINS points were buffered."
            ),
        }

    data.setdefault("metadata", {})
    data["metadata"].update(
        {
            "canonical_source": source,
            "fallback": fallback,
            "frap_query": {"url": FRAP_PERIMETERS, "where": where},
        }
    )
    write_json(perimeter_path, data)
    return {
        "perimeter_geojson": repo_relative(perimeter_path),
        "feature_count": len(data.get("features", [])),
        "source": source,
        "fallback": fallback,
    }


def acquire_dem(fire: FireSpec, fire_dir: Path) -> dict[str, Any]:
    output = fire_dir / f"{fire.key}_dem_3dep.tif"
    result = export_image_server(
        USGS_3DEP_ELEVATION,
        output,
        fire.bbox,
        cell_size_m=30,
        pixel_type="F32",
    )
    result["source_family"] = "USGS 3DEP Elevation ImageServer"
    return result


def export_image_server(
    service_url: str,
    output: Path,
    bbox_wgs84: tuple[float, float, float, float],
    *,
    cell_size_m: int = 30,
    pixel_type: str | None = None,
) -> dict[str, Any]:
    import requests
    from pyproj import Transformer

    info = request_json(service_url, {"f": "json"})
    sr = (info.get("extent") or {}).get("spatialReference") or {}
    wkid = sr.get("latestWkid") or sr.get("wkid")
    if not wkid:
        raise RuntimeError(f"Image service lacks spatial reference: {service_url}")

    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{wkid}", always_xy=True)
    minx, miny = transformer.transform(bbox_wgs84[0], bbox_wgs84[1])
    maxx, maxy = transformer.transform(bbox_wgs84[2], bbox_wgs84[3])
    left, right = sorted((minx, maxx))
    bottom, top = sorted((miny, maxy))
    width = max(1, min(8000, int(math.ceil((right - left) / cell_size_m))))
    height = max(1, min(8000, int(math.ceil((top - bottom) / cell_size_m))))
    params: dict[str, Any] = {
        "f": "image",
        "bbox": f"{left},{bottom},{right},{top}",
        "bboxSR": wkid,
        "imageSR": wkid,
        "size": f"{width},{height}",
        "format": "tiff",
        "noDataInterpretation": "esriNoDataMatchAny",
    }
    if pixel_type:
        params["pixelType"] = pixel_type

    response = requests.get(f"{service_url.rstrip('/')}/exportImage", params=params, timeout=600)
    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    if "json" in content_type.lower():
        raise RuntimeError(f"Image export returned JSON error: {response.text[:500]}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(response.content)
    return {
        "path": repo_relative(output),
        "source_url": service_url,
        "service_name": info.get("name"),
        "bbox_wgs84": list(bbox_wgs84),
        "bbox_service_crs": [left, bottom, right, top],
        "service_wkid": wkid,
        "size": [width, height],
        "nodata_note": "Preserve service nodata; do not recode missing coverage to zero.",
    }


def acquire_rasters(fire: FireSpec, fire_dir: Path, *, skip_ndvi: bool) -> dict[str, Any]:
    raster_dir = fire_dir / "rasters"
    results: dict[str, Any] = {}
    errors: dict[str, str] = {}
    def acquire_ndvi() -> dict[str, Any]:
        from scripts.acquire import download_ndvi

        output = raster_dir / f"{fire.key}_ndvi_pre.tif"
        bbox = {
            "min_lon": fire.bbox[0],
            "min_lat": fire.bbox[1],
            "max_lon": fire.bbox[2],
            "max_lat": fire.bbox[3],
        }
        datetime_range = "2024-12-01/2025-01-06"
        ok = download_ndvi.try_planetary_computer(
            output,
            bbox=bbox,
            datetime_range=datetime_range,
        )
        if not ok:
            raise RuntimeError("Planetary Computer returned no usable Sentinel-2 scenes")
        return {
            "path": repo_relative(output),
            "source_url": "https://planetarycomputer.microsoft.com/api/stac/v1",
            "datetime": datetime_range,
            "bbox_wgs84": list(fire.bbox),
            "nodata_note": "NaN nodata preserved; missing coverage is not encoded as valid zero.",
        }

    steps = {
        "dem": lambda: acquire_dem(fire, raster_dir),
        "landfire_fbfm40": lambda: export_image_server(
            LANDFIRE_FBFM40, raster_dir / f"{fire.key}_fbfm40.tif", fire.bbox, pixel_type="S16"
        ),
        "nlcd_tree_canopy": lambda: export_image_server(
            NLCD_TCC, raster_dir / f"{fire.key}_tree_canopy_cover.tif", fire.bbox, pixel_type="U8"
        ),
    }
    if skip_ndvi:
        results["ndvi"] = {
            "status": "skipped_by_operator",
            "source_url": "https://planetarycomputer.microsoft.com/api/stac/v1",
            "manual_step": (
                "Run scripts/acquire/download_ndvi.py with the fire bbox and "
                "--datetime 2024-12-01/2025-01-06, then rerun acquisition/manifest."
            ),
        }
    else:
        steps["ndvi"] = acquire_ndvi
    for name, func in steps.items():
        try:
            results[name] = func()
        except Exception as exc:
            errors[name] = str(exc)
    if errors:
        results["errors"] = errors
    return results


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_manifest(out_dir: Path, manifest: Path) -> list[dict[str, Any]]:
    entries = []
    scan_root = out_dir.resolve() if out_dir.is_symlink() else out_dir
    for path in sorted(scan_root.rglob("*")):
        if path.is_file():
            logical_path = out_dir / path.relative_to(scan_root)
            entries.append({"path": repo_relative(logical_path), "sha256": sha256_file(path)})
    manifest.parent.mkdir(parents=True, exist_ok=True)
    guard_manifest_locked_output(manifest, update_manifest=False)
    manifest.write_text(
        "".join(f"{entry['sha256']}  {entry['path']}\n" for entry in entries),
        encoding="utf-8",
    )
    return entries


def acquire_fire(
    fire: FireSpec,
    out_dir: Path,
    *,
    skip_rasters: bool,
    skip_ndvi: bool,
) -> dict[str, Any]:
    fire_dir = require_la_path(out_dir / fire.key)
    fire_dir.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "fire": fire.key,
        "name": fire.name,
        "bbox_wgs84": list(fire.bbox),
        "retrieved_at": retrieval_timestamp(),
        "dins": acquire_dins(fire, fire_dir),
        "perimeter": acquire_perimeter(fire, fire_dir),
    }
    if skip_rasters:
        report["rasters"] = {"status": "skipped_by_operator"}
    else:
        report["rasters"] = acquire_rasters(fire, fire_dir, skip_ndvi=skip_ndvi)
    write_json(fire_dir / f"{fire.key}_acquisition_report.json", report)
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir",
        required=True,
        type=Path,
        help="Explicit output directory under data/external/la2025/.",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=LA_MANIFEST,
        help="LA manifest path. Defaults to data/MANIFEST-la2025.sha256.",
    )
    parser.add_argument(
        "--fire",
        action="append",
        choices=sorted(FIRES),
        help="Fire to acquire. May be repeated. Defaults to both fires.",
    )
    parser.add_argument(
        "--skip-rasters",
        action="store_true",
        help="Acquire vectors/labels only and document raster manual limitations.",
    )
    parser.add_argument(
        "--skip-ndvi",
        action="store_true",
        help="Skip Sentinel/Planetary Computer NDVI and document the manual retry step.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    out_dir = require_la_path(args.out_dir)
    manifest = resolve_repo_path(args.manifest)
    if manifest != LA_MANIFEST:
        raise SystemExit("LA acquisition writes only data/MANIFEST-la2025.sha256")

    selected = args.fire or sorted(FIRES)
    out_dir.mkdir(parents=True, exist_ok=True)
    reports = [
        acquire_fire(
            FIRES[key],
            out_dir,
            skip_rasters=args.skip_rasters,
            skip_ndvi=args.skip_ndvi,
        )
        for key in selected
    ]
    entries = write_manifest(out_dir, manifest)
    summary = {
        "retrieved_at": retrieval_timestamp(),
        "out_dir": repo_relative(out_dir),
        "manifest": repo_relative(manifest),
        "fires": reports,
        "manifest_entries": len(entries),
    }
    write_json(out_dir / "la2025_acquisition_summary.json", summary)
    entries = write_manifest(out_dir, manifest)
    print(json.dumps({**summary, "manifest_entries": len(entries)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
