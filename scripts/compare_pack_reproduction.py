#!/usr/bin/env python3
"""Compare a staged plan run against a committed manifest — the P1 proof lane.

ADR-002 decision 5: the new machinery must reproduce a pack we already trust
before it may produce a new one. This script is the honest comparator:

* The committed manifest (e.g. ``data/MANIFEST-la2025.sha256``) is the truth.
  Its legacy paths are mapped to event-pack layout through ``src.data_paths``
  (the same mapping ``scripts/migrate_data_events.py`` applies), so the
  comparison works against both the legacy and migrated local data layouts.
* ``--reference-root`` names a data root holding the committed bytes; every
  reference file is re-verified against the manifest hash BEFORE it is used
  as comparison evidence — an unverified reference is refused.
* Every file is classified, none smoothed over:
    - ``byte_identical``          — staged sha256 equals the manifest sha256.
    - ``identical_modulo_volatile`` — JSON whose only differences are the
      declared volatile report fields (retrieval timestamps and the legacy
      script's report keys); the exact differing keys are listed.
    - ``drifted``                 — real content differences; evidence attached.
    - ``not_reproduced``          — manifest entries the plan deliberately does
      not produce (the legacy run-log artifacts) or that the run left unfilled.

Exit code 0 means every manifest entry is byte_identical or
identical_modulo_volatile or an explained legacy artifact; anything drifted or
missing exits 1 so a pipeline cannot quietly bless a bad reproduction.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from src.data_paths import classify_event  # noqa: E402

# Keys inside GeoJSON "metadata" that the legacy script wrote as run-report
# narration rather than upstream content. retrieved_at is a retrieval
# timestamp (now receipt-side); the others are la_fires.py report fields.
VOLATILE_METADATA_KEYS = ("retrieved_at", "canonical_source", "fallback", "frap_query")

# Legacy run-log artifacts: produced by la_fires.py as script output, replaced
# in the plan lane by receipts. They are reported, never silently dropped.
LEGACY_RUN_LOG_SUFFIXES = ("_acquisition_report.json", "_acquisition_summary.json")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_manifest(path: Path) -> list[tuple[str, str]]:
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, rel = line.split(maxsplit=1)
            entries.append((digest, rel.strip()))
    return entries


def strip_volatile(data: Any) -> tuple[Any, list[str]]:
    """Remove declared volatile metadata keys; report exactly what was removed."""

    removed: list[str] = []
    if isinstance(data, dict) and isinstance(data.get("metadata"), dict):
        metadata = dict(data["metadata"])
        for key in VOLATILE_METADATA_KEYS:
            if key in metadata:
                metadata.pop(key)
                removed.append(f"metadata.{key}")
        data = {**data, "metadata": metadata}
    return data, removed


def diff_evidence(reference: Any, fetched: Any) -> dict[str, Any]:
    """Small, honest evidence block for a real JSON drift."""

    evidence: dict[str, Any] = {}
    if isinstance(reference, dict) and isinstance(fetched, dict):
        ref_features = reference.get("features")
        new_features = fetched.get("features")
        if isinstance(ref_features, list) and isinstance(new_features, list):
            evidence["reference_features"] = len(ref_features)
            evidence["fetched_features"] = len(new_features)
        ref_meta = reference.get("metadata") or {}
        new_meta = fetched.get("metadata") or {}
        meta_diff = sorted(
            key
            for key in set(ref_meta) | set(new_meta)
            if ref_meta.get(key) != new_meta.get(key)
        )
        if meta_diff:
            evidence["metadata_keys_differing"] = meta_diff
        top_diff = sorted(
            key
            for key in set(reference) | set(fetched)
            if key not in ("features", "metadata") and reference.get(key) != fetched.get(key)
        )
        if top_diff:
            evidence["top_level_keys_differing"] = top_diff
    return evidence


def raster_evidence(reference: Path, fetched: Path) -> dict[str, Any]:
    import numpy as np
    import rasterio

    evidence: dict[str, Any] = {}
    with rasterio.open(reference) as ref, rasterio.open(fetched) as new:
        evidence["reference"] = {
            "crs": str(ref.crs), "dtype": ref.dtypes[0], "shape": list(ref.shape),
            "bounds": list(ref.bounds),
        }
        evidence["fetched"] = {
            "crs": str(new.crs), "dtype": new.dtypes[0], "shape": list(new.shape),
            "bounds": list(new.bounds),
        }
        if ref.shape == new.shape and ref.dtypes[0] == new.dtypes[0]:
            a = ref.read(1)
            b = new.read(1)
            differing = int(np.count_nonzero(a != b))
            evidence["pixels_differing"] = differing
            evidence["pixels_total"] = int(a.size)
    return evidence


def classify(
    rel_path: str,
    manifest_sha: str,
    staged_root: Path,
    reference_root: Path,
) -> dict[str, Any]:
    event, pack_rel = classify_event(rel_path)
    row: dict[str, Any] = {
        "manifest_path": rel_path,
        "pack_relpath": pack_rel,
        "manifest_sha256": manifest_sha,
    }

    # The reference root may hold either layout: event packs (the migrated
    # canonical store) or the legacy flat tree — same resolution order as
    # src.data_paths.resolve_data_path.
    candidates = [
        reference_root / "data" / "events" / event / pack_rel,
        reference_root / rel_path,
    ]
    reference = next((c for c in candidates if c.is_file()), None)
    if reference is None:
        row["status"] = "error"
        row["evidence"] = f"reference bytes missing at any of {[str(c) for c in candidates]}"
        return row
    reference_sha = sha256_file(reference)
    if reference_sha != manifest_sha:
        row["status"] = "error"
        row["evidence"] = (
            f"reference root fails manifest verification: {reference} is {reference_sha}, "
            f"manifest says {manifest_sha} — refusing to use it as comparison evidence"
        )
        return row

    staged = staged_root / pack_rel
    if not staged.is_file():
        if rel_path.endswith(LEGACY_RUN_LOG_SUFFIXES):
            row["status"] = "not_reproduced"
            row["evidence"] = (
                "legacy run-log artifact of scripts/acquire/la_fires.py (script narration, "
                "not upstream data); the plan lane replaces it with receipts"
            )
        else:
            row["status"] = "not_reproduced"
            row["evidence"] = f"no staged file at {staged} (unfilled or missing from the plan)"
        return row

    staged_sha = sha256_file(staged)
    row["staged_sha256"] = staged_sha
    if staged_sha == manifest_sha:
        row["status"] = "byte_identical"
        return row

    if staged.suffix.lower() in (".json", ".geojson"):
        reference_data = json.loads(reference.read_text(encoding="utf-8"))
        staged_data = json.loads(staged.read_text(encoding="utf-8"))
        ref_stripped, ref_removed = strip_volatile(reference_data)
        new_stripped, new_removed = strip_volatile(staged_data)
        if ref_stripped == new_stripped:
            row["status"] = "identical_modulo_volatile"
            row["evidence"] = {
                "volatile_keys_removed_reference": ref_removed,
                "volatile_keys_removed_staged": new_removed,
            }
        else:
            row["status"] = "drifted"
            row["evidence"] = diff_evidence(ref_stripped, new_stripped)
    elif staged.suffix.lower() in (".tif", ".tiff"):
        row["status"] = "drifted"
        row["evidence"] = raster_evidence(reference, staged)
    else:
        row["status"] = "drifted"
        row["evidence"] = {
            "reference_bytes": reference.stat().st_size,
            "staged_bytes": staged.stat().st_size,
        }
    return row


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="Committed manifest (truth).")
    parser.add_argument("--staging", type=Path, required=True, help="Staged plan-run directory.")
    parser.add_argument(
        "--reference-root",
        type=Path,
        required=True,
        help="Data root holding the committed bytes (verified against the manifest before use).",
    )
    parser.add_argument("--out", type=Path, default=None, help="Write the proof table JSON here.")
    args = parser.parse_args(argv)

    rows = [
        classify(rel, digest, args.staging, args.reference_root)
        for digest, rel in parse_manifest(args.manifest)
    ]
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1

    table = {
        "kind": "pack_reproduction_proof",
        "manifest": str(args.manifest),
        "manifest_sha256": sha256_file(args.manifest),
        "staging": str(args.staging),
        "reference_root": str(args.reference_root),
        "counts": counts,
        "rows": rows,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(table, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    print(json.dumps(table, indent=2, sort_keys=True))
    acceptable = {"byte_identical", "identical_modulo_volatile", "not_reproduced"}
    bad = [row for row in rows if row["status"] not in acceptable]
    legacy_unexplained = [
        row
        for row in rows
        if row["status"] == "not_reproduced"
        and not row["manifest_path"].endswith(LEGACY_RUN_LOG_SUFFIXES)
    ]
    return 1 if bad or legacy_unexplained else 0


if __name__ == "__main__":
    raise SystemExit(main())
