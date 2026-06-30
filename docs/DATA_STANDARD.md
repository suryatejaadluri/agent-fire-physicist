# DATA_STANDARD.md — acquiring and verifying data (canonical)

No dataset is used for modeling, scoring, or validation until it has passed this standard and been
**locked** with a provenance manifest. This is the data-integrity gate (loop 014). The GIS Specialist
enforces it with the `cross-check-audit` / `data-quality-check` / `data-validation` skills; CI runs the
GIS cross-check audit. "It downloaded fine" is not verification.

## Principles

1. **Provenance or it doesn't exist.** Every dataset has a manifest recording where it came from,
   when, and what it is (see schema below). A dataset without a manifest is unverified.
2. **Raw is immutable.** Downloads land in `data/raw/<source>/` and are never edited in place.
   Cleaning/reprojection produces new files in `data/processed/`. Never model on `data/raw`.
3. **One canonical CRS: EPSG:4326** for stored vector/tabular lat-lon; reproject explicitly and record
   it. Any file with no CRS set is a FAIL.
4. **Verify before lock, lock before use.** A dataset is `locked` only after `verify` returns no
   CRITICAL findings and the manifest is written. Modeling code reads only locked datasets.
5. **Coverage is a number, not a vibe.** Record the % of target buildings/area each dataset covers.
   Below the documented threshold ⇒ WARNING the modeling layer must handle explicitly (no silent
   dropping).
6. **No silent truncation.** If rows/features are dropped in cleaning, the manifest records how many
   and why.

## The acquire → verify → lock workflow

1. **Acquire** — use a download script under `scripts/` (e.g. `download_dem_3dep.py`,
   `download_ndvi.py`, `download_osm.py`, `fetch_irwin_campfire.py`). Output to `data/raw/<source>/`.
   New sources add a script that records the source URL(s) and parameters.
2. **Verify** — run the standard verifier (`scripts/acquire_verify.py`, built in Layer 1) which runs
   the full battery below and writes the manifest. It exits non-zero on any CRITICAL finding.
3. **Lock** — on a clean verify, write `data/processed/<dataset>/MANIFEST.json` and treat the files as
   read-only inputs. Record the dataset in `DATA_QUALITY_REPORT.md`.

## Verification battery (every dataset)

- **CRS** — present and equals EPSG:4326 for stored lat-lon; reprojection round-trips cleanly. (reuse
  `scripts/data_quality_audit.py::audit_crs_consistency`.)
- **Geometry validity** — `shapely` `is_valid` on all features; 0 invalid (or all repaired + recorded).
- **Spatial extent** — bounds inside the expected AOI; report min/max lon-lat.
- **Nulls** — per-column null %; columns above the documented threshold flagged.
- **Duplicates** — no duplicate geometries / duplicate keys (e.g. APN) unless expected + recorded.
- **Coverage** — % of target buildings/area the dataset covers vs the primary parcel set.
- **Raster (if any)** — CRS, nodata handling, resolution, % of buildings with valid pixels.
- **Checksum** — SHA-256 of each raw file, recorded in the manifest (immutability + reproducibility).
- **Ground-truth integrity** — for label data, class distribution recorded; no leakage of label-derived
  fields into features.

## Provenance manifest schema (`MANIFEST.json`)

```json
{
  "dataset": "camp_fire_clean",
  "source": "CAL FIRE DINS / IRWIN",
  "source_urls": ["https://..."],
  "acquired_utc": "2026-06-30T00:00:00Z",
  "acquired_by": "download_script_or_agent",
  "files": [{"path": "data/raw/.../x.tif", "sha256": "...", "bytes": 0}],
  "crs": "EPSG:4326",
  "bounds": {"min_lon": 0, "min_lat": 0, "max_lon": 0, "max_lat": 0},
  "feature_count": 0,
  "coverage_pct": 0.0,
  "rows_dropped": {"count": 0, "reason": ""},
  "verify": {"status": "pass|warn|fail", "critical": 0, "warnings": [], "report_path": ""},
  "locked": true,
  "license": "..."
}
```

## Terminal states

- `pass` — 0 CRITICAL, manifest written, dataset locked.
- `warn` — usable with documented caveats the modeling layer must handle explicitly.
- `fail` — CRITICAL finding (no CRS, invalid geometry, wrong extent, missing source); NOT usable,
  NOT locked. Fix and re-verify; never model on it.
