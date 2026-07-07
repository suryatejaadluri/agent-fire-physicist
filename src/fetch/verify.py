"""Post-fetch verification (ADR-002 design A §2/§6): the machine checks the bytes.

Every fetched file is checked against the source's declared shape and the
variable's expected-shape contract before it may enter a pack. Statuses:

* ``PASS`` — the check ran and the file satisfies it.
* ``WARN`` — the check ran and found something worth a receipt entry, but not
  a refusal. Calibrated against the locked la2025 pack: the trusted FRAP
  perimeters are parseable but OGC-invalid (self-intersections), so
  OGC-invalidity is recorded loudly rather than blocking the very pack the
  machinery must reproduce (ADR-002 decision 5).
* ``FAIL`` — blocks pack promotion (``lock_pack`` refuses).
* ``SKIP`` — the contract does not pin this property; declared, never silent.

The post-fire token scan generalizes ``POST_FIRE_FIELD_TOKENS`` from
``scripts/acquire/la_fires.py`` (extracted, never imported — ADR-001
decision 4): a non-``eval_only`` variable whose attribute schema smells of
post-fire knowledge is refused at acquisition time, so the leakage law
(docs/DATA_STANDARD.md) is enforced by code, not reviewer memory.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from src.fetch.types import FetchRequest, FetchResult, VariableSpec

CheckStatus = Literal["PASS", "WARN", "FAIL", "SKIP"]

# Harvested from scripts/acquire/la_fires.py::POST_FIRE_FIELD_TOKENS.
POST_FIRE_FIELD_TOKENS: tuple[str, ...] = (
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

# A raster whose valid data barely reaches the request bbox edge is fine;
# allow roughly two 30 m cells of slack — in degrees for geographic raster
# CRSs, in metres (the unit of every projected service CRS in the catalog)
# otherwise.
BBOX_TOLERANCE_DEG = 1e-3
BBOX_TOLERANCE_PROJECTED = 120.0

RASTER_SUFFIXES = {".tif", ".tiff"}
VECTOR_SUFFIXES = {".geojson", ".json"}
TABLE_SUFFIXES = {".csv"}


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: CheckStatus
    detail: str

    def as_payload(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}


def has_failures(checks: tuple[CheckResult, ...]) -> bool:
    return any(check.status == "FAIL" for check in checks)


def verify_result(result: FetchResult, variable: VariableSpec) -> tuple[CheckResult, ...]:
    """Run every applicable check on every file of one fetch result."""

    checks: list[CheckResult] = []
    for path in result.files:
        suffix = path.suffix.lower()
        if suffix in RASTER_SUFFIXES:
            checks.extend(_verify_raster(path, result, variable))
        elif suffix in VECTOR_SUFFIXES:
            checks.extend(_verify_vector(path, result.request, variable))
        elif suffix in TABLE_SUFFIXES:
            checks.extend(_verify_table(path, variable))
        else:
            checks.append(
                CheckResult(
                    name=f"file_kind:{path.name}",
                    status="SKIP",
                    detail=f"no verification lane for suffix {suffix!r}; bytes hashed only",
                )
            )
    return tuple(checks)


# ---------------------------------------------------------------------------
# Raster checks (rasterio)
# ---------------------------------------------------------------------------

def _verify_raster(
    path: Path, result: FetchResult, variable: VariableSpec
) -> list[CheckResult]:
    import numpy as np
    import rasterio
    from pyproj import Transformer

    name = path.name
    try:
        dataset = rasterio.open(path)
    except Exception as exc:  # noqa: BLE001 - unreadable raster is the finding itself
        return [CheckResult(f"raster_readable:{name}", "FAIL", f"{type(exc).__name__}: {exc}")]

    checks: list[CheckResult] = []
    with dataset:
        # CRS: declared by the service at export time vs actual in the file.
        declared_wkid = result.upstream.extra.get("service_wkid")
        if declared_wkid is None:
            checks.append(
                CheckResult(f"crs:{name}", "SKIP", "no declared service CRS on the provenance")
            )
        elif dataset.crs is None:
            checks.append(CheckResult(f"crs:{name}", "FAIL", "raster carries no CRS"))
        else:
            actual = dataset.crs.to_epsg()
            if actual == int(declared_wkid):
                checks.append(CheckResult(f"crs:{name}", "PASS", f"declared=actual=EPSG:{actual}"))
            else:
                checks.append(
                    CheckResult(
                        f"crs:{name}",
                        "FAIL",
                        f"declared EPSG:{declared_wkid} but file is {dataset.crs}",
                    )
                )

        # dtype vs the variable contract.
        expected_dtype = variable.checks.get("dtype")
        if expected_dtype is None:
            checks.append(CheckResult(f"dtype:{name}", "SKIP", "variable pins no dtype"))
        elif dataset.dtypes[0] == expected_dtype:
            checks.append(CheckResult(f"dtype:{name}", "PASS", expected_dtype))
        else:
            checks.append(
                CheckResult(
                    f"dtype:{name}", "FAIL", f"expected {expected_dtype}, got {dataset.dtypes[0]}"
                )
            )

        # nodata fraction.
        band = dataset.read(1, masked=True)
        fraction = float(np.ma.getmaskarray(band).mean())
        limit = variable.checks.get("max_nodata_fraction")
        if limit is None:
            checks.append(
                CheckResult(
                    f"nodata_fraction:{name}",
                    "SKIP",
                    f"variable pins no limit (observed {fraction:.4f})",
                )
            )
        elif fraction <= float(limit):
            checks.append(
                CheckResult(f"nodata_fraction:{name}", "PASS", f"{fraction:.4f} <= {limit}")
            )
        else:
            checks.append(
                CheckResult(f"nodata_fraction:{name}", "FAIL", f"{fraction:.4f} > {limit}")
            )

        # bbox coverage: the raster footprint must cover the requested bbox.
        # Checked in the raster's OWN CRS: the request rectangle becomes a
        # densified envelope (the same expand-to-cover envelope the arcgis
        # connector now requests) that must sit inside the raster's rectangle.
        # Comparing corner points alone understates extents in conic CRSs
        # (EPSG:5070) and blessed rasters that clip the request by kilometres.
        if dataset.crs is None:
            checks.append(CheckResult(f"bbox_coverage:{name}", "FAIL", "no CRS to compare bbox"))
        else:
            transformer = Transformer.from_crs("EPSG:4326", dataset.crs, always_xy=True)
            want = transformer.transform_bounds(*result.request.bbox, densify_pts=21)
            got = dataset.bounds
            tolerance = (
                BBOX_TOLERANCE_DEG if dataset.crs.is_geographic else BBOX_TOLERANCE_PROJECTED
            )
            covered = (
                got.left <= want[0] + tolerance
                and got.bottom <= want[1] + tolerance
                and got.right >= want[2] - tolerance
                and got.top >= want[3] - tolerance
            )
            detail = (
                f"raster bounds {tuple(round(v, 5) for v in got)} vs request envelope "
                f"{tuple(round(v, 5) for v in want)} in {dataset.crs}"
            )
            checks.append(
                CheckResult(f"bbox_coverage:{name}", "PASS" if covered else "FAIL", detail)
            )
    return checks


# ---------------------------------------------------------------------------
# Vector checks (GeoJSON)
# ---------------------------------------------------------------------------

def _vector_field_names(data: dict[str, Any]) -> list[str]:
    fields = (data.get("metadata") or {}).get("fields")
    if isinstance(fields, list) and fields:
        return [str(f) for f in fields]
    names: list[str] = []
    for feature in data.get("features", []):
        names.extend((feature.get("properties") or {}).keys())
    return sorted(set(names))


def _verify_vector(
    path: Path, request: FetchRequest, variable: VariableSpec
) -> list[CheckResult]:
    from shapely.geometry import shape
    from shapely.validation import explain_validity

    name = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [CheckResult(f"vector_readable:{name}", "FAIL", f"{type(exc).__name__}: {exc}")]
    features = data.get("features")
    if data.get("type") != "FeatureCollection" or not isinstance(features, list):
        return [CheckResult(f"vector_readable:{name}", "FAIL", "not a GeoJSON FeatureCollection")]

    checks: list[CheckResult] = []
    if not features:
        checks.append(CheckResult(f"feature_count:{name}", "FAIL", "zero features fetched"))
        return checks
    checks.append(CheckResult(f"feature_count:{name}", "PASS", str(len(features))))

    # Geometry validity: unparseable/missing/empty refuses; OGC-invalid warns
    # (calibrated: the trusted la2025 FRAP perimeters are OGC-invalid).
    unparseable = 0
    invalid = 0
    first_invalid = ""
    geometry_types: set[str] = set()
    envelope = [180.0, 90.0, -180.0, -90.0]
    for feature in features:
        geometry = feature.get("geometry")
        try:
            geom = shape(geometry)
            if geom.is_empty:
                raise ValueError("empty geometry")
        except Exception:  # noqa: BLE001 - counted and reported, not raised
            unparseable += 1
            continue
        geometry_types.add(geom.geom_type)
        minx, miny, maxx, maxy = geom.bounds
        envelope[0] = min(envelope[0], minx)
        envelope[1] = min(envelope[1], miny)
        envelope[2] = max(envelope[2], maxx)
        envelope[3] = max(envelope[3], maxy)
        if not geom.is_valid:
            invalid += 1
            if not first_invalid:
                first_invalid = explain_validity(geom)
    if unparseable:
        checks.append(
            CheckResult(
                f"geometry_validity:{name}",
                "FAIL",
                f"{unparseable}/{len(features)} geometries missing/unparseable/empty",
            )
        )
    elif invalid:
        checks.append(
            CheckResult(
                f"geometry_validity:{name}",
                "WARN",
                f"{invalid}/{len(features)} OGC-invalid (first: {first_invalid})",
            )
        )
    else:
        checks.append(CheckResult(f"geometry_validity:{name}", "PASS", f"{len(features)} valid"))

    # CRS plausibility: GeoJSON is WGS84 by spec (RFC 7946); out-of-range
    # coordinates mean the service ignored outSR=4326.
    plausible = (
        -180.0 <= envelope[0] <= 180.0
        and -90.0 <= envelope[1] <= 90.0
        and -180.0 <= envelope[2] <= 180.0
        and -90.0 <= envelope[3] <= 90.0
    )
    checks.append(
        CheckResult(
            f"crs:{name}",
            "PASS" if plausible else "FAIL",
            f"coordinate envelope {tuple(round(v, 5) for v in envelope)}"
            + ("" if plausible else " outside WGS84 ranges"),
        )
    )

    # bbox: fetched content must at least intersect the requested bbox
    # (features may legitimately extend beyond it; extraction filters later).
    want = request.bbox
    intersects = (
        envelope[0] <= want[2] and envelope[2] >= want[0]
        and envelope[1] <= want[3] and envelope[3] >= want[1]
    )
    checks.append(
        CheckResult(
            f"bbox_intersects:{name}",
            "PASS" if intersects else "FAIL",
            f"envelope {tuple(round(v, 5) for v in envelope)} vs request {want}",
        )
    )

    # Geometry types vs the variable contract.
    allowed = variable.checks.get("geometry")
    if allowed is None:
        checks.append(CheckResult(f"geometry_type:{name}", "SKIP", "variable pins no types"))
    else:
        stray = geometry_types - set(allowed)
        checks.append(
            CheckResult(
                f"geometry_type:{name}",
                "FAIL" if stray else "PASS",
                f"found {sorted(geometry_types)}, allowed {sorted(allowed)}",
            )
        )

    field_names = _vector_field_names(data)
    checks.append(_schema_check(name, field_names, variable))
    checks.append(_token_scan(name, field_names, variable))
    return checks


def _verify_table(path: Path, variable: VariableSpec) -> list[CheckResult]:
    name = path.name
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            header = next(csv.reader(handle), None)
    except OSError as exc:
        return [CheckResult(f"table_readable:{name}", "FAIL", f"{type(exc).__name__}: {exc}")]
    if not header:
        return [CheckResult(f"table_readable:{name}", "FAIL", "empty table")]
    return [_token_scan(name, header, variable)]


# ---------------------------------------------------------------------------
# Shared schema + leakage checks
# ---------------------------------------------------------------------------

def _schema_check(name: str, field_names: list[str], variable: VariableSpec) -> CheckResult:
    required = variable.checks.get("required_fields")
    if required is None:
        return CheckResult(f"schema:{name}", "SKIP", "variable pins no required fields")
    missing = [f for f in required if f not in field_names]
    if missing:
        return CheckResult(f"schema:{name}", "FAIL", f"missing required fields {missing}")
    return CheckResult(f"schema:{name}", "PASS", f"all of {list(required)} present")


def _token_scan(name: str, field_names: list[str], variable: VariableSpec) -> CheckResult:
    if variable.eval_only:
        return CheckResult(
            f"post_fire_tokens:{name}",
            "SKIP",
            "eval_only variable: post-fire fields are the labels themselves",
        )
    hits = sorted(
        f for f in field_names if any(token in f.lower() for token in POST_FIRE_FIELD_TOKENS)
    )
    if hits:
        return CheckResult(
            f"post_fire_tokens:{name}",
            "FAIL",
            f"post-fire tokens in non-eval variable {variable.name!r}: {hits}",
        )
    return CheckResult(f"post_fire_tokens:{name}", "PASS", f"{len(field_names)} fields clean")
