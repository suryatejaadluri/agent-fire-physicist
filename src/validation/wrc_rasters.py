"""Shared USFS Wildfire Risk to Communities (WRC) raster helpers.

Promoted to the spine from ``experiments/model-validation-receipts/`` (ADR-001
decisions 4 and 10): the public-model audit and the WRC-enrichment analysis
both locate, sample, and hash-verify the same acquired WRC BP/RPS windows, and
experiments never import each other — anything two experiments need is spine.

Acquisition itself (the windowed ``exportImage`` download) stays in the audit
experiment; it is an ADR-002 / ``src/fetch/`` candidate, not part of this
module's contract. Everything here is read-only over already-acquired rasters
plus their acquisition manifest.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import rowcol

from src.validation.manifests import sha256_file

PROJECT_ROOT = Path(__file__).resolve().parents[2]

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

WRC_ACQUISITION_MANIFEST = (
    PROJECT_ROOT / "receipts" / "runs" / "public_model_audit" / "acquisition_manifest.json"
)


def repo_relative(path: Path) -> str:
    """Logical repo path, tolerating the symlinked data/external store."""
    absolute = path if path.is_absolute() else PROJECT_ROOT / path
    try:
        return str(absolute.absolute().relative_to(PROJECT_ROOT.absolute()))
    except ValueError:
        real = absolute.resolve()
        ext = (PROJECT_ROOT / "data" / "external").resolve()
        return str(("data/external" / real.relative_to(ext)))


def wrc_out_dir(fire_key: str) -> Path:
    return PROJECT_ROOT / "data" / "external" / "usfs_wrc" / fire_key


def wrc_raster_path(fire_key: str, product: str) -> Path:
    return wrc_out_dir(fire_key) / f"{fire_key}_wrc_{product}.tif"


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
