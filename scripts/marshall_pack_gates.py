#!/usr/bin/env python3
"""marshall2021 pack acceptance gates — prereg W1-04 §1.4 (G1-G4), data quality only.

Runs AFTER ``lock_pack`` against the locked event pack. This is NOT the
enrichment analysis: no score is computed, no blend is formed, no AUC is
touched — the pre-registered analysis is post-bridge and needs the founder's
signed result-claiming PR. These gates only decide whether the DATA is fit
for that analysis, and their receipt binds the pack manifest hash (G4).

    .venv/bin/python scripts/marshall_pack_gates.py

Gates (prereg W1-04 §1.4):
  G1  label reconciliation: assembled destroyed count within ±5% of the
      county's published totals (1,084 residential + 7 commercial).
  G2  survivor share >= 15% of the evaluation set (footprints within the
      final perimeter + 500 m; the single pre-approved widening to 1,000 m
      is computed alongside for information).
  G3  gis-data-redteam checks: CRS, geometry validity, join-key uniqueness,
      value ranges/nulls/units, raster bbox alignment, leakage tokens.
  G4  every pack file re-hashes to exactly its MANIFEST.sha256 entry.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src import receipts  # noqa: E402

PACK_DIR = REPO_ROOT / "data" / "events" / "marshall2021"
BBOX = (-105.30, 39.91, -105.10, 40.02)

# Boulder County published totals (news release, 2022: "Boulder County
# releases updated list of structures damaged and destroyed in the Marshall
# Fire" — 1,084 residential + 7 commercial destroyed). The prereg's G1 target.
COUNTY_DESTROYED_RESIDENTIAL = 1084
COUNTY_DESTROYED_COMMERCIAL = 7
G1_TOLERANCE = 0.05
G2_MIN_SURVIVOR_SHARE = 0.15

# Boulder County plausible elevation range (m) for the DEM sanity check.
DEM_PLAUSIBLE_M = (1300.0, 2600.0)

# Post-fire schema tokens (mirrors src/fetch/verify.py) for the leakage
# re-assertion on the non-label artifacts.
POST_FIRE_FIELD_TOKENS = (
    "damage", "destroy", "inspect", "condition", "construction", "roof",
    "deck", "siding", "window", "contain", "severity", "burn",
)


def gate(name: str, status: str, detail: str, **numbers: Any) -> dict[str, Any]:
    return {"gate": name, "status": status, "detail": detail, **numbers}


def read_label_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def gate_g1(results: list[dict[str, Any]]) -> None:
    rda = read_label_csv(PACK_DIR / "labels" / "boulder_rda_points.csv")
    cda = read_label_csv(PACK_DIR / "labels" / "boulder_cda_points.csv")
    fema = read_label_csv(PACK_DIR / "labels" / "fema_damage_points.csv")

    destroyed_rda = sum(int(row["is_destroyed"]) for row in rda)
    destroyed_cda = sum(int(row["is_destroyed"]) for row in cda)
    destroyed_fema = sum(int(row["is_destroyed"]) for row in fema)
    assembled = destroyed_rda + destroyed_cda
    published = COUNTY_DESTROYED_RESIDENTIAL + COUNTY_DESTROYED_COMMERCIAL
    deviation = (assembled - published) / published

    results.append(
        gate(
            "G1_label_reconciliation",
            "PASS" if abs(deviation) <= G1_TOLERANCE else "FAIL",
            (
                "primary labels = Boulder County RDA+CDA points; "
                f"assembled destroyed {assembled} vs published {published} "
                f"({deviation:+.2%}, tolerance ±{G1_TOLERANCE:.0%})"
            ),
            destroyed_rda=destroyed_rda,
            destroyed_cda=destroyed_cda,
            assembled_destroyed=assembled,
            published_destroyed=published,
            deviation=round(deviation, 6),
        )
    )
    fema_deviation = (destroyed_fema - published) / published
    results.append(
        gate(
            "G1_fema_crosscheck",
            "REPORT",
            (
                "FEMA DewDamageClass destroyed count (supplementary geometry "
                "layer; known outbuilding over-count, catalog note) "
                f"{destroyed_fema} vs published {published} ({fema_deviation:+.2%}) "
                "— reported, not deciding"
            ),
            destroyed_fema=destroyed_fema,
            deviation=round(fema_deviation, 6),
        )
    )


def _perimeter_buffer(buffer_m: float):
    """Perimeter + buffer as a WGS84 shapely geometry (buffered in UTM 13N)."""

    from pyproj import Transformer
    from shapely.geometry import shape
    from shapely.ops import transform as shapely_transform

    data = json.loads(
        (PACK_DIR / "perimeter" / "marshall_wfigs_perimeter.geojson").read_text(encoding="utf-8")
    )
    geoms = [shape(f["geometry"]) for f in data["features"]]
    to_utm = Transformer.from_crs("EPSG:4326", "EPSG:32613", always_xy=True).transform
    to_wgs = Transformer.from_crs("EPSG:32613", "EPSG:4326", always_xy=True).transform
    merged = None
    for geom in geoms:
        utm = shapely_transform(to_utm, geom).buffer(0)
        merged = utm if merged is None else merged.union(utm)
    return shapely_transform(to_wgs, merged.buffer(buffer_m))


def gate_g2(results: list[dict[str, Any]]) -> None:
    from shapely.geometry import shape
    from shapely.prepared import prep

    footprints = json.loads(
        (PACK_DIR / "footprints" / "marshall_footprints_prefire.geojson").read_text(
            encoding="utf-8"
        )
    )["features"]
    labels = read_label_csv(PACK_DIR / "labels" / "boulder_rda_points.csv")
    labels += read_label_csv(PACK_DIR / "labels" / "boulder_cda_points.csv")

    for buffer_m, deciding in ((500.0, True), (1000.0, False)):
        zone = prep(_perimeter_buffer(buffer_m))
        eval_count = sum(
            1 for f in footprints if zone.contains(shape(f["geometry"]).centroid)
        )
        destroyed_in_zone = 0
        for row in labels:
            if int(row["is_destroyed"]) != 1:
                continue
            from shapely.geometry import Point

            if zone.contains(Point(float(row["lon"]), float(row["lat"]))):
                destroyed_in_zone += 1
        survivor_share = 0.0 if eval_count == 0 else 1.0 - destroyed_in_zone / eval_count
        status = (
            ("PASS" if survivor_share >= G2_MIN_SURVIVOR_SHARE else "FAIL")
            if deciding
            else "REPORT"
        )
        results.append(
            gate(
                f"G2_survivor_share_{int(buffer_m)}m",
                status,
                (
                    f"footprint centroids in perimeter+{int(buffer_m)}m: {eval_count}; "
                    f"destroyed label points in zone: {destroyed_in_zone}; "
                    f"survivor share {survivor_share:.1%} (threshold {G2_MIN_SURVIVOR_SHARE:.0%}). "
                    "Approximation: the exact per-building label join is part of the "
                    "frozen post-bridge analysis, not this data gate"
                ),
                eval_footprints=eval_count,
                destroyed_in_zone=destroyed_in_zone,
                survivor_share=round(survivor_share, 4),
            )
        )


def _raster_report(path: Path) -> dict[str, Any]:
    import numpy as np
    import rasterio
    from rasterio.warp import transform_bounds

    with rasterio.open(path) as src:
        band = src.read(1, masked=True)
        bounds = transform_bounds(src.crs, "EPSG:4326", *src.bounds)
        return {
            "crs": str(src.crs),
            "dtype": src.dtypes[0],
            "bounds_wgs84": [round(v, 5) for v in bounds],
            "nodata_fraction": round(float(np.ma.getmaskarray(band).mean()), 4),
            "min": float(np.ma.min(band)),
            "max": float(np.ma.max(band)),
        }


def gate_g3(results: list[dict[str, Any]]) -> None:
    from shapely.geometry import shape

    # Join keys: label row ids unique per source file.
    for name in ("boulder_rda_points.csv", "boulder_cda_points.csv", "fema_damage_points.csv"):
        rows = read_label_csv(PACK_DIR / "labels" / name)
        ids = [row["source_objectid"] for row in rows]
        duplicates = len(ids) - len(set(ids))
        bad_flags = sum(1 for row in rows if row["is_destroyed"] not in ("0", "1"))
        off_bbox = sum(
            1
            for row in rows
            if not (BBOX[0] <= float(row["lon"]) <= BBOX[2] and BBOX[1] <= float(row["lat"]) <= BBOX[3])
        )
        results.append(
            gate(
                f"G3_labels_{name}",
                "PASS" if duplicates == 0 and bad_flags == 0 and off_bbox == 0 else "FAIL",
                f"{len(rows)} rows; duplicate ids {duplicates}; non-binary flags {bad_flags}; "
                f"outside bbox {off_bbox}",
                rows=len(rows),
            )
        )

    # FEMA footprint references (source_globalid = BUILD_ID) are NOT row
    # keys: several footprints carry multiple assessed sub-structures, some
    # with conflicting part-labels — an upstream characteristic any consumer
    # joining on BUILD_ID must handle. Reported, not deciding.
    fema_rows = read_label_csv(PACK_DIR / "labels" / "fema_damage_points.csv")
    by_build: dict[str, set[str]] = {}
    for row in fema_rows:
        by_build.setdefault(row["source_globalid"], set()).add(row["damage_label"])
    multi = [b for b in by_build if sum(1 for r in fema_rows if r["source_globalid"] == b) > 1]
    conflicting = [b for b in multi if len(by_build[b]) > 1]
    results.append(
        gate(
            "G3_fema_build_id_multiplicity",
            "REPORT",
            f"{len(multi)} BUILD_IDs carry multiple assessed sub-structures; "
            f"{len(conflicting)} of them have conflicting part-labels "
            f"(ids: {sorted(conflicting)})",
            multi_part_build_ids=len(multi),
            conflicting_build_ids=sorted(conflicting),
        )
    )

    # Perimeter: single incident, valid geometry, plausible area.
    perimeter = json.loads(
        (PACK_DIR / "perimeter" / "marshall_wfigs_perimeter.geojson").read_text(encoding="utf-8")
    )["features"]
    geoms = [shape(f["geometry"]) for f in perimeter]
    invalid = sum(1 for g in geoms if not g.is_valid)
    results.append(
        gate(
            "G3_perimeter",
            "PASS" if len(perimeter) >= 1 and all(not g.is_empty for g in geoms) else "FAIL",
            f"{len(perimeter)} feature(s); {invalid} OGC-invalid (invalidity is WARN-level, "
            "matching verify.py's calibrated stance)",
            features=len(perimeter),
            ogc_invalid=invalid,
        )
    )

    # Footprints: geometry types, leakage tokens, count sanity.
    footprints = json.loads(
        (PACK_DIR / "footprints" / "marshall_footprints_prefire.geojson").read_text(
            encoding="utf-8"
        )
    )["features"]
    kinds = {f["geometry"]["type"] for f in footprints}
    fields = sorted({k for f in footprints[:1000] for k in (f.get("properties") or {})})
    leaky = [
        f for f in fields if any(token in f.lower() for token in POST_FIRE_FIELD_TOKENS)
    ]
    results.append(
        gate(
            "G3_footprints",
            "PASS"
            if footprints and kinds <= {"Polygon", "MultiPolygon"} and not leaky
            else "FAIL",
            f"{len(footprints)} pre-fire footprints; geometry types {sorted(kinds)}; "
            f"post-fire schema tokens {leaky or 'none'}",
            features=len(footprints),
        )
    )

    # Rasters: CRS present, bbox coverage, plausible value ranges.
    raster_specs = {
        "rasters/marshall_dem_3dep.tif": ("dem", DEM_PLAUSIBLE_M),
        "rasters/marshall_tree_canopy_cover.tif": ("canopy", (0.0, 100.0)),
        "rasters/marshall_fbfm40_lf2016.tif": ("fbfm40", (-9999.0, 300.0)),
        "rasters/marshall_ndvi_pre.tif": ("ndvi", (-1.0, 1.0)),
        "rasters/marshall_wrc2024_bp.tif": ("wrc_bp", (0.0, 65535.0)),
        "rasters/marshall_wrc2024_rps.tif": ("wrc_rps", (0.0, 65535.0)),
    }
    for rel, (label, (lo, hi)) in raster_specs.items():
        report = _raster_report(PACK_DIR / rel)
        covers = (
            report["bounds_wgs84"][0] <= BBOX[0] + 1e-3
            and report["bounds_wgs84"][1] <= BBOX[1] + 1e-3
            and report["bounds_wgs84"][2] >= BBOX[2] - 1e-3
            and report["bounds_wgs84"][3] >= BBOX[3] - 1e-3
        )
        in_range = lo <= report["min"] and report["max"] <= hi
        results.append(
            gate(
                f"G3_raster_{label}",
                "PASS" if covers and in_range and report["crs"] != "None" else "FAIL",
                f"crs {report['crs']}; dtype {report['dtype']}; covers bbox {covers}; "
                f"values [{report['min']:.2f}, {report['max']:.2f}] within plausible "
                f"[{lo}, {hi}]: {in_range}; nodata {report['nodata_fraction']:.2%}",
                **report,
            )
        )


def _manifest_entries() -> dict[str, str]:
    entries: dict[str, str] = {}
    for line in (PACK_DIR / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(maxsplit=1)
            entries[rel.strip()] = digest
    return entries


def gate_g4(results: list[dict[str, Any]]) -> str:
    manifest_path = PACK_DIR / "MANIFEST.sha256"
    entries = _manifest_entries()
    mismatched = []
    missing = []
    for rel, digest in sorted(entries.items()):
        path = REPO_ROOT / rel
        if not path.is_file():
            missing.append(rel)
        elif receipts.sha256_file(path) != digest:
            mismatched.append(rel)
    results.append(
        gate(
            "G4_manifest",
            "PASS" if not mismatched and not missing else "FAIL",
            f"{len(entries)} manifest entries; {len(missing)} missing; "
            f"{len(mismatched)} hash mismatches",
            entries=len(entries),
            missing=missing,
            mismatched=mismatched,
        )
    )
    return receipts.sha256_file(manifest_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "marshall2021 pack acceptance gates (prereg W1-04 §1.4, G1-G4) -- "
            "data quality only, run after lock_pack against the locked event "
            "pack. Writes a receipt binding the pack manifest hash. No score, "
            "no blend, no AUC: the pre-registered enrichment analysis is "
            "post-bridge and needs the founder's signed result-claiming PR."
        )
    )
    parser.parse_args(argv)

    manifest_path = PACK_DIR / "MANIFEST.sha256"
    if not manifest_path.is_file():
        print(
            f"REFUSED: no locked marshall2021 pack manifest at {manifest_path} -- "
            "run scripts/run_plan.py + lock_pack first",
            file=sys.stderr,
        )
        return 2
    absent = [rel for rel in _manifest_entries() if not (REPO_ROOT / rel).is_file()]
    if absent:
        print(
            f"REFUSED: {len(absent)} of {len(_manifest_entries())} manifest-listed pack "
            f"files are absent under {PACK_DIR} (locked data is not committed to git; "
            f"restore the pack before running gates). First missing: {absent[0]}",
            file=sys.stderr,
        )
        return 2

    results: list[dict[str, Any]] = []
    gate_g1(results)
    gate_g2(results)
    gate_g3(results)
    manifest_sha256 = gate_g4(results)

    deciding = [r for r in results if r["status"] in ("PASS", "FAIL")]
    all_pass = all(r["status"] == "PASS" for r in deciding)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    receipt_path = REPO_ROOT / "receipts" / "runs" / f"marshall2021_pack_gates_{stamp}" / "receipt.json"
    receipts.write_receipt(
        receipt_path,
        {
            "kind": "pack_acceptance_gates",
            "schema": "pack_acceptance_gates_v1",
            "generated_at": receipts.generated_at(),
            "git_commit": receipts.git_commit(),
            "command": receipts.command_line(),
            "environment": receipts.environment_fingerprint(),
            "event": "marshall2021",
            "prereg": "prereg-w1-fourth-fire-w5-next-receipt-2026-07-07 (W1-04 §1.4)",
            "pack_manifest": "data/events/marshall2021/MANIFEST.sha256",
            "pack_manifest_sha256": manifest_sha256,
            "scope_note": (
                "Data-quality gates only. The enrichment analysis (AUC deltas, "
                "blends) is pre-registered as post-bridge and is NOT run here."
            ),
            "gates": results,
            "all_deciding_gates_pass": all_pass,
        },
    )
    for r in results:
        print(f"[{r['status']:6s}] {r['gate']}: {r['detail']}")
    print(f"\nreceipt: {receipt_path}")
    print(f"all deciding gates pass: {all_pass}")
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
