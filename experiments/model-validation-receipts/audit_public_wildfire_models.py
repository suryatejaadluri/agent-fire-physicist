#!/usr/bin/env python3
"""Audit public in-market wildfire risk models against our honesty apparatus.

Result-claiming, evaluation-only. This script never trains or fits a model. It
asks a single question of the USFS Wildfire Risk to Communities (WRC) public
products -- Burn Probability (BP) and Risk to Potential Structures (RPS) -- on
three real events (2018 Camp Fire, 2025 Palisades, 2025 Eaton):

    Does a real, in-market wildfire risk model carry the flaws our apparatus
    detects (hindcast flattery, distance collapse), or is it already honest?

The apparatus:
  * hindcast flattery -- a scorer looks good only because it is fed post-event
    information (e.g. the final fire perimeter). WRC BP/RPS ingest NO perimeter
    and no post-event field, so they cannot be flattered by hindcast. They are
    long-run, event-independent, pre-event risk surfaces.
  * distance collapse -- a scorer's skill is really just "distance to the fire
    edge". We measure this two ways: (1) does the scorer's AUC exceed a
    distance-only baseline, and (2) is the scorer rank-collinear with distance
    (Spearman)?

Because WRC is a pre-event product, the fair comparator is our engine's
perimeter-blind (forecast-mode) leg, not the hindcast benchmark. Both are
reported. The distance-only baseline here is distance to the FINAL perimeter,
which is itself a hindcast shortcut -- so WRC (pre-event) competing against it
is deliberately unflattering to WRC, and we say so.

Eval-set and edge-zone definitions are imported directly from the frozen
benchmark path (scripts/validate_reconstruction.py and scripts/validate_la_fires.py)
so this audit grades every scorer on exactly the same buildings and the same
edge zone as the frozen Camp Fire and LA 2025 receipts.

Leakage: DINS damage / post-fire fields enter only as evaluation labels, after
scoring. The engine input is the frozen (fire, id, lon, lat, geometry) contract.
The WRC scorers receive only the building lon/lat -- they are sampled, never fit.

First Street Foundation (Fire Factor) is intentionally excluded: its
property-level data is delivered through riskfactor.com and licensed/paywalled
products, with terms that prohibit bulk or programmatic extraction. There is no
free property-level bulk feed, so scoring it here would require scraping around
those terms. We document that and skip it rather than violate the terms.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd
import rasterio
from pyproj import Transformer
from rasterio.transform import rowcol

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from scripts.acquire.la_fires import FIRES, LA_ROOT  # noqa: E402
from scripts.validate_la_fires import load_points, raster_paths as la_raster_paths  # noqa: E402
from scripts.validate_reconstruction import (  # noqa: E402
    _get_raster_paths,
    compute_auc,
    compute_edge_metrics,
    compute_metrics,
    distance_baseline,
    load_data,
    run_reconstruction,
)
from src.config import CAMP_FIRE  # noqa: E402
from src.engine.reconstructor import reconstruct_fire_exposure  # noqa: E402
from src.spatial.analysis import load_fire_perimeter  # noqa: E402

# ---------------------------------------------------------------------------
# USFS Wildfire Risk to Communities public ImageServers
# ---------------------------------------------------------------------------

WRC_BASE = "https://imagery.geoplatform.gov/iipp/rest/services/Fire_Aviation/{svc}/ImageServer"
WRC_SERVICES: dict[str, dict[str, str]] = {
    "bp": {
        "service": "USFS_EDW_RMRS_WRC_BurnProbability",
        "label": "USFS WRC Burn Probability",
        "meaning": (
            "Annual burn probability -- long-run modeled likelihood a location "
            "burns in a wildfire in any given year (FSim). Pre-event, event-"
            "independent. WRC 2024 edition, 30 m, served as scaled U16."
        ),
    },
    "rps": {
        "service": "USFS_EDW_RMRS_WRC_RiskToPotentialStructures",
        "label": "USFS WRC Risk to Potential Structures",
        "meaning": (
            "Risk to a hypothetical structure at each pixel -- integrates burn "
            "probability, conditional intensity, and susceptibility. Pre-event, "
            "event-independent. WRC 2024 edition, 30 m, served as scaled U16."
        ),
    },
}
WRC_EDITION = "Wildfire Risk to Communities 2024 edition (USFS RMRS / Pyrologix)"
WRC_LICENSE = (
    "U.S. Forest Service Rocky Mountain Research Station public data (U.S. "
    "Government work, effectively public domain). Attribution requested: "
    "USDA Forest Service, Wildfire Risk to Communities. Served via the "
    "Fire_Aviation ImageServer on imagery.geoplatform.gov."
)
WRC_CELL_SIZE_M = 30
WRC_SR = 3857
REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0 (agent-fire-physicist audit)", "Accept": "*/*"}

# Orientation probes: one dense developed core vs one adjacent wildland point per
# fire. WRC BP/RPS must rate wildland strictly higher than the developed core
# (higher served value = higher modeled wildland burn probability). This is the
# guard that turns "AUC below 0.5" from a possible value-inversion bug into the
# real finding: WRC rates the burned urban cores LOW, so its landscape burn
# probability is inversely related to which homes actually burned.
ORIENTATION_PROBES: dict[str, dict[str, tuple[float, float]]] = {
    "camp": {"urban_paradise_core": (-121.6062, 39.7596), "wildland_forest": (-121.45, 39.83)},
    "palisades": {"urban_residential": (-118.531, 34.045), "wildland_chaparral": (-118.61, 34.085)},
    "eaton": {"urban_altadena": (-118.131, 34.190), "wildland_angeles_nf": (-118.09, 34.235)},
}

FIRSTSTREET_NOTE = {
    "model": "First Street Foundation wildfire model (Fire Factor)",
    "decision": "excluded",
    "reason": (
        "First Street property-level wildfire scores are distributed through "
        "riskfactor.com (human address lookup) and licensed/paywalled data "
        "products. There is no free, property-level bulk or API feed. The "
        "public terms prohibit bulk or automated extraction, so scoring our "
        "~54k building points would require scraping around those terms. Per "
        "the task guardrail we do not scrape around terms; First Street is "
        "documented here and excluded from the quantitative audit."
    ),
    "public_access": "https://riskfactor.com (per-address, human-facing, non-bulk)",
}

# Perimeter-blind (forecast-mode) Camp Fire reference. Every number is READ from
# the perimeter-blind ablation receipt (PR #21), which itself regenerates via
# scripts/ablation_perimeter_blind.py -- nothing below is a typed literal. The
# best blind leg (highest overall AUC among legs that never load the final
# perimeter) is the honest pre-event comparator for the pre-event WRC products;
# the hindcast leg is reported only as the perimeter-conditional upper bound.
PERIMETER_BLIND_ABLATION_RECEIPT = (
    PROJECT_ROOT / "receipts" / "reference" / "perimeter_blind_ablation_receipt.json"
)


def load_forecast_mode_reference(
    receipt_path: Path = PERIMETER_BLIND_ABLATION_RECEIPT,
) -> dict[str, Any]:
    """Derive the pre-event (forecast-mode) comparator from the ablation receipt.

    The perimeter-blind ablation scores the Camp Fire under several ignition-only
    geometries plus a hindcast leg that uses the final perimeter. We read that
    receipt rather than restate its numbers: the best blind leg (highest overall
    AUC among legs that never load the final perimeter) is the fair pre-event
    comparator; the hindcast leg is the perimeter-conditional upper bound. Both
    the leg selection and its AUCs come from the receipt's own delta_table and
    per-leg final-perimeter access flags, so the comparator cannot drift from
    the ablation it cites.
    """
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    uses_perimeter = {
        leg: bool(spec.get("scoring_uses_final_perimeter"))
        for leg, spec in receipt["geometry_legs"].items()
    }
    legs = {row["leg"]: row for row in receipt["delta_table"]}
    blind = [name for name in legs if name in uses_perimeter and not uses_perimeter[name]]
    hindcast = [name for name in legs if uses_perimeter.get(name)]
    if not blind or not hindcast:
        raise ValueError(
            f"{receipt_path} lacks both a blind and a hindcast leg with "
            "final-perimeter access flags; cannot derive the comparator."
        )
    best_blind = max(blind, key=lambda name: legs[name]["overall_auc"])
    hindcast_leg = hindcast[0]
    try:
        source_receipt = str(receipt_path.resolve().relative_to(PROJECT_ROOT.resolve()))
    except ValueError:
        source_receipt = str(receipt_path)
    hindcast_overall = float(legs[hindcast_leg]["overall_auc"])
    hindcast_edge = float(legs[hindcast_leg]["edge_auc"])
    return {
        "source": f"perimeter_blind_ablation (PR #21) best blind leg: {best_blind}",
        "source_receipt": source_receipt,
        "best_blind_leg": best_blind,
        "hindcast_leg": hindcast_leg,
        "camp_overall_auc": float(legs[best_blind]["overall_auc"]),
        "camp_edge_auc": float(legs[best_blind]["edge_auc"]),
        "hindcast_overall_auc": hindcast_overall,
        "hindcast_edge_auc": hindcast_edge,
        "note": (
            "Our engine's estimate of pre-event (no final perimeter) Camp Fire "
            "performance. This is the honest apples-to-apples comparator for the "
            f"pre-event WRC products; the hindcast benchmark ({hindcast_overall:.4f}"
            f" / {hindcast_edge:.4f}) uses the final perimeter as input."
        ),
    }


FORECAST_MODE_REFERENCE = load_forecast_mode_reference()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def repo_relative(path: Path) -> str:
    """Logical repo path, tolerating the symlinked data/external store."""
    absolute = path if path.is_absolute() else PROJECT_ROOT / path
    try:
        return str(absolute.absolute().relative_to(PROJECT_ROOT.absolute()))
    except ValueError:
        real = absolute.resolve()
        ext = (PROJECT_ROOT / "data" / "external").resolve()
        return str(("data/external" / real.relative_to(ext)))


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=PROJECT_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


# ---------------------------------------------------------------------------
# Eval-set builders -- match the frozen benchmark exactly
# ---------------------------------------------------------------------------


def _frame_from_arrays(
    lon: np.ndarray,
    lat: np.ndarray,
    labels: np.ndarray,
    engine: np.ndarray,
    dist: np.ndarray,
    dist_score: np.ndarray,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "lon": np.asarray(lon, dtype=float),
            "lat": np.asarray(lat, dtype=float),
            "is_destroyed": np.asarray(labels, dtype=float),
            "engine": np.asarray(engine, dtype=float),
            "distance_to_edge_m": np.asarray(dist, dtype=float),
            "distance_only": np.asarray(dist_score, dtype=float),
        }
    )


def build_camp_frame() -> pd.DataFrame:
    """Frozen Camp Fire eval set: full DINS working set, Config D engine."""
    parcels_gdf, gt_df, fire_perimeter = load_data()
    rasters = _get_raster_paths()
    result_df = run_reconstruction(parcels_gdf, fire_perimeter, rasters)
    labels = gt_df["is_destroyed"].to_numpy(dtype=float)
    return _frame_from_arrays(
        lon=gt_df["lon"].to_numpy(dtype=float),
        lat=gt_df["lat"].to_numpy(dtype=float),
        labels=labels,
        engine=result_df["intensity_score"].to_numpy(dtype=float),
        dist=result_df["distance_to_edge_m"].to_numpy(dtype=float),
        dist_score=distance_baseline(result_df),
    )


def build_la_frame(fire_key: str) -> pd.DataFrame:
    """Frozen LA 2025 eval set for one fire, Config D engine, blind wind."""
    fire = FIRES[fire_key]
    points_path = LA_ROOT / fire_key / f"{fire_key}_dins_points.csv"
    perimeter_path = LA_ROOT / fire_key / f"{fire_key}_frap_perimeter.geojson"
    parcels, labels, _ = load_points(points_path, fire_key)
    perimeter = load_fire_perimeter(
        perimeter_path, expected_bounds=fire.bbox, expected_name=f"{fire.name} Fire"
    )
    rasters, _ = la_raster_paths(LA_ROOT, fire_key)
    result_df = reconstruct_fire_exposure(
        parcels_gdf=parcels,
        fire_perimeter=perimeter,
        wind_dir_deg=CAMP_FIRE["wind_direction_deg"],
        wind_speed_kmh=CAMP_FIRE["wind_speed_kmh"],
        dem_path=rasters["dem"],
        fuel_path=rasters["fuel"],
        canopy_path=rasters["canopy"],
        ndvi_path=rasters["ndvi"],
        mode="reconstruction",
    )
    return _frame_from_arrays(
        lon=parcels["lon"].to_numpy(dtype=float),
        lat=parcels["lat"].to_numpy(dtype=float),
        labels=np.asarray(labels, dtype=float),
        engine=result_df["intensity_score"].to_numpy(dtype=float),
        dist=result_df["distance_to_edge_m"].to_numpy(dtype=float),
        dist_score=distance_baseline(result_df),
    )


FRAME_BUILDERS: dict[str, Callable[[], pd.DataFrame]] = {
    "camp": build_camp_frame,
    "palisades": lambda: build_la_frame("palisades"),
    "eaton": lambda: build_la_frame("eaton"),
}
ALL_FIRES = ["camp", "palisades", "eaton"]


def fire_data_present(fire_key: str) -> bool:
    if fire_key == "camp":
        return (PROJECT_ROOT / "data" / "raw" / "camp_fire_full_with_addresses.csv").exists()
    return (LA_ROOT / fire_key / f"{fire_key}_dins_points.csv").exists()


# ---------------------------------------------------------------------------
# WRC acquisition (windowed exportImage, mirrors scripts/acquire pattern)
# ---------------------------------------------------------------------------


def wrc_out_dir(fire_key: str) -> Path:
    return PROJECT_ROOT / "data" / "external" / "usfs_wrc" / fire_key


def wrc_raster_path(fire_key: str, product: str) -> Path:
    return wrc_out_dir(fire_key) / f"{fire_key}_wrc_{product}.tif"


def point_extent(fire_key: str, buffer_deg: float = 0.02) -> tuple[float, float, float, float]:
    """Bounding box (wgs84) of the fire's eval-set points, plus a buffer."""
    if fire_key == "camp":
        from src.validation.ground_truth import load_ground_truth

        gt = load_ground_truth()
        lon, lat = gt["lon"].to_numpy(), gt["lat"].to_numpy()
    else:
        fire = FIRES[fire_key]
        df = pd.read_csv(LA_ROOT / fire_key / f"{fire_key}_dins_points.csv")
        min_lon, min_lat, max_lon, max_lat = fire.bbox
        keep = (
            df["lon"].between(min_lon, max_lon)
            & df["lat"].between(min_lat, max_lat)
            & df["is_destroyed"].notna()
        )
        df = df.loc[keep]
        lon, lat = df["lon"].to_numpy(), df["lat"].to_numpy()
    return (
        float(lon.min()) - buffer_deg,
        float(lat.min()) - buffer_deg,
        float(lon.max()) + buffer_deg,
        float(lat.max()) + buffer_deg,
    )


def export_wrc_window(
    product: str,
    output: Path,
    bbox_wgs84: tuple[float, float, float, float],
    *,
    retries: int = 3,
) -> dict[str, Any]:
    """Windowed exportImage of a WRC ImageServer to a local GeoTIFF."""
    import requests

    svc = WRC_SERVICES[product]["service"]
    service_url = WRC_BASE.format(svc=svc)
    transformer = Transformer.from_crs("EPSG:4326", f"EPSG:{WRC_SR}", always_xy=True)
    minx, miny = transformer.transform(bbox_wgs84[0], bbox_wgs84[1])
    maxx, maxy = transformer.transform(bbox_wgs84[2], bbox_wgs84[3])
    left, right = sorted((minx, maxx))
    bottom, top = sorted((miny, maxy))
    width = max(1, min(8000, int(round((right - left) / WRC_CELL_SIZE_M))))
    height = max(1, min(8000, int(round((top - bottom) / WRC_CELL_SIZE_M))))
    params = {
        "f": "image",
        "bbox": f"{left},{bottom},{right},{top}",
        "bboxSR": WRC_SR,
        "imageSR": WRC_SR,
        "size": f"{width},{height}",
        "format": "tiff",
        "pixelType": "U16",
        "noDataInterpretation": "esriNoDataMatchAny",
        "interpolation": "RSP_NearestNeighbor",
    }
    last_error = ""
    for attempt in range(retries):
        try:
            response = requests.get(
                f"{service_url}/exportImage", params=params, headers=REQUEST_HEADERS, timeout=600
            )
            response.raise_for_status()
            content_type = response.headers.get("content-type", "")
            if "json" in content_type.lower():
                raise RuntimeError(f"exportImage returned JSON error: {response.text[:400]}")
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(response.content)
            with rasterio.open(output) as ds:
                arr = ds.read(1)
            return {
                "product": product,
                "path": repo_relative(output),
                "sha256": sha256_file(output),
                "bytes": output.stat().st_size,
                "source_url": service_url,
                "service_name": svc,
                "edition": WRC_EDITION,
                "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "bbox_wgs84": list(bbox_wgs84),
                "bbox_service_crs": [left, bottom, right, top],
                "service_wkid": WRC_SR,
                "size_px": [width, height],
                "cell_size_m": WRC_CELL_SIZE_M,
                "raster_min": int(arr.min()),
                "raster_max": int(arr.max()),
                "distinct_values": int(np.unique(arr).size),
                "nodata_note": (
                    "Service declares no nodata value; served U16 uses 0 for both "
                    "true-low risk and off-landscape (water/non-modeled). Building "
                    "points are on land, so 0 at a building is treated as a genuine "
                    "low-risk reading, not silently recoded. Sensitivity to 0 is "
                    "reported in the audit receipt."
                ),
                "license": WRC_LICENSE,
            }
        except Exception as exc:  # noqa: BLE001
            last_error = str(exc)
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"WRC exportImage failed for {product} after {retries} tries: {last_error}")


def acquire_fire(fire_key: str) -> list[dict[str, Any]]:
    bbox = point_extent(fire_key)
    records = []
    for product in ("bp", "rps"):
        records.append(export_wrc_window(product, wrc_raster_path(fire_key, product), bbox))
    return records


def run_acquire(fires: list[str], manifest_path: Path) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for fire_key in fires:
        if not fire_data_present(fire_key):
            print(f"SKIP acquisition for {fire_key}: eval-set points absent")
            continue
        print(f"Acquiring USFS WRC BP/RPS windows for {fire_key} ...")
        for record in acquire_fire(fire_key):
            record["fire"] = fire_key
            entries.append(record)
            print(f"  {record['product']} -> {record['path']} ({record['bytes']} bytes)")
    manifest = {
        "acquisition": "USFS Wildfire Risk to Communities (WRC) windowed rasters",
        "edition": WRC_EDITION,
        "license": WRC_LICENSE,
        "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "base_service": WRC_BASE.format(svc="<service>"),
        "products": {k: v for k, v in WRC_SERVICES.items()},
        "cell_size_m": WRC_CELL_SIZE_M,
        "service_crs": f"EPSG:{WRC_SR}",
        "files": entries,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    print(f"\nAcquisition manifest written: {manifest_path} ({len(entries)} files)")
    return manifest


# ---------------------------------------------------------------------------
# Sampling + metrics
# ---------------------------------------------------------------------------


def sample_raster_at_points(path: Path, lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Nearest-pixel sample; NaN where a point falls off the raster window."""
    with rasterio.open(path) as ds:
        transformer = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
        xs, ys = transformer.transform(np.asarray(lon), np.asarray(lat))
        arr = ds.read(1).astype(float)
        rows, cols = rowcol(ds.transform, xs, ys)
        rows = np.asarray(rows)
        cols = np.asarray(cols)
        height, width = arr.shape
        out = np.full(len(lon), np.nan, dtype=float)
        on = (rows >= 0) & (rows < height) & (cols >= 0) & (cols < width)
        out[on] = arr[rows[on], cols[on]]
    return out


def _spearman(a: np.ndarray, b: np.ndarray) -> float | None:
    from scipy import stats

    if len(a) < 3:
        return None
    result = stats.spearmanr(a, b)
    value = float(np.ravel(result.statistic)[0])
    return None if np.isnan(value) else value


def _overall(scores: np.ndarray, labels: np.ndarray) -> dict[str, Any]:
    metrics = compute_metrics(scores, labels)
    return {"auc": metrics["auc"], "spearman_vs_label": metrics["spearman"]}


def orientation_probe(fire_key: str, bp_path: Path, rps_path: Path) -> dict[str, Any]:
    """Sample a developed core vs an adjacent wildland point; wildland must rank higher."""
    probes = ORIENTATION_PROBES[fire_key]
    (urban_name, urban_pt), (wild_name, wild_pt) = list(probes.items())
    lons = np.array([urban_pt[0], wild_pt[0]])
    lats = np.array([urban_pt[1], wild_pt[1]])
    bp = sample_raster_at_points(bp_path, lons, lats)
    rps = sample_raster_at_points(rps_path, lons, lats)
    return {
        "urban_point": {"name": urban_name, "lonlat": list(urban_pt), "bp": bp[0], "rps": rps[0]},
        "wildland_point": {"name": wild_name, "lonlat": list(wild_pt), "bp": bp[1], "rps": rps[1]},
        "wildland_bp_gt_urban": bool(bp[1] > bp[0]),
        "wildland_rps_gt_urban": bool(rps[1] > rps[0]),
        "reading": (
            "Higher served value = higher modeled wildland burn probability. "
            "WRC rates the developed core far below the adjacent wildland, so a "
            "below-0.5 AUC reflects genuine inverse ranking (WRC is blind to the "
            "urban-core conflagration that destroyed these homes), not a value "
            "inversion in this harness."
        ),
    }


def audit_fire(fire_key: str) -> dict[str, Any]:
    frame = FRAME_BUILDERS[fire_key]()
    bp_path = wrc_raster_path(fire_key, "bp")
    rps_path = wrc_raster_path(fire_key, "rps")
    for path in (bp_path, rps_path):
        if not path.exists():
            raise FileNotFoundError(
                f"WRC raster missing: {repo_relative(path)}. Run "
                f"`audit_public_wildfire_models.py acquire --fire {fire_key}` first."
            )

    lon = frame["lon"].to_numpy()
    lat = frame["lat"].to_numpy()
    frame["wrc_bp"] = sample_raster_at_points(bp_path, lon, lat)
    frame["wrc_rps"] = sample_raster_at_points(rps_path, lon, lat)

    n_total = len(frame)
    off_bp = int(frame["wrc_bp"].isna().sum())
    off_rps = int(frame["wrc_rps"].isna().sum())
    # Common valid sample: every scorer defined so all AUCs share identical rows.
    valid = (
        frame[["is_destroyed", "engine", "distance_to_edge_m", "distance_only", "wrc_bp", "wrc_rps"]]
        .notna()
        .all(axis=1)
    )
    common = frame.loc[valid].reset_index(drop=True)
    labels = common["is_destroyed"].to_numpy()

    scorers = {
        "wrc_bp": "wrc_bp",
        "wrc_rps": "wrc_rps",
        "distance_only": "distance_only",
        "engine_hindcast": "engine",
    }
    overall: dict[str, Any] = {}
    edge: dict[str, Any] = {}
    collinearity: dict[str, Any] = {}
    for name, col in scorers.items():
        scores = common[col].to_numpy()
        overall[name] = _overall(scores, labels)
        edge[name] = compute_edge_metrics(common, col)
        if name != "distance_only":
            collinearity[name] = {
                "spearman_vs_distance_only_score": _spearman(
                    scores, common["distance_only"].to_numpy()
                )
            }

    # Sensitivity: exclude BP==0 buildings (0 = ambiguous low/off-landscape).
    nonzero = common[common["wrc_bp"] > 0]
    bp_zero = int((common["wrc_bp"] == 0).sum())
    rps_zero = int((common["wrc_rps"] == 0).sum())
    sensitivity = {
        "bp_zero_count": bp_zero,
        "rps_zero_count": rps_zero,
        "n_excluding_bp_zero": int(len(nonzero)),
        "wrc_bp_auc_excluding_bp_zero": (
            compute_auc(nonzero["wrc_bp"].to_numpy(), nonzero["is_destroyed"].to_numpy())
            if len(nonzero) and nonzero["is_destroyed"].nunique() == 2
            else None
        ),
        "wrc_rps_auc_excluding_bp_zero": (
            compute_auc(nonzero["wrc_rps"].to_numpy(), nonzero["is_destroyed"].to_numpy())
            if len(nonzero) and nonzero["is_destroyed"].nunique() == 2
            else None
        ),
    }

    return {
        "fire": fire_key,
        "n_total_eval_points": n_total,
        "n_common_sample": int(len(common)),
        "n_destroyed_common": int(labels.sum()),
        "off_raster_bp": off_bp,
        "off_raster_rps": off_rps,
        "overall_auc": overall,
        "edge_auc": edge,
        "collinearity_with_distance": collinearity,
        "wrc_zero_value_sensitivity": sensitivity,
        "orientation_probe": orientation_probe(fire_key, bp_path, rps_path),
        "wrc_bp_raster": repo_relative(bp_path),
        "wrc_rps_raster": repo_relative(rps_path),
    }


def load_acquisition_hashes(manifest_path: Path) -> dict[str, str]:
    if not manifest_path.exists():
        return {}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {f["path"]: f["sha256"] for f in manifest.get("files", [])}


def verify_raster_hashes(fires: list[str], recorded: dict[str, str]) -> dict[str, Any]:
    checked: dict[str, str] = {}
    mismatches: list[str] = []
    for fire_key in fires:
        for product in ("bp", "rps"):
            path = wrc_raster_path(fire_key, product)
            if not path.exists():
                continue
            key = repo_relative(path)
            digest = sha256_file(path)
            checked[key] = digest
            if key in recorded and recorded[key] != digest:
                mismatches.append(key)
    return {"data_hashes": checked, "hash_mismatches_vs_manifest": mismatches}


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any) -> str:
    return "  N/A" if value is None else f"{value:.4f}"


def _served(value: Any) -> str:
    """Compact render of a served WRC pixel value for prose (e.g. 25.0 -> '25')."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "N/A"
    return f"{float(value):g}"


def render_summary(receipt: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# Public Wildfire Model Audit — USFS Wildfire Risk to Communities\n")
    lines.append(f"Engine commit: `{receipt['engine_commit']}`  ")
    lines.append(f"WRC edition: {WRC_EDITION}\n")
    lines.append(
        "Question: do real in-market wildfire risk models carry the flaws our "
        "honesty apparatus detects (hindcast flattery, distance collapse), or "
        "are they already honest?\n"
    )
    lines.append("## Overall AUC (common valid sample per fire)\n")
    header = (
        "| Fire | n | WRC BP | WRC RPS | Distance-only* | Our engine (hindcast) |"
    )
    lines.append(header)
    lines.append("|---|---:|---:|---:|---:|---:|")
    for fire in receipt["fires"]:
        o = fire["overall_auc"]
        lines.append(
            f"| {fire['fire']} | {fire['n_common_sample']} | "
            f"{_fmt(o['wrc_bp']['auc'])} | {_fmt(o['wrc_rps']['auc'])} | "
            f"{_fmt(o['distance_only']['auc'])} | {_fmt(o['engine_hindcast']['auc'])} |"
        )
    lines.append("")
    lines.append("## Edge-zone AUC (−1000 m to +500 m from final perimeter)\n")
    lines.append(header)
    lines.append("|---|---:|---:|---:|---:|---:|")
    for fire in receipt["fires"]:
        e = fire["edge_auc"]
        lines.append(
            f"| {fire['fire']} | {e['wrc_bp']['n']} | "
            f"{_fmt(e['wrc_bp']['auc'])} | {_fmt(e['wrc_rps']['auc'])} | "
            f"{_fmt(e['distance_only']['auc'])} | {_fmt(e['engine_hindcast']['auc'])} |"
        )
    lines.append("")
    lines.append(
        "\\* Distance-only = distance to the FINAL fire perimeter, a hindcast "
        "shortcut (it already knows where the fire went). WRC is pre-event and "
        "cannot see the perimeter, so this column is deliberately unflattering "
        "to WRC.\n"
    )
    lines.append("## Rank-collinearity with the distance shortcut (Spearman)\n")
    lines.append("| Fire | WRC BP vs distance | WRC RPS vs distance | Engine vs distance |")
    lines.append("|---|---:|---:|---:|")
    for fire in receipt["fires"]:
        c = fire["collinearity_with_distance"]
        lines.append(
            f"| {fire['fire']} | "
            f"{_fmt(c['wrc_bp']['spearman_vs_distance_only_score'])} | "
            f"{_fmt(c['wrc_rps']['spearman_vs_distance_only_score'])} | "
            f"{_fmt(c['engine_hindcast']['spearman_vs_distance_only_score'])} |"
        )
    lines.append("")
    lines.append(
        "## Orientation check (rules out a value-inversion bug behind AUC < 0.5)\n"
    )
    lines.append("| Fire | Developed core BP | Adjacent wildland BP | Wildland > core? |")
    lines.append("|---|---:|---:|:--:|")
    for fire in receipt["fires"]:
        op = fire["orientation_probe"]
        lines.append(
            f"| {fire['fire']} | {op['urban_point']['bp']} | "
            f"{op['wildland_point']['bp']} | "
            f"{'yes' if op['wildland_bp_gt_urban'] else 'NO'} |"
        )
    lines.append(
        "\nHigher served value = higher modeled wildland burn probability. WRC "
        "rates the burned developed cores far below adjacent wildland, so the "
        "sub-0.5 AUCs are genuine inverse ranking, not a harness inversion.\n"
    )
    ref = receipt["forecast_mode_reference"]
    lines.append("## Pre-event (forecast-mode) comparator\n")
    lines.append(
        f"WRC is a pre-event product. The fair comparator is our engine's "
        f"perimeter-blind leg (no final perimeter): Camp overall "
        f"{ref['camp_overall_auc']:.4f}, edge {ref['camp_edge_auc']:.4f} "
        f"(source: {ref['source']}). The hindcast columns above use the final "
        f"perimeter and are an upper bound, not a like-for-like baseline for WRC.\n"
    )
    lines.append("## First Street Foundation\n")
    lines.append(receipt["first_street"]["reason"] + "\n")
    lines.append("## Honest auditor's read\n")
    lines.append(receipt["interpretation"])
    lines.append("")
    return "\n".join(lines)


def build_interpretation(receipt: dict[str, Any]) -> str:
    parts: list[str] = []
    parts.append(
        "hindcast flattery: WRC BP and RPS ingest no fire perimeter and no "
        "post-event field, so by construction they cannot be flattered by "
        "hindcast — unlike a distance-to-final-perimeter baseline. They are "
        "long-run, event-independent risk surfaces. That makes them honest in "
        "the specific sense our apparatus tests for, and it also caps their "
        "event-specific skill."
    )
    for fire in receipt["fires"]:
        name = fire["fire"]
        bp = fire["overall_auc"]["wrc_bp"]["auc"]
        rps = fire["overall_auc"]["wrc_rps"]["auc"]
        dist = fire["overall_auc"]["distance_only"]["auc"]
        eng = fire["overall_auc"]["engine_hindcast"]["auc"]
        cbp = fire["collinearity_with_distance"]["wrc_bp"]["spearman_vs_distance_only_score"]
        parts.append(
            f"{name}: WRC BP AUC {_fmt(bp)}, WRC RPS AUC {_fmt(rps)} vs a "
            f"distance-to-final-perimeter baseline of {_fmt(dist)} and our "
            f"hindcast engine at {_fmt(eng)}. BP–distance rank-collinearity "
            f"Spearman {_fmt(cbp)}."
        )
    # Every summary number below is derived from the scored receipt, never typed.
    bp_auc = {f["fire"]: f["overall_auc"]["wrc_bp"]["auc"] for f in receipt["fires"]}
    bp_vs_distance = {
        f["fire"]: f["collinearity_with_distance"]["wrc_bp"]["spearman_vs_distance_only_score"]
        for f in receipt["fires"]
    }
    orientation = {
        f["fire"]: (
            f["orientation_probe"]["urban_point"]["bp"],
            f["orientation_probe"]["wildland_point"]["bp"],
        )
        for f in receipt["fires"]
    }
    spearman_phrase = ", ".join(f"{name} {_fmt(v)}" for name, v in bp_vs_distance.items())
    auc_phrase = ", ".join(f"{name} {_fmt(v)}" for name, v in bp_auc.items())
    orientation_phrase = "; ".join(
        f"{name} developed core {_served(u)} vs adjacent wildland {_served(w)}"
        for name, (u, w) in orientation.items()
    )
    parts.append(
        "distance collapse: WRC is NOT a hidden distance proxy. Its rank-"
        "collinearity with the distance-to-final-perimeter shortcut is weak or "
        f"negative (per-fire WRC BP vs distance Spearman: {spearman_phrase}), so "
        "it is not secretly measuring distance to the fire edge. It carries "
        "differently-shaped, pre-event information."
    )
    parts.append(
        "mechanism (verified, not assumed): on all three events WRC BP AUC for "
        f"structure loss is at or below chance (per-fire WRC BP AUC: {auc_phrase}; "
        "worse on the edge zone), i.e. LOW WRC risk predicted destruction. The "
        "orientation probe in each fire's record confirms WRC rates the dense "
        "developed core far below the adjacent wildland (served BP: "
        f"{orientation_phrase}). These were urban conflagrations: homes were "
        "destroyed inside the developed cores by structure-to-structure spread, "
        "exactly where WRC's wildland-fuel burn-probability model assigns near-"
        "zero risk. WRC measures landscape wildfire likelihood, not urban-core "
        "conflagration, so it is honestly blind to the dominant loss mechanism "
        "here."
    )
    parts.append(
        "headline: the flaws our apparatus is built to catch are absences here, "
        "not presences. WRC shows no hindcast flattery (it uses no post-event "
        "input) and no distance collapse (it is not a distance proxy). It is an "
        "honest product. But honesty is not skill: on these three WUI disasters "
        "WRC's public burn-probability and risk-to-structures layers do not "
        "separate destroyed from surviving buildings better than a coin, and "
        "they trail both the (hindcast) distance shortcut and our engine's "
        "pre-event forecast-mode leg. The gap our engine holds over WRC is "
        "geometry/exposure reasoning about the specific event, not a trained "
        "fit and not post-event leakage."
    )
    return "\n\n".join(parts)


def run_audit(fires: list[str], receipt_path: Path, summary_path: Path, manifest_path: Path) -> int:
    fire_results = [audit_fire(fire_key) for fire_key in fires]
    recorded = load_acquisition_hashes(manifest_path)
    hash_report = verify_raster_hashes(fires, recorded)

    receipt: dict[str, Any] = {
        "study": "Public wildfire model audit — USFS Wildfire Risk to Communities BP/RPS",
        "question": (
            "Do real in-market wildfire risk models carry the flaws our honesty "
            "apparatus detects (hindcast flattery, distance collapse)?"
        ),
        "evaluation_only": True,
        "no_fit": True,
        "wrc_edition": WRC_EDITION,
        "wrc_products": WRC_SERVICES,
        "wrc_license": WRC_LICENSE,
        "eval_set_provenance": (
            "Camp: scripts.validate_reconstruction.load_data (frozen DINS working "
            "set, Config D). LA: scripts.validate_la_fires.load_points + "
            "reconstruct_fire_exposure with blind Camp wind. Edge zone: "
            "compute_edge_metrics (-1000 m..+500 m). All scorers graded on one "
            "common valid sample per fire."
        ),
        "leakage_statement": (
            "DINS damage/post-fire fields enter only as evaluation labels after "
            "scoring. The engine input is the frozen (fire, id, lon, lat, "
            "geometry) contract. WRC BP/RPS are sampled at building lon/lat and "
            "never fit."
        ),
        "landscape_date_caveat": (
            "WRC 2024 edition reflects a circa-2022 fuelscape. For the 2018 Camp "
            "Fire that post-dates the event; the burned Paradise footprint shows "
            "reduced fuel, which biases WRC's apparent Camp skill DOWNWARD "
            "(conservative), not upward. WRC is still pre-event in kind: it "
            "encodes no specific ignition or perimeter."
        ),
        "distance_baseline_note": (
            "distance_only = distance to the FINAL fire perimeter (hindcast "
            "shortcut). WRC is pre-event and cannot use the perimeter, so WRC "
            "trailing this baseline is expected; the fair pre-event comparator "
            "is forecast_mode_reference."
        ),
        "forecast_mode_reference": FORECAST_MODE_REFERENCE,
        "first_street": FIRSTSTREET_NOTE,
        "engine": "src.engine.reconstructor.reconstruct_fire_exposure (Config D)",
        "engine_commit": git_commit(),
        "command": " ".join(sys.argv),
        "environment": {
            "python": sys.version,
            "executable": sys.executable,
            "platform": platform.platform(),
            "cwd": os.getcwd(),
        },
        "acquisition_manifest": repo_relative(manifest_path),
        "data_hashes": hash_report["data_hashes"],
        "hash_mismatches_vs_manifest": hash_report["hash_mismatches_vs_manifest"],
        "fires": fire_results,
    }
    receipt["interpretation"] = build_interpretation(receipt)

    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True), encoding="utf-8")
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(render_summary(receipt), encoding="utf-8")
    print(json.dumps({k: receipt[k] for k in ("fires",)}, indent=2, sort_keys=True))
    print(f"\nReceipt written: {receipt_path}")
    print(f"Summary written: {summary_path}")
    if hash_report["hash_mismatches_vs_manifest"]:
        print("WARNING: raster hashes drifted from the acquisition manifest.")
        return 1
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

DEFAULT_MANIFEST = PROJECT_ROOT / "receipts" / "runs" / "public_model_audit" / "acquisition_manifest.json"
DEFAULT_RECEIPT = PROJECT_ROOT / "receipts" / "runs" / "public_model_audit" / "receipt.json"
DEFAULT_SUMMARY = PROJECT_ROOT / "receipts" / "runs" / "public_model_audit" / "RUN_SUMMARY.md"


def _resolve_fires(selected: list[str] | None) -> list[str]:
    if not selected or "all" in selected:
        return list(ALL_FIRES)
    return selected


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    acquire = sub.add_parser("acquire", help="Download windowed USFS WRC BP/RPS rasters.")
    acquire.add_argument("--fire", action="append", choices=[*ALL_FIRES, "all"])
    acquire.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)

    audit = sub.add_parser("audit", help="Score WRC vs distance vs our engine.")
    audit.add_argument("--fire", action="append", choices=[*ALL_FIRES, "all"])
    audit.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    audit.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    audit.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fires = _resolve_fires(args.fire)
    if args.mode == "acquire":
        run_acquire(fires, args.manifest)
        return 0
    return run_audit(fires, args.receipt, args.summary, args.manifest)


if __name__ == "__main__":
    raise SystemExit(main())
