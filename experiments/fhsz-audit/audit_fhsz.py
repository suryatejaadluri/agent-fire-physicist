#!/usr/bin/env python3
"""W5 receipt #2 — CAL FIRE/OSFM Fire Hazard Severity Zones, dual-edition audit.

Result-claiming, evaluation-only. Pre-registered as PREREG-W5-02 (vault:
prereg-w1-fourth-fire-w5-next-receipt-2026-07-07.md, Part 2) BEFORE any FHSZ
byte was downloaded. This script never trains or fits anything; it samples
California's official Fire Hazard Severity Zone polygons at the three locked
evaluation sets (2018 Camp, 2025 Palisades, 2025 Eaton) and grades two map
editions per fire:

  * Edition A -- the map legally IN FORCE the day before each ignition,
    stitched per building from the State Responsibility Area (SRA) and Local
    Responsibility Area (LRA) maps:
      - Camp (ignition 2018-11-08):      2007 SRA + 2007-2011 recommended
        Very High zones in LRA (covers the Town of Paradise).
      - Palisades/Eaton (2025-01-07):    2024 SRA (effective 2024-04-01) +
        2011 LRA Very High maps -- the updated LA-area LRA maps shipped in the
        phased Feb-Mar 2025 rollout, AFTER both fires.
  * Edition B -- the post-fire 2025 recommended maps (LRA map dated
    2025-03-24, all rollout phases) + the current SRA (2024). Edition B is the
    edition that CAN be hindsight-informed, so the hindsight-uptake probe
    applies to it.

Zone classes are encoded ordinally: unzoned 0, Moderate 1, High 2, Very High 3
(the 2025 LRA "NonWildland" class, served as -3, maps to 0 = not zoned as a
wildland hazard). Measurements per fire x edition, frozen by the prereg:
tie-aware rank AUC with 95% paired-bootstrap CIs (1000 draws, seed 20260707),
overall and on the frozen edge zone; share of destroyed buildings in Very
High; modal-class share (degeneracy); Spearman vs the distance-to-final-
perimeter shortcut. Comparators (WRC BP/RPS, distance-only, the engine's
forecast-mode leg) are READ from the frozen receipts -- never re-run, never
typed as literals.

Leakage: DINS damage fields enter only as evaluation labels, after sampling.
The FHSZ polygon layers receive only each building's lon/lat. Edition A's
pre-ignition vintage is documented per fire in the acquisition manifest.

Eval sets and the edge zone are imported from the frozen benchmark substrate
(src/evaluation frame builders and stats), so this receipt grades FHSZ on
exactly the same buildings as the frozen WRC receipts.

New data lands in staging/ (gitignored), never under data/ locked packs.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

from src.evaluation.fires import ORIENTATION_PROBES  # noqa: E402
from src.evaluation.frames import FRAME_BUILDERS, point_extent  # noqa: E402
from src.evaluation.stats import (  # noqa: E402
    EDGE_MAX_M,
    EDGE_MIN_M,
    _spearman,
    bootstrap_zone,
    fast_auc,
    percentile_ci,
)
from src.receipts import (  # noqa: E402
    command_line,
    environment_fingerprint,
    generated_at,
    git_commit,
    load_receipt,
    sha256_file,
    write_receipt,
)
from src.validation.wrc_rasters import repo_relative  # noqa: E402

# ---------------------------------------------------------------------------
# Pre-registered design constants (PREREG-W5-02 -- do not edit after data)
# ---------------------------------------------------------------------------

PREREG = (
    "PREREG-W5-02, vault prereg-w1-fourth-fire-w5-next-receipt-2026-07-07.md "
    "Part 2 (locked 2026-07-07 before any FHSZ download)"
)
BOOTSTRAP_DRAWS = 1000
BOOTSTRAP_SEED = 20260707
DEGENERACY_THRESHOLD = 0.90  # modal-class share at/above this = degenerate coverage
ALL_FIRES = ["camp", "palisades", "eaton"]

# Ordinal zone encoding fixed by the prereg: unzoned 0, Moderate 1, High 2,
# Very High 3. Served class codes are mapped explicitly per layer below; the
# 2025 LRA edition also serves -3 = "NonWildland", which is "evaluated, not a
# wildland hazard zone" and therefore encodes to 0 (unzoned) -- noted in the
# receipt.
ZONE_ENCODING = {"unzoned": 0, "Moderate": 1, "High": 2, "Very High": 3}
SERVED_CLASS_MAP = {-3: 0, 1: 1, 2: 2, 3: 3}

# ---------------------------------------------------------------------------
# FHSZ layer registry (live public services, verified 2026-07-07)
# ---------------------------------------------------------------------------
# The prereg-named geoportal item 31219c833eb54598ba83d09fa0adb346 returns 404
# (legacy-edition hosting moved after the 2025 rollout -- the risk the prereg
# pre-registered, with "official mirror + fingerprint + provenance note" as
# the accepted fallback). The layers below are the live official services:
# services.gis.ca.gov is the California Department of Technology geoportal
# ArcGIS server; services1.arcgis.com/jUJYIo9tSA7EHvfZ is CAL FIRE's own
# ArcGIS Online organization (the same host the frozen WRC receipts document).

CA_GEOPORTAL = "https://services.gis.ca.gov/arcgis/rest/services/Environment/Fire_Severity_Zones/MapServer"
CALFIRE_AGOL = "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/ArcGIS/rest/services"

FHSZ_LAYERS: dict[str, dict[str, Any]] = {
    "sra2007": {
        "url": f"{CA_GEOPORTAL}/0",
        "class_field": "HAZ_CODE",
        "label": "FHSZ in SRA, adopted 2007 (fhszs06_3 lineage)",
        "vintage": (
            "Adopted by CAL FIRE on 2007-11-07 under PRC 4201-4204; the SRA "
            "map in force from 2008 until the 2024 SRA maps took effect. "
            "Strictly pre-Camp (ignition 2018-11-08)."
        ),
        "role": "Edition A SRA surface for the Camp Fire",
    },
    "lra2011": {
        "url": f"{CA_GEOPORTAL}/1",
        "class_field": "HAZ_CODE",
        "label": "Very High FHSZ in LRA, recommended 2007-2011 (fhszl lineage)",
        "vintage": (
            "The 2007-2011 recommended Very High zones in Local Responsibility "
            "Areas (GC 51175-89); the LRA surface referenced by local "
            "ordinances until the phased 2025 LRA rollout (2025-02-10 .. "
            "2025-03-24). Covers the Town of Paradise (recommended 2008-2011) "
            "and the 2011 City/County of Los Angeles Very High maps. Strictly "
            "pre-Camp and pre-Palisades/Eaton (2025-01-07): the replacement "
            "LA-area maps shipped 2025-02-10 .. 2025-03-24, after the fires."
        ),
        "role": "Edition A LRA surface for all three fires",
    },
    "sra2024": {
        "url": f"{CALFIRE_AGOL}/FHSZSRA_23_3/FeatureServer/0",
        "class_field": "FHSZ",
        "label": "FHSZ in SRA, effective 2024-04-01 (FHSZSRA_23_3)",
        "vintage": (
            "SRA FHSZ adopted by the State Fire Marshal, effective 2024-04-01 "
            "-- in force on 2025-01-06, the day before the Palisades/Eaton "
            "ignitions, and still the current SRA surface."
        ),
        "role": "Edition A SRA surface for Palisades/Eaton; Edition B SRA surface for all fires",
    },
    "lra2025": {
        "url": f"{CALFIRE_AGOL}/FHSALRA25_v1_All/FeatureServer/0",
        "class_field": "FHSZ",
        "label": "FHSZ in LRA, recommended map dated 2025-03-24 (FHSZLRA25_v1_All)",
        "vintage": (
            "The post-fire 2025 recommended LRA maps, phased rollout "
            "2025-02-10 / 02-24 / 03-10 / 03-24; Los Angeles County released "
            "2025-03-24 -- AFTER the 2025-01-07 ignitions. This is the "
            "edition that CAN be hindsight-informed."
        ),
        "role": "Edition B LRA surface for all fires",
    },
    "lra0711_byphase": {
        "url": f"{CALFIRE_AGOL}/FHSZLRA0711_ByPhase/FeatureServer/0",
        "class_field": None,  # FHSZ4 is a text constant 'LRA_VeryHigh'; VH by construction
        "label": "CAL FIRE FHSZLRA0711_ByPhase (2007-11 LRA Very High, by 2025 rollout phase)",
        "vintage": "CAL FIRE's own copy of the 2007-2011 LRA Very High zones, published for the 2025 rollout comparison.",
        "role": "cross-check only: independent copy of the lra2011 surface (never scored)",
    },
}

# In-force documentation (prereg 2.3/2.7: stored in the acquisition manifest
# as the proof of "in force at ignition").
IN_FORCE_DOCUMENTATION = {
    "camp": {
        "ignition": "2018-11-08",
        "edition_a": "2007 SRA map (adopted 2007-11-07) + 2007-2011 recommended Very High zones in LRA (Town of Paradise recommended 2008-2011)",
        "sources": [
            "https://osfm.fire.ca.gov/what-we-do/community-wildfire-preparedness-and-mitigation/fire-hazard-severity-zones",
            "https://osfm.fire.ca.gov/what-we-do/community-wildfire-preparedness-and-mitigation/fire-hazard-severity-zones/fire-hazard-severity-zones-maps",
        ],
    },
    "palisades": {
        "ignition": "2025-01-07",
        "edition_a": "2024 SRA map (effective 2024-04-01) + 2011 LRA Very High maps for the City/County of Los Angeles (2025 LRA maps released 2025-02-10..2025-03-24, after the fire)",
        "sources": [
            "https://osfm.fire.ca.gov/what-we-do/community-wildfire-preparedness-and-mitigation/fire-hazard-severity-zones",
            "https://lcf.ca.gov/cal-fire-releases-2025-local-responsibility-area-fire-hazard-severity-zone-maps-for-los-angeles-county/",
            "https://www.napacounty.gov/3849/2025-Fire-Hazard-Severity-Zone-Maps",
        ],
    },
    "eaton": {
        "ignition": "2025-01-07",
        "edition_a": "2024 SRA map (effective 2024-04-01) + 2011 LRA Very High maps for the City/County of Los Angeles (2025 LRA maps released 2025-02-10..2025-03-24, after the fire)",
        "sources": [
            "https://osfm.fire.ca.gov/what-we-do/community-wildfire-preparedness-and-mitigation/fire-hazard-severity-zones",
            "https://lcf.ca.gov/cal-fire-releases-2025-local-responsibility-area-fire-hazard-severity-zone-maps-for-los-angeles-county/",
        ],
    },
}

# Which layers stitch each edition, per fire (SRA surface first, then LRA;
# a building outside both surfaces is unzoned = 0).
EDITIONS: dict[str, dict[str, dict[str, str]]] = {
    "camp": {
        "a": {"sra": "sra2007", "lra": "lra2011"},
        "b": {"sra": "sra2024", "lra": "lra2025"},
    },
    "palisades": {
        "a": {"sra": "sra2024", "lra": "lra2011"},
        "b": {"sra": "sra2024", "lra": "lra2025"},
    },
    "eaton": {
        "a": {"sra": "sra2024", "lra": "lra2011"},
        "b": {"sra": "sra2024", "lra": "lra2025"},
    },
}

CROSS_CHECK_LAYER = "lra0711_byphase"

# Frozen comparator receipts (read, never re-run).
WRC_ENRICHMENT_RECEIPT = PROJECT_ROOT / "receipts" / "runs" / "wrc_enrichment" / "receipt.json"
FORECAST_REFERENCE_RECEIPT = PROJECT_ROOT / "receipts" / "reference" / "forecast_receipt.json"

DEFAULT_STAGING = PROJECT_ROOT / "staging" / "fhsz"
RUN_DIR = PROJECT_ROOT / "receipts" / "runs" / "fhsz_audit"
DEFAULT_MANIFEST = RUN_DIR / "acquisition_manifest.json"
DEFAULT_RECEIPT = RUN_DIR / "receipt.json"
DEFAULT_SUMMARY = RUN_DIR / "RUN_SUMMARY.md"

REQUEST_HEADERS = {"User-Agent": "Mozilla/5.0 (agent-fire-physicist fhsz audit)", "Accept": "*/*"}


# ---------------------------------------------------------------------------
# Acquisition (windowed, paged GeoJSON pulls; mirrors the WRC receipt pattern)
# ---------------------------------------------------------------------------


def staged_path(staging: Path, fire_key: str, layer_key: str) -> Path:
    return staging / fire_key / f"{fire_key}_{layer_key}.geojson"


def _layer_metadata(base_url: str) -> dict[str, Any]:
    import requests

    response = requests.get(f"{base_url}?f=json", headers=REQUEST_HEADERS, timeout=120)
    response.raise_for_status()
    meta = response.json()
    if "error" in meta:
        raise RuntimeError(f"layer metadata error for {base_url}: {meta['error']}")
    return meta


def download_layer_window(
    layer_key: str,
    fire_key: str,
    bbox_wgs84: tuple[float, float, float, float],
    output: Path,
    *,
    retries: int = 3,
) -> dict[str, Any]:
    """Envelope-windowed, paged GeoJSON pull of one FHSZ polygon layer."""
    import requests

    spec = FHSZ_LAYERS[layer_key]
    base_url = spec["url"]
    meta = _layer_metadata(base_url)
    oid_field = meta.get("objectIdField") or "OBJECTID"
    page_size = min(int(meta.get("maxRecordCount") or 1000), 1000)

    features: list[dict[str, Any]] = []
    seen_oids: set[Any] = set()
    offset = 0
    while True:
        params = {
            "geometry": ",".join(f"{v:.6f}" for v in bbox_wgs84),
            "geometryType": "esriGeometryEnvelope",
            "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "true",
            "outSR": 4326,
            "orderByFields": oid_field,
            "resultOffset": offset,
            "resultRecordCount": page_size,
            "f": "geojson",
        }
        last_error = ""
        for attempt in range(retries):
            try:
                response = requests.get(
                    f"{base_url}/query", params=params, headers=REQUEST_HEADERS, timeout=600
                )
                response.raise_for_status()
                chunk = response.json()
                if "error" in chunk:
                    raise RuntimeError(f"query error: {chunk['error']}")
                break
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                time.sleep(2 * (attempt + 1))
        else:
            raise RuntimeError(
                f"FHSZ query failed for {layer_key}/{fire_key} after {retries} tries: {last_error}"
            )
        page = chunk.get("features", [])
        if not page:
            break
        for feature in page:
            oid = (feature.get("properties") or {}).get(oid_field)
            if oid is None or oid not in seen_oids:
                if oid is not None:
                    seen_oids.add(oid)
                features.append(feature)
        offset += len(page)

    collection = {"type": "FeatureCollection", "features": features}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(collection), encoding="utf-8")

    class_field = spec["class_field"]
    served_classes: dict[str, int] = {}
    if class_field:
        for feature in features:
            value = (feature.get("properties") or {}).get(class_field)
            served_classes[str(value)] = served_classes.get(str(value), 0) + 1
    return {
        "layer": layer_key,
        "fire": fire_key,
        "label": spec["label"],
        "role": spec["role"],
        "vintage": spec["vintage"],
        "source_url": base_url,
        "service_layer_name": meta.get("name"),
        "service_description_head": (meta.get("description") or "")[:300],
        "object_id_field": oid_field,
        "class_field": class_field,
        "served_class_counts": served_classes,
        "bbox_wgs84": list(bbox_wgs84),
        "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "path": repo_relative(output),
        "sha256": sha256_file(output),
        "bytes": output.stat().st_size,
        "feature_count": len(features),
    }


def run_acquire(fires: list[str], staging: Path, manifest_path: Path) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    for fire_key in fires:
        bbox = point_extent(fire_key)
        needed = {
            layer for edition in EDITIONS[fire_key].values() for layer in edition.values()
        }
        needed.add(CROSS_CHECK_LAYER)
        for layer_key in sorted(needed):
            print(f"Acquiring {layer_key} window for {fire_key} ...")
            record = download_layer_window(
                layer_key, fire_key, bbox, staged_path(staging, fire_key, layer_key)
            )
            entries.append(record)
            print(f"  {record['feature_count']} features -> {record['path']} ({record['bytes']} bytes)")
    manifest = {
        "acquisition": "CAL FIRE / OSFM Fire Hazard Severity Zones, dual edition (windowed polygon pulls)",
        "prereg": PREREG,
        "hosting_note": (
            "The prereg-named geoportal item 31219c833eb54598ba83d09fa0adb346 "
            "returns HTTP 404 (legacy hosting moved after the 2025 rollout -- "
            "the pre-registered risk). Live official services used instead: "
            "the California Department of Technology geoportal ArcGIS server "
            "(services.gis.ca.gov, 2007 SRA + 2007-2011 LRA layers) and CAL "
            "FIRE's ArcGIS Online organization (FHSZSRA_23_3, "
            "FHSZLRA25_v1_All, FHSZLRA0711_ByPhase). Logged as a deviation."
        ),
        "in_force_documentation": IN_FORCE_DOCUMENTATION,
        "layers": {key: {k: v for k, v in spec.items()} for key, spec in FHSZ_LAYERS.items()},
        "editions": EDITIONS,
        "retrieved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "license": (
            "California state government public GIS data (CAL FIRE / OSFM / "
            "CA Department of Technology geoportal). Public records; "
            "attribution: CAL FIRE Office of the State Fire Marshal, Fire "
            "Hazard Severity Zones."
        ),
        "files": entries,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    write_receipt(manifest_path, manifest)
    print(f"\nAcquisition manifest written: {manifest_path} ({len(entries)} files)")
    return manifest


# ---------------------------------------------------------------------------
# Sampling: zone class at each locked building point
# ---------------------------------------------------------------------------


def load_zone_layer(path: Path, class_field: str | None) -> tuple[gpd.GeoDataFrame, dict[str, Any]]:
    """Read a staged FHSZ layer + gis-data-redteam facts (CRS, validity, domain)."""
    gdf = gpd.read_file(path)
    redteam: dict[str, Any] = {
        "path": repo_relative(path),
        "crs": str(gdf.crs),
        "n_polygons": int(len(gdf)),
    }
    if gdf.crs is None:
        gdf = gdf.set_crs("EPSG:4326")
        redteam["crs_note"] = "layer had no CRS; GeoJSON spec default EPSG:4326 applied"
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs("EPSG:4326")
        redteam["crs_note"] = "reprojected to EPSG:4326 for point sampling"
    invalid = int((~gdf.geometry.is_valid).sum())
    redteam["invalid_geometries_repaired"] = invalid
    if invalid:
        gdf["geometry"] = gdf.geometry.make_valid()
    if class_field:
        served = pd.to_numeric(gdf[class_field], errors="coerce")
        unmapped = sorted(
            {int(v) for v in served.dropna().unique() if int(v) not in SERVED_CLASS_MAP}
        )
        if unmapped:
            raise ValueError(f"{path}: served class codes outside the fixed map: {unmapped}")
        gdf["_zone_class"] = served.map(SERVED_CLASS_MAP).astype(float)
        redteam["null_class_values"] = int(served.isna().sum())
    else:
        # Cross-check layer: Very High by construction (FHSZ4 = 'LRA_VeryHigh').
        gdf["_zone_class"] = float(ZONE_ENCODING["Very High"])
        redteam["null_class_values"] = 0
    return gdf, redteam


def sample_layer_class(
    points: gpd.GeoDataFrame, layer: gpd.GeoDataFrame
) -> tuple[np.ndarray, int]:
    """Max zone class of the polygons containing each point; NaN if none.

    Returns (classes, n_points_with_multiple_matches). Max is a tie-break for
    boundary slivers only; overlap counts are reported in the receipt.
    """
    joined = gpd.sjoin(
        points[["geometry"]], layer[["_zone_class", "geometry"]], how="left", predicate="within"
    )
    per_point = joined.groupby(level=0)["_zone_class"]
    classes = per_point.max().reindex(points.index).to_numpy(dtype=float)
    multi = int((per_point.count() > 1).sum())
    return classes, multi


def stitch_edition(
    sra_classes: np.ndarray, lra_classes: np.ndarray
) -> tuple[np.ndarray, dict[str, int]]:
    """Per-building in-force surface: SRA class where zoned, else LRA, else 0."""
    stitched = np.where(
        ~np.isnan(sra_classes), sra_classes, np.where(~np.isnan(lra_classes), lra_classes, 0.0)
    )
    coverage = {
        "n_sra_zoned": int((~np.isnan(sra_classes)).sum()),
        "n_lra_zoned": int((~np.isnan(lra_classes)).sum()),
        "n_both_zoned_overlap": int((~np.isnan(sra_classes) & ~np.isnan(lra_classes)).sum()),
        "n_unzoned": int((np.isnan(sra_classes) & np.isnan(lra_classes)).sum()),
    }
    return stitched.astype(float), coverage


# ---------------------------------------------------------------------------
# Frozen comparators (read from committed receipts, never re-run)
# ---------------------------------------------------------------------------


def load_frozen_comparators() -> dict[str, Any]:
    enrichment = load_receipt(WRC_ENRICHMENT_RECEIPT)
    forecast = load_receipt(FORECAST_REFERENCE_RECEIPT)
    per_fire: dict[str, Any] = {}
    for fire in enrichment["fires"]:
        rows: dict[str, Any] = {}
        for zone in ("overall", "edge"):
            scorers = fire["zones"][zone]["scorers"]
            rows[zone] = {
                name: {
                    "auc": scorers[name]["auc"],
                    "auc_ci95": scorers[name]["auc_ci95"],
                }
                for name in ("wrc_bp", "wrc_rps", "distance_only")
                if name in scorers
            }
            if "forecast_composite" in scorers:
                rows[zone]["engine_forecast"] = {
                    "auc": scorers["forecast_composite"]["auc"],
                    "auc_ci95": scorers["forecast_composite"]["auc_ci95"],
                }
        per_fire[fire["fire"]] = rows
    return {
        "source_receipts": {
            "wrc_and_distance": repo_relative(WRC_ENRICHMENT_RECEIPT),
            "engine_forecast_reference": repo_relative(FORECAST_REFERENCE_RECEIPT),
        },
        "engine_forecast_note": (
            "The engine's forecast-mode leg is frozen for the Camp Fire only "
            f"(receipts/reference/forecast_receipt.json headline: overall "
            f"{forecast['expected']['overall_auc']:.4f}, edge "
            f"{forecast['expected']['edge_auc']:.4f}; identical to the "
            "forecast_composite rows of the enrichment receipt). No frozen "
            "forecast-mode leg exists for Palisades/Eaton (no repo-encoded "
            "ignition point), which constrains how K2 can be evaluated."
        ),
        "per_fire": per_fire,
    }


# ---------------------------------------------------------------------------
# Per-fire audit
# ---------------------------------------------------------------------------


def orientation_probe(
    fire_key: str, editions: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Zone class at receipt #1's developed-core vs wildland probe points.

    Guards the 'inverse' verdict: with the ordinal encoding (Very High=3 >
    unzoned=0), the adjacent wildland point should not class BELOW the
    developed core if the encoding is oriented correctly.
    """
    probes = ORIENTATION_PROBES[fire_key]
    (urban_name, urban_pt), (wild_name, wild_pt) = list(probes.items())
    points = gpd.GeoDataFrame(
        geometry=gpd.points_from_xy([urban_pt[0], wild_pt[0]], [urban_pt[1], wild_pt[1]]),
        crs="EPSG:4326",
    )
    out: dict[str, Any] = {
        "urban_point": {"name": urban_name, "lonlat": list(urban_pt)},
        "wildland_point": {"name": wild_name, "lonlat": list(wild_pt)},
    }
    for edition_key, spec in editions.items():
        sra_cls, _ = sample_layer_class(points, spec["layers"]["sra"])
        lra_cls, _ = sample_layer_class(points, spec["layers"]["lra"])
        stitched, _ = stitch_edition(sra_cls, lra_cls)
        out[f"edition_{edition_key}"] = {
            "urban_class": float(stitched[0]),
            "wildland_class": float(stitched[1]),
            "wildland_ge_urban": bool(stitched[1] >= stitched[0]),
        }
    out["reading"] = (
        "Higher class = higher zoned hazard. If destroyed urban cores sit in "
        "LOW/unzoned classes while adjacent wildland is zoned high, a "
        "below-0.5 AUC is genuine regulatory blindness to urban "
        "conflagration, not an encoding inversion in this harness."
    )
    return out


def audit_fire(
    fire_key: str,
    staging: Path,
    *,
    draws: int,
    seed: int,
    comparators: dict[str, Any],
) -> dict[str, Any]:
    frame = FRAME_BUILDERS[fire_key]()
    points = gpd.GeoDataFrame(
        frame[["lon", "lat"]],
        geometry=gpd.points_from_xy(frame["lon"], frame["lat"]),
        crs="EPSG:4326",
    )

    # Load + red-team every layer this fire's editions need, then stitch.
    editions: dict[str, dict[str, Any]] = {}
    redteam: dict[str, Any] = {}
    for edition_key, layer_roles in EDITIONS[fire_key].items():
        layers: dict[str, gpd.GeoDataFrame] = {}
        for role, layer_key in layer_roles.items():
            path = staged_path(staging, fire_key, layer_key)
            if not path.exists():
                raise FileNotFoundError(
                    f"staged FHSZ layer missing: {path}. Run "
                    f"`audit_fhsz.py acquire --fire {fire_key}` first."
                )
            gdf, facts = load_zone_layer(path, FHSZ_LAYERS[layer_key]["class_field"])
            layers[role] = gdf
            redteam[layer_key] = facts
        sra_cls, sra_multi = sample_layer_class(points, layers["sra"])
        lra_cls, lra_multi = sample_layer_class(points, layers["lra"])
        stitched, coverage = stitch_edition(sra_cls, lra_cls)
        editions[edition_key] = {
            "layers": layers,
            "layer_roles": layer_roles,
            "classes": stitched,
            "coverage": coverage,
            "multi_polygon_matches": {"sra": sra_multi, "lra": lra_multi},
        }

    # Cross-check: the independent CAL FIRE copy of the legacy LRA surface
    # must agree with the scored lra2011 layer at the eval points.
    cross_path = staged_path(staging, fire_key, CROSS_CHECK_LAYER)
    cross_gdf, cross_facts = load_zone_layer(cross_path, FHSZ_LAYERS[CROSS_CHECK_LAYER]["class_field"])
    redteam[CROSS_CHECK_LAYER] = cross_facts
    cross_cls, _ = sample_layer_class(points, cross_gdf)
    lra2011_path = staged_path(staging, fire_key, "lra2011")
    lra2011_gdf, _ = load_zone_layer(lra2011_path, FHSZ_LAYERS["lra2011"]["class_field"])
    lra2011_cls, _ = sample_layer_class(points, lra2011_gdf)
    in_a = (~np.isnan(lra2011_cls)) & (lra2011_cls == 3)
    in_b = (~np.isnan(cross_cls)) & (cross_cls == 3)
    cross_check = {
        "layer": CROSS_CHECK_LAYER,
        "n_vh_lra2011": int(in_a.sum()),
        "n_vh_lra0711_byphase": int(in_b.sum()),
        "n_disagreements": int((in_a != in_b).sum()),
        "agreement_share": float((in_a == in_b).mean()),
    }

    labels = frame["is_destroyed"].to_numpy(dtype=float)
    distance_only = frame["distance_only"].to_numpy(dtype=float)
    edge_mask = (
        (frame["distance_to_edge_m"] >= EDGE_MIN_M) & (frame["distance_to_edge_m"] <= EDGE_MAX_M)
    ).to_numpy()

    scorer_values = {
        "fhsz_edition_a": editions["a"]["classes"],
        "fhsz_edition_b": editions["b"]["classes"],
        "distance_only": distance_only,
    }
    zones = {"overall": np.ones(len(frame), dtype=bool), "edge": edge_mask}
    zone_results: dict[str, Any] = {}
    for zone_name, mask in zones.items():
        zone_labels = labels[mask]
        values = {name: arr[mask] for name, arr in scorer_values.items()}
        boots = bootstrap_zone(zone_labels, values, draws=draws, seed=seed)
        rows: dict[str, Any] = {}
        for name in scorer_values:
            rows[name] = {
                "auc": fast_auc(values[name], zone_labels),
                "auc_ci95": percentile_ci(boots[name]),
            }
        rows["fhsz_edition_b"]["delta_vs_edition_a"] = {
            "delta": rows["fhsz_edition_b"]["auc"] - rows["fhsz_edition_a"]["auc"],
            "ci95": percentile_ci(boots["fhsz_edition_b"] - boots["fhsz_edition_a"]),
            "labeled": "post-fire revision, not forecast skill (prereg 2.5 hindsight-uptake)",
        }
        zone_results[zone_name] = {
            "n": int(mask.sum()),
            "n_destroyed": int(zone_labels.sum()),
            "scorers": rows,
        }

    # Reproduction check: the recomputed distance-only AUC must match the
    # frozen enrichment receipt on the identical locked buildings.
    frozen_distance = comparators["per_fire"][fire_key]["overall"]["distance_only"]["auc"]
    recomputed_distance = zone_results["overall"]["scorers"]["distance_only"]["auc"]
    distance_check = {
        "frozen_receipt_auc": frozen_distance,
        "recomputed_auc": recomputed_distance,
        "abs_delta": abs(recomputed_distance - frozen_distance),
        "within_0.005": bool(abs(recomputed_distance - frozen_distance) <= 0.005),
    }
    if not distance_check["within_0.005"]:
        raise RuntimeError(
            f"{fire_key}: recomputed distance-only AUC {recomputed_distance:.4f} does not "
            f"reproduce the frozen receipt value {frozen_distance:.4f}; eval frame drifted."
        )

    per_edition: dict[str, Any] = {}
    for edition_key, spec in editions.items():
        classes = spec["classes"]
        counts = {str(int(k)): int(v) for k, v in zip(*np.unique(classes, return_counts=True))}
        modal_share = float(max(counts.values()) / len(classes))
        destroyed = classes[labels == 1]
        per_edition[edition_key] = {
            "layer_roles": spec["layer_roles"],
            "class_counts": counts,
            "modal_class": int(max(counts, key=lambda k: counts[k])),
            "modal_class_share": modal_share,
            "degenerate_coverage": bool(modal_share >= DEGENERACY_THRESHOLD),
            "share_destroyed_in_very_high": float((destroyed == 3).mean()),
            "share_all_in_very_high": float((classes == 3).mean()),
            "spearman_vs_distance_only_score": _spearman(classes, distance_only),
            "coverage": spec["coverage"],
            "multi_polygon_matches": spec["multi_polygon_matches"],
        }

    reclass = editions["a"]["classes"] != editions["b"]["classes"]
    reclassification = {
        "share_reclassified_b_vs_a": float(reclass.mean()),
        "share_reclassified_among_destroyed": float(reclass[labels == 1].mean()),
        "share_upgraded": float((editions["b"]["classes"] > editions["a"]["classes"]).mean()),
        "share_downgraded": float((editions["b"]["classes"] < editions["a"]["classes"]).mean()),
    }

    return {
        "fire": fire_key,
        "ignition": IN_FORCE_DOCUMENTATION[fire_key]["ignition"],
        "n_total_eval_points": int(len(frame)),
        "n_destroyed": int(labels.sum()),
        "editions": per_edition,
        "zones": zone_results,
        "reclassification_b_vs_a": reclassification,
        "orientation_probe": orientation_probe(fire_key, editions),
        "distance_reproduction_check": distance_check,
        "gis_data_redteam": redteam,
        "lra_cross_check": cross_check,
    }


# ---------------------------------------------------------------------------
# Verdicts (prereg 2.5 vocabulary + 2.6 kill criteria, applied by the numbers)
# ---------------------------------------------------------------------------


def _ci_position(ci: list[float] | None) -> str:
    if ci is None:
        return "undefined"
    if ci[0] > 0.5:
        return "above_half"
    if ci[1] < 0.5:
        return "below_half"
    return "includes_half"


def per_fire_edition_verdict(fire_row: dict[str, Any], edition_key: str) -> dict[str, Any]:
    stats = fire_row["editions"][edition_key]
    overall = fire_row["zones"]["overall"]["scorers"][f"fhsz_edition_{edition_key}"]
    position = _ci_position(overall["auc_ci95"])
    if stats["degenerate_coverage"]:
        verdict = "degenerate-coverage"
    elif position == "above_half":
        verdict = "skillful"
    elif position == "below_half":
        verdict = "inverse"
    else:
        verdict = "honest-but-blind"
    probe = fire_row["orientation_probe"][f"edition_{edition_key}"]
    return {
        "verdict": verdict,
        "overall_auc": overall["auc"],
        "overall_auc_ci95": overall["auc_ci95"],
        "ci_position": position,
        "modal_class_share": stats["modal_class_share"],
        "orientation_ok": probe["wildland_ge_urban"],
    }


def build_verdicts(fires: list[dict[str, Any]], comparators: dict[str, Any]) -> dict[str, Any]:
    per_fire = {
        row["fire"]: {
            "edition_a": per_fire_edition_verdict(row, "a"),
            "edition_b": per_fire_edition_verdict(row, "b"),
        }
        for row in fires
    }
    a_verdicts = [v["edition_a"]["verdict"] for v in per_fire.values()]
    n_skillful = sum(1 for v in a_verdicts if v == "skillful")

    if n_skillful >= 2:
        map_verdict = "honest-and-skillful"
    elif all(v == "degenerate-coverage" for v in a_verdicts):
        map_verdict = "degenerate-coverage"
    elif sum(1 for v in a_verdicts if v == "inverse") >= 2:
        map_verdict = "inverse"
    else:
        map_verdict = "honest-but-blind"

    k1_fired = all(
        per_fire[row["fire"]][f"edition_{e}"]["verdict"] == "degenerate-coverage"
        for row in fires
        for e in ("a", "b")
    )

    # K2: Edition A matches-or-beats the engine's forecast-mode leg on ALL
    # three fires. Operationalization (noted, not a metric change): "matches" =
    # the frozen leg's point AUC falls inside Edition A's 95% CI; "beats" =
    # Edition A's CI sits entirely above it. The frozen forecast leg exists
    # for Camp only, so the ALL-three-fires condition is not evaluable on
    # Palisades/Eaton and K2 cannot fire on this run; the Camp comparison is
    # still reported.
    k2_rows: dict[str, Any] = {}
    k2_evaluable = True
    for row in fires:
        fire_key = row["fire"]
        leg = comparators["per_fire"][fire_key]["overall"].get("engine_forecast")
        ci = row["zones"]["overall"]["scorers"]["fhsz_edition_a"]["auc_ci95"]
        if leg is None or ci is None:
            k2_rows[fire_key] = {"evaluable": False, "reason": "no frozen forecast-mode leg for this fire"}
            k2_evaluable = False
            continue
        matches = bool(ci[0] <= leg["auc"] <= ci[1])
        beats = bool(ci[0] > leg["auc"])
        k2_rows[fire_key] = {
            "evaluable": True,
            "engine_forecast_auc": leg["auc"],
            "edition_a_ci95": ci,
            "matches": matches,
            "beats": beats,
            "matches_or_beats": matches or beats,
        }
    k2_fired = k2_evaluable and all(
        r.get("matches_or_beats") for r in k2_rows.values() if r.get("evaluable")
    )

    return {
        "per_fire": per_fire,
        "edition_a_map_verdict": map_verdict,
        "map_verdict_aggregation_note": (
            "The honest-and-skillful trigger (CI above 0.5 on >=2 of 3 fires, "
            "non-degenerate) is applied exactly as pre-registered. For the "
            "non-skillful outcomes the prereg defines per-fire triggers; the "
            "map-level label is the unanimous/majority per-fire verdict "
            "(operationalization noted in deviations)."
        ),
        "k1_apparatus_exhausted": {
            "fired": k1_fired,
            "trigger": "degenerate-coverage on all three fires for BOTH editions",
        },
        "k2_receipts_show_nothing": {
            "fired": bool(k2_fired),
            "evaluable_on_all_three_fires": k2_evaluable,
            "per_fire": k2_rows,
            "trigger": (
                "Edition A per-building AUC CI matches or beats the engine's "
                "frozen forecast-mode leg on ALL three fires"
            ),
        },
    }


# ---------------------------------------------------------------------------
# Interpretation + summary rendering
# ---------------------------------------------------------------------------


def _fmt(value: Any) -> str:
    return "N/A" if value is None else f"{value:.4f}"


def _fmt_ci(ci: list[float] | None) -> str:
    return "N/A" if ci is None else f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def build_interpretation(receipt: dict[str, Any]) -> str:
    parts: list[str] = []
    verdicts = receipt["verdicts"]
    parts.append(
        f"verdict (edition A, the map in force at ignition): "
        f"{verdicts['edition_a_map_verdict']}. Per-fire edition-A verdicts: "
        + ", ".join(
            f"{fire} {v['edition_a']['verdict']} (AUC {_fmt(v['edition_a']['overall_auc'])}, "
            f"CI {_fmt_ci(v['edition_a']['overall_auc_ci95'])}, modal share "
            f"{v['edition_a']['modal_class_share']:.3f})"
            for fire, v in verdicts["per_fire"].items()
        )
        + "."
    )
    for row in receipt["fires"]:
        a = row["editions"]["a"]
        b = row["editions"]["b"]
        reclass = row["reclassification_b_vs_a"]
        parts.append(
            f"{row['fire']}: edition A put {a['share_destroyed_in_very_high']:.1%} of the "
            f"destroyed buildings in Very High (edition B: "
            f"{b['share_destroyed_in_very_high']:.1%}); edition B reclassified "
            f"{reclass['share_reclassified_b_vs_a']:.1%} of the evaluation buildings "
            f"({reclass['share_upgraded']:.1%} upgraded). Spearman vs the distance "
            f"shortcut: edition A {_fmt(a['spearman_vs_distance_only_score'])}."
        )
    k2 = verdicts["k2_receipts_show_nothing"]
    parts.append(
        "kill criteria: K1 "
        + ("FIRED" if verdicts["k1_apparatus_exhausted"]["fired"] else "not fired")
        + "; K2 "
        + ("FIRED" if k2["fired"] else "not fired")
        + (
            ""
            if k2["evaluable_on_all_three_fires"]
            else " (not evaluable on all three fires: the frozen forecast-mode leg exists only for Camp)"
        )
        + "."
    )
    parts.append(
        "honest auditor's read: FHSZ is a hazard-zoning tool with regulatory "
        "purposes (disclosure, Chapter 7A building standards, defensible "
        "space). This audit measures one narrow thing -- per-building "
        "discrimination within three urban firestorms -- and a blind or "
        "degenerate verdict is NOT an accusation of negligence against OSFM. "
        "The differentiated content of this receipt is the side-by-side of "
        "the map legally in force the day before ignition against the "
        "post-fire revision, graded building by building on locked, "
        "fingerprinted evaluation sets."
    )
    return "\n\n".join(parts)


def render_summary(receipt: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# FHSZ Dual-Edition Audit — CAL FIRE/OSFM Fire Hazard Severity Zones\n")
    lines.append(f"Pre-registration: {receipt['prereg']}  ")
    lines.append(f"Engine commit: `{receipt['engine_commit']}`\n")
    lines.append(
        "Edition A = the map legally in force the day before ignition. "
        "Edition B = the post-fire 2025 recommended maps + current SRA. "
        "Classes: unzoned 0 < Moderate 1 < High 2 < Very High 3.\n"
    )
    lines.append("## Overall AUC (locked eval sets; 95% paired-bootstrap CIs)\n")
    lines.append("| Fire | n | Edition A | CI | Edition B | CI | B−A delta CI | Distance-only* |")
    lines.append("|---|---:|---:|---|---:|---|---|---:|")
    for row in receipt["fires"]:
        s = row["zones"]["overall"]["scorers"]
        lines.append(
            f"| {row['fire']} | {row['zones']['overall']['n']} | "
            f"{_fmt(s['fhsz_edition_a']['auc'])} | {_fmt_ci(s['fhsz_edition_a']['auc_ci95'])} | "
            f"{_fmt(s['fhsz_edition_b']['auc'])} | {_fmt_ci(s['fhsz_edition_b']['auc_ci95'])} | "
            f"{_fmt_ci(s['fhsz_edition_b']['delta_vs_edition_a']['ci95'])} | "
            f"{_fmt(s['distance_only']['auc'])} |"
        )
    lines.append("")
    lines.append("## Edge-zone AUC (−1000 m .. +500 m from the final perimeter)\n")
    lines.append("| Fire | n | Edition A | CI | Edition B | CI |")
    lines.append("|---|---:|---:|---|---:|---|")
    for row in receipt["fires"]:
        s = row["zones"]["edge"]["scorers"]
        lines.append(
            f"| {row['fire']} | {row['zones']['edge']['n']} | "
            f"{_fmt(s['fhsz_edition_a']['auc'])} | {_fmt_ci(s['fhsz_edition_a']['auc_ci95'])} | "
            f"{_fmt(s['fhsz_edition_b']['auc'])} | {_fmt_ci(s['fhsz_edition_b']['auc_ci95'])} |"
        )
    lines.append("")
    lines.append("## Coverage, degeneracy, Very-High capture, distance collinearity\n")
    lines.append(
        "| Fire | Ed. | Modal class (share) | Degenerate? | Destroyed in VH | Spearman vs distance |"
    )
    lines.append("|---|---|---|---|---:|---:|")
    for row in receipt["fires"]:
        for edition_key in ("a", "b"):
            e = row["editions"][edition_key]
            lines.append(
                f"| {row['fire']} | {edition_key.upper()} | "
                f"{e['modal_class']} ({e['modal_class_share']:.3f}) | "
                f"{'YES' if e['degenerate_coverage'] else 'no'} | "
                f"{e['share_destroyed_in_very_high']:.1%} | "
                f"{_fmt(e['spearman_vs_distance_only_score'])} |"
            )
    lines.append("")
    lines.append(
        "\\* Distance-only = distance to the FINAL perimeter, a hindsight-"
        "labeled reference ceiling (recomputed here and required to reproduce "
        "the frozen enrichment receipt within 0.005 on every fire).\n"
    )
    lines.append("## Verdicts\n")
    v = receipt["verdicts"]
    lines.append(f"**Edition A map verdict: {v['edition_a_map_verdict']}**\n")
    lines.append(
        f"K1 (apparatus exhausted): {'FIRED' if v['k1_apparatus_exhausted']['fired'] else 'not fired'}. "
        f"K2 (no differentiated edge): {'FIRED' if v['k2_receipts_show_nothing']['fired'] else 'not fired'}"
        + (
            ".\n"
            if v["k2_receipts_show_nothing"]["evaluable_on_all_three_fires"]
            else " — not evaluable on all three fires (frozen forecast-mode leg exists only for Camp).\n"
        )
    )
    lines.append("## Honest auditor's read\n")
    lines.append(receipt["interpretation"])
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def verify_staged_hashes(fires: list[str], staging: Path, manifest_path: Path) -> dict[str, Any]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    recorded = {f["path"]: f["sha256"] for f in manifest.get("files", [])}
    checked: dict[str, str] = {}
    mismatches: list[str] = []
    for fire_key in fires:
        needed = {layer for ed in EDITIONS[fire_key].values() for layer in ed.values()}
        needed.add(CROSS_CHECK_LAYER)
        for layer_key in sorted(needed):
            path = staged_path(staging, fire_key, layer_key)
            if not path.exists():
                continue
            key = repo_relative(path)
            digest = sha256_file(path)
            checked[key] = digest
            if key in recorded and recorded[key] != digest:
                mismatches.append(key)
    return {"data_hashes": checked, "hash_mismatches_vs_manifest": mismatches}


def run_audit(
    fires: list[str],
    staging: Path,
    receipt_path: Path,
    summary_path: Path,
    manifest_path: Path,
    *,
    draws: int,
    seed: int,
) -> int:
    comparators = load_frozen_comparators()
    fire_results = [
        audit_fire(fire_key, staging, draws=draws, seed=seed, comparators=comparators)
        for fire_key in fires
    ]
    hash_report = verify_staged_hashes(fires, staging, manifest_path)

    receipt: dict[str, Any] = {
        "study": (
            "W5 receipt #2 — CAL FIRE/OSFM Fire Hazard Severity Zones, "
            "dual-edition audit (in force at ignition vs post-fire revision)"
        ),
        "prereg": PREREG,
        "question": (
            "Does California's legally load-bearing FHSZ map, in the edition "
            "in force the day before each ignition, discriminate destroyed "
            "from surviving buildings within three urban firestorms -- and "
            "did the post-fire 2025 revision change that?"
        ),
        "evaluation_only": True,
        "no_fit": True,
        "zone_encoding": {
            "ordinal": ZONE_ENCODING,
            "served_class_map": {str(k): v for k, v in SERVED_CLASS_MAP.items()},
            "nonwildland_note": (
                "The 2025 LRA edition serves -3 = NonWildland (evaluated, not "
                "a wildland hazard zone); it encodes to 0, the prereg's "
                "'unzoned' class."
            ),
        },
        "editions": EDITIONS,
        "in_force_documentation": IN_FORCE_DOCUMENTATION,
        "eval_set_provenance": (
            "Frozen benchmark eval sets, imported not re-derived: Camp via "
            "scripts.validate_reconstruction.load_data (full DINS working "
            "set), LA via scripts.validate_la_fires.load_points; edge zone "
            "-1000m..+500m from the final perimeter (reporting slice only). "
            "Identical buildings to the frozen WRC receipts."
        ),
        "leakage_statement": (
            "DINS damage fields enter only as evaluation labels, after "
            "sampling. The FHSZ polygon layers receive only building lon/lat. "
            "Edition A predates each ignition (adoption/effective dates in "
            "in_force_documentation and the acquisition manifest); Edition B "
            "is post-fire by construction and labeled as such."
        ),
        "bootstrap": {
            "design": (
                "paired: one resample of buildings per draw, shared across "
                "editions and the distance column within a fire and zone; "
                "percentile 95% CIs; edge zone resampled as its own population"
            ),
            "draws": draws,
            "seed": seed,
        },
        "comparators_frozen": comparators,
        "acquisition_manifest": repo_relative(manifest_path),
        "data_hashes": hash_report["data_hashes"],
        "hash_mismatches_vs_manifest": hash_report["hash_mismatches_vs_manifest"],
        "fires": fire_results,
        "engine_commit": git_commit(),
        "command": command_line(),
        "environment": environment_fingerprint(),
        "generated_at": generated_at(),
        "deviations": [
            (
                "D1: the prereg-named geoportal item 31219c833eb54598ba83d09fa0adb346 "
                "returns 404 (pre-registered hosting-move risk). Official live "
                "services substituted and fingerprinted: services.gis.ca.gov "
                "Environment/Fire_Severity_Zones layers 0-1 (2007 SRA, "
                "2007-2011 LRA VH) and CAL FIRE AGOL FHSZSRA_23_3 / "
                "FHSZLRA25_v1_All; CAL FIRE's FHSZLRA0711_ByPhase pulled as an "
                "independent cross-check of the legacy LRA surface."
            ),
            (
                "D2: experiments/ layout and src/receipts.py come from open "
                "PRs #37/#39 (unmerged at branch time); this run creates "
                "experiments/fhsz-audit/ consistent with ADR-001 M3 and adopts "
                "src/receipts.py verbatim (identical blob) so the receipt "
                "writes through the shared module. LEDGER.md entry deferred "
                "until #37 merges."
            ),
            (
                "D3: acquisition and result-claiming ride one PR as separate "
                "commits (founder blanket overnight authorization Jul 7); the "
                "founder sign-off gate is preserved by leaving the PR unmerged."
            ),
            (
                "D4: K2 operationalization: 'matches' = frozen forecast-leg "
                "point AUC inside Edition A's 95% CI; 'beats' = CI entirely "
                "above it. The frozen forecast-mode leg exists only for Camp, "
                "so K2's ALL-three-fires condition is not evaluable on this "
                "run; the Camp comparison is reported."
            ),
            (
                "D5: map-level verdict aggregation for non-skillful outcomes "
                "(prereg triggers are per-fire): unanimous/majority per-fire "
                "verdict, ties resolved to the weaker claim (honest-but-blind)."
            ),
        ],
    }
    receipt["verdicts"] = build_verdicts(fire_results, comparators)
    receipt["interpretation"] = build_interpretation(receipt)

    write_receipt(receipt_path, receipt)
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(render_summary(receipt), encoding="utf-8")
    print(render_summary(receipt))
    print(f"Receipt written: {receipt_path}")
    print(f"Summary written: {summary_path}")
    if hash_report["hash_mismatches_vs_manifest"]:
        print("WARNING: staged FHSZ hashes drifted from the acquisition manifest.")
        return 1
    return 0


def _resolve_fires(selected: list[str] | None) -> list[str]:
    if not selected or "all" in selected:
        return list(ALL_FIRES)
    return selected


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    acquire = sub.add_parser("acquire", help="Download windowed FHSZ polygon layers to staging/.")
    acquire.add_argument("--fire", action="append", choices=[*ALL_FIRES, "all"])
    acquire.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    acquire.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)

    audit = sub.add_parser("audit", help="Grade FHSZ editions A/B on the locked eval sets.")
    audit.add_argument("--fire", action="append", choices=[*ALL_FIRES, "all"])
    audit.add_argument("--staging", type=Path, default=DEFAULT_STAGING)
    audit.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    audit.add_argument("--receipt", type=Path, default=DEFAULT_RECEIPT)
    audit.add_argument("--summary", type=Path, default=DEFAULT_SUMMARY)
    audit.add_argument("--draws", type=int, default=BOOTSTRAP_DRAWS)
    audit.add_argument("--seed", type=int, default=BOOTSTRAP_SEED)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fires = _resolve_fires(args.fire)
    if args.mode == "acquire":
        run_acquire(fires, args.staging, args.manifest)
        return 0
    return run_audit(
        fires,
        args.staging,
        args.receipt,
        args.summary,
        args.manifest,
        draws=args.draws,
        seed=args.seed,
    )


if __name__ == "__main__":
    raise SystemExit(main())
