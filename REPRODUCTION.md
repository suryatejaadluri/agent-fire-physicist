# REPRODUCTION.md — the March 2026 result, reproduced 2026-07-02

## PROVENANCE note

The numbers below are the R0 receipt produced at archive tag `archive/main-20260702`, commit `48719c1`, with the command, environment, and data hashes recorded in this file and `data/MANIFEST.sha256`; the producing script lands in the R3 physics layer, where the frozen benchmark gate will recompute them, and until then these numbers are a receipt, not a gate-verified claim in this clean rebuild PR.

**Data layout note (ADR-001 M2, 2026-07-07):** the data root migrated to event packs. The Camp manifest referenced throughout this document now lives at `data/events/camp2018/MANIFEST.sha256` (entry paths remapped under `data/events/camp2018/`, all 97 file hashes unchanged); `data/MANIFEST.sha256` mentions below are the historical pre-migration receipt. Manifest consumers resolve dual-layout via `src/data_paths.py` (event-pack first, legacy fallback), so the recipe reproduces on both layouts.

## Outcome: REPRODUCED EXACTLY (plan outcome 1)

| Metric | March claim | Reproduced 2026-07-02 |
|---|---|---|
| Overall AUC | 0.739 | **0.739** |
| Edge-zone AUC | 0.827 | **0.827** (n=2541) |
| Spearman | — | +0.334 |
| Top-10% precision | 72.5% (per INSIGHTS_MAR25) | 93.4% on this script's metric definition (2210/2366) |

## Exact recipe
- **Code**: repo `agent-fire-physicist`, commit `48719c1` (main HEAD, "Add test buildings + ground truth + data quality report", 2026-04-16)
- **Command**: `.venv/bin/python scripts/validate_reconstruction.py --config D` (Config D = full vegetation: fuel + canopy + NDVI)
- **Environment**: repo `.venv`, Python 3.11.9, 68 packages — pinned in `requirements.lock` from the R0 `env-freeze-20260702.txt`. Venv launcher shebangs are dead (repo rename); ALWAYS invoke via `.venv/bin/python`, never the bin/ scripts.
- **Data**: all inputs dated 2026-03-03, hashed in `data/MANIFEST.sha256` (copied from the R0 `data-manifest-20260702.sha256`, 97 files). Key inputs:
  - `data/processed/camp_fire_final.geojson` sha256 ee7ee6fb39fb443b4274c66f107e2aab2233af2355160d9864c72c0a684c6098
  - `data/raw/camp_fire_full_with_addresses.csv` sha256 8a657611436cbb6e4a7215837cc4e12e1a9d46b64593bf9eaa9a28c2b8ef3dea
  - rasters: `dem/paradise_dem_3dep.tif`, `landfire/fbfm40.tif`, `nlcd/tree_canopy_cover.tif`, `ndvi/camp_fire_ndvi_pre.tif`
- **One scratch-only shim** (recorded, no physics touched): `_get_raster_paths(download=True->False)` in the scratch copy of `validate_reconstruction.py`, because the March-era downloader helpers (`download_landfire_fbfm40` etc.) were never committed and are lost. Downloads are unnecessary — all rasters exist on disk.
- Run log: `reconstruction-main-configD-20260702.log` (23,653 records; 23,624 parcels within 2 km of perimeter)

## Attribution findings (what "I can't reproduce March" actually was)
1. **The archived repo (`~/Virtual-AI-CAT-Agent`) was NOT the producer.** Its `validate_physics_value_v2.py` runs fine (rerun receipt: `validator-run-20260702.log`) but computes no AUC — it was the earlier "does physics add value at all" check (Spearman 0.182, top-10% 88.8%). The 0.739/0.827 in its docs cite the repo engine.
2. **The producer is `scripts/validate_reconstruction.py` in the repo itself** — pure physics scores, `roc_auc_score(labels, scores)`, NO model fitting. The honest evaluation.
3. **The March commit (74974c2) was incomplete as committed**: it calls `src.data.*` which was not committed until mid-April (d2e0b50 through 48719c1). March ran on uncommitted working files. Main HEAD is the only complete runnable snapshot; the March-era downloader module never made it into git at all.
4. The retraining benchmark (`validate_combined.py:232-275`) is a DIFFERENT script — the Jun 30 "blind benchmark" finding stands for it, but the flagship number never came from it.

## Consequences for the rebuild
- 0.739/0.827 keeps reference status: reproduced from clean code + hashed data + pinned env. No reference change, so no Decision-Gate item.
- R3 ports `validate_reconstruction.py` + the engine from `48719c1` (not from the archive), replaces the lost downloaders with documented manual-provenance instructions, and turns THIS run into the frozen benchmark gate.
- Env risk: only the living `.venv` is known to work; R1's lock file is generated from its freeze, and R3 must prove a fresh env rebuilds to the same numbers (the "reproduces twice from clean checkouts" criterion).
