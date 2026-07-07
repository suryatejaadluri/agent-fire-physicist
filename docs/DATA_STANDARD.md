# DATA_STANDARD.md

This is the R2 data-layer standard for the Fire Physicist clean rebuild. It tells builders and
reviewers what is in `data/`, where it came from, what is locked, and what can never enter the
product as an input.

**Data layout note (ADR-001 M2, 2026-07-07):** the data root migrated to event packs. Every path
below has been swept to its event-pack form — Camp Fire files under `data/events/camp2018/…` and
LA 2025 files under `data/events/la2025/…` — and the per-event manifests now live at
`data/events/camp2018/MANIFEST.sha256` and `data/events/la2025/MANIFEST.sha256` (entry paths
remapped, file hashes unchanged). The curated `data/MANIFEST-r4.sha256` subset keeps its top-level
location with its entries remapped in place. Manifest consumers resolve dual-layout via
`src/data_paths.py` (event-pack first, legacy fallback), so the standard holds on both layouts; the
full pre-migration → current path map is `receipts/RELOCATIONS.md`.

## Locked Data Contract

`data/events/camp2018/MANIFEST.sha256` is the lock. It lists 97 files by relative path and SHA-256 digest. A file is
usable only when `scripts/acquire_verify.py` confirms that every manifest entry exists and hashes to
the recorded digest.

- **Full Mini gate:** `scripts/gate_data_check.sh` runs the full hash check locally against the Mac
  Mini data store.
- **GitHub CI:** structure-only tests parse the manifest and skip full data checks when the large
  local data tree is absent. GitHub runners do not carry the full locked data directory.
- **Quick check:** `scripts/acquire_verify.py --quick` checks existence and non-empty file sizes
  without hashing.
- **Full check:** `scripts/acquire_verify.py` checks existence, non-empty sizes, and SHA-256 for all
  97 files. Any missing, empty, or mismatched file exits non-zero.
- **Manifest-locked outputs:** derived-output helpers, such as road-accessibility feature builders,
  must write to `derived/` or another untracked path by default. They must refuse to overwrite any
  path listed in `data/events/camp2018/MANIFEST.sha256` unless the operator passes an explicit `--update-manifest`
  flag as part of the data-lock procedure.
- **Data-lock procedure:** to replace a locked artifact, first run acquisition helpers without
  `--update-manifest` and write the candidate to an untracked `derived/` path. Review provenance and
  validation evidence, copy the accepted candidate into `data/`, rerun the helper with
  `--update-manifest` only if it must write the locked path directly, recompute
  `data/events/camp2018/MANIFEST.sha256`, run `scripts/gate_data_check.sh`, and include the manifest diff plus
  command output in the PR.

## Leakage Rules

No post-fire field may ever be used as a model, physics-tool, or reasoning-agent input.

- DINS damage fields are post-fire labels. They are evaluation-only.
- DINS construction, inspection, structure-condition, and damage-inspection fields are post-fire
  fields. They are evaluation-only unless a later documented source proves the same information was
  available before ignition.
- Any field derived from damage, inspection outcome, final containment, final burn severity, or
  post-fire imagery is forbidden as an input.
- Product code may use only pre-fire and real-time data available before or during the fire.
- Tests must not make forbidden fields look like valid features. If a test conflicts with this rule,
  the test is wrong.

## Datasets In The Locked Manifest

## LA 2025 Backtest Data Manifest

`data/events/la2025/MANIFEST.sha256` is a separate result-claiming manifest for the January 2025
Palisades and Eaton backtest. It does not replace or unlock `data/events/camp2018/MANIFEST.sha256`, and acquisition
helpers must refuse to overwrite any path locked by the Camp Fire manifest.

- **Output root:** all LA 2025 acquisition outputs must be written under
  `data/events/la2025/`.
- **Verification:** use `scripts/acquire_verify.py --manifest data/events/la2025/MANIFEST.sha256` after
  acquisition. The generic verifier checks hashes for files in this separate manifest without
  changing the Camp Fire lock.
- **Use:** result-claiming validation only. If LA performance is poor, that is the finding; no
  physics, scoring, weight, or feature tuning may be performed against these labels.

### LA 2025 DINS Labels And Building Points

- **Files:** expected under `data/events/la2025/{palisades,eaton}/`, including raw DINS GeoJSON,
  DINS-derived building-point CSVs, acquisition reports, and receipt inputs.
- **Sources:** CAL FIRE public DINS ArcGIS services:
  - Palisades:
    `https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/DINS_2025_Palisades_Public_View/FeatureServer`
  - Eaton:
    `https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/DINS_2025_Eaton_Public_View/FeatureServer`
- **Retrieval date:** recorded at run time in each LA acquisition report and manifest-producing
  summary.
- **Use:** DINS point geometry supplies evaluation building locations. `DAMAGE` is converted only
  after scoring into evaluation labels. `STRUCTURETYPE` and all DINS damage/inspection/construction
  fields are post-fire/evaluation metadata and must not enter engine, feature, scoring, or agent
  input paths.
- **Loader guards:** Palisades and Eaton rows are loaded separately and must pass per-fire WGS84
  bounding-box checks before scoring, so the two fires cannot be silently mixed.

### LA 2025 Fire Perimeters

- **Primary source:** CAL FIRE FRAP California Historic Fire Perimeters:
  `https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services/California_Historic_Fire_Perimeters/FeatureServer/0`
  queried with `FIRE_NAME = 'PALISADES' AND YEAR_ = 2025` and
  `FIRE_NAME = 'EATON' AND YEAR_ = 2025`.
- **Fallback/cross-check source:** LA County dissolved NIFC FIRIS derivative item
  `ad51845ea5fb4eb483bc2a7c38b2370c`:
  `https://services.arcgis.com/RmCCgQtiZLDCtblq/arcgis/rest/services/Palisades_and_Eaton_Dissolved_Fire_Perimeters_as_of_20250121/FeatureServer`.
  LA County metadata says the source was NIFC FIRIS and notes one Eaton record excluded because
  destroyed DINS points were buffered; this fallback must be disclosed if used.
- **Use:** retrospective validation geometry only. Final perimeter is not a live-fire input.

### LA 2025 Physical Rasters

- **DEM:** USGS 3DEP 1/3 arc-second tile from
  `https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/`.
- **LANDFIRE fuel:** LANDFIRE 2024 FBFM40 CONUS ImageServer:
  `https://lfps.usgs.gov/arcgis/rest/services/Landfire_LF2024/LF2024_FBFM40_CONUS/ImageServer`.
- **NLCD canopy:** USFS/NLCD tree canopy cover CONUS ImageServer:
  `https://imagery.geoplatform.gov/iipp/rest/services/Vegetation/USFS_EDW_NLCD_TCC_CONUS/ImageServer`.
- **Pre-fire NDVI:** Sentinel-2 L2A through Microsoft Planetary Computer STAC:
  `https://planetarycomputer.microsoft.com/api/stac/v1`, using pre-ignition scenes before
  2025-01-07.
- **Manual/auth limitations:** if Planetary Computer, LANDFIRE, NLCD, or 3DEP access fails because
  a public service requires interactive auth, is unavailable, or refuses export, the acquisition
  report must record the exact failed source and the validation receipt must list the missing input.
  Missing raster coverage remains missing/nodata and must not be recoded to valid zero.

### CAL FIRE DINS Ground Truth

- **Files:** `data/events/camp2018/raw/camp_fire_full_with_addresses.csv`,
  `data/events/camp2018/raw/camp_fire_dins.csv`, `data/events/camp2018/processed/camp_fire_dins_wgs84.csv`,
  `data/events/camp2018/processed/camp_fire_clean.csv`, and related processed files.
- **Records:** the source DINS table has 23,653 records. The R0 receipt records a 23,624-record
  in-perimeter working set used by the reconstruction run.
- **Known exclusion:** 29 records in the locked raw CSV are from the 2023 Happy Camp Complex in
  Siskiyou County (`* Incident Name = Happy Camp Complex`, `County = Siskiyou`, `* CAL FIRE Unit =
  SKU`). The raw file is not edited. `scripts/acquire_verify.py` reports them and records the R3
  loader exclusion rule: use only Camp / Butte / BTU rows inside the documented Camp Fire bounds.
- **Source/provenance:** CAL FIRE Damage Inspection (DINS) records for the 2018 Camp Fire, preserved
  in the R0 locked data directory and hashed in `data/events/camp2018/MANIFEST.sha256`.
- **Use:** labels and evaluation joins only. Damage classes and DINS post-fire construction or
  inspection fields are forbidden as model/agent inputs.
- **Year Built sentinels:** `Year Built (parcel) = 0` means unknown and appears in 823 rows. Absurd
  values such as `1543` and `1.0` exist and must be treated as data-quality findings, not as real
  construction years.
- **Categorical nulls:** archived feature code used inconsistent directions for categorical-null
  imputation. R3 must make one explicit decision per field family before any model/agent input path
  uses those categories.
- **License notes:** public agency disaster-inspection data; retain source attribution and check
  agency terms before redistribution outside the repo workflow.

### 150-Building Validation Set

- **Files:** `data/events/camp2018/test_buildings_150.csv`, `data/events/camp2018/test_buildings_150_features.json`,
  `data/events/camp2018/ground_truth_150.json`, and NAIP crop metadata under `data/events/camp2018/external/naip/`.
- **Records:** 150 buildings.
- **Source/provenance:** derived validation subset from the Camp Fire locked data, with pre-fire NAIP
  imagery crops and labels for evaluation.
- **Use:** validation and error analysis. Labels are evaluation-only.
- **License notes:** source terms follow the underlying DINS, NAIP, and derived-data constraints.

### Terrain, Fuels, Canopy, And Vegetation Rasters

- **DEM:** `data/events/camp2018/external/dem/paradise_dem_3dep.tif` and
  `data/events/camp2018/external/dem/camp_fire_dem_10m.tif`, sourced from USGS 3DEP elevation tiles.
- **LANDFIRE fuels:** `data/events/camp2018/external/landfire/fbfm40.tif`, sourced from LANDFIRE FBFM40 fuel model
  data.
- **NLCD canopy:** `data/events/camp2018/external/nlcd/tree_canopy_cover.tif`, sourced from NLCD tree canopy cover.
- **NDVI:** `data/events/camp2018/external/ndvi/camp_fire_ndvi_pre.tif`, derived from pre-fire Sentinel-2 L2A scenes
  through Microsoft Planetary Computer.
- **Nodata caveats:** `data/events/camp2018/external/nlcd/tree_canopy_cover.tif` uses `0` as nodata, which is
  conflated with real zero-canopy values for 2,462 buildings in the current locked data. LANDFIRE
  `fbfm40.tif` uses `32767` as nodata. Acquisition code must preserve nodata explicitly; missing
  coverage must never be silently converted to a valid value such as NDVI `0.0`.
- **Use:** pre-fire physical context for exposure and vulnerability tools.
- **License notes:** USGS and NLCD/LANDFIRE public data generally allow broad use with attribution;
  Sentinel/Planetary Computer access follows provider terms.

### Fire Perimeters And Fire Progression

- **Final Camp Fire perimeter:** `data/events/camp2018/processed/camp_fire_final.geojson` is the canonical final
  Camp Fire perimeter for data-layer overlap checks.
- **Legacy broad fire-name extract:** `data/events/camp2018/processed/camp_fire_2018_perimeter.geojson` is a broad
  2018 incident-name extract containing multiple fires whose names include "Camp" or variants. It is
  not the canonical Camp Fire final perimeter and is reported as INFO by the generic bounds audit
  unless a downstream task declares a specific relationship.
- **VIIRS constructed perimeters:** `data/events/camp2018/processed/constructed_perimeter_*_{buffered,convex}.geojson`
  and `data/events/camp2018/processed/viirs_perimeter_analysis_summary.json`.
- **FIRMS hotspot source:** `data/events/camp2018/external/firms/camp_fire_viirs.csv`.
- **IRWIN/NIFC context:** JSON and CSV files under `data/events/camp2018/external/irwin/`.
- **Use:** real-time or historical fire exposure context. Final perimeter is not a live-fire input
  unless the experiment explicitly labels it as retrospective evaluation.
- **License notes:** federal fire data requires source attribution and may have service-specific
  access terms.

### Buildings, Parcels, Roads, Weather, And Reference Layers

- **Buildings/parcels:** Microsoft building footprints and Butte County parcel layers under
  `data/events/camp2018/external/microsoft_buildings/` and `data/events/camp2018/external/butte_county_parcels.geojson`.
- **Road access:** `data/events/camp2018/building_accessibility.json` and OSM-derived road data when present.
- **Weather/wind:** HRRR analysis files under `data/events/camp2018/external/hrrr/` and station/weather files under
  `data/events/camp2018/raw/camp_fire_weather/`.
- **NSI:** National Structure Inventory files under `data/events/camp2018/external/nsi/`.
- **MTBS burn severity:** files under `data/events/camp2018/external/mtbs/`; burn severity is post-fire and
  evaluation-only unless used in a clearly retrospective analysis.
- **Use:** pre-fire or real-time context only where the timestamp/source supports it.
- **License notes:** respect each source license; OSM-derived outputs require OpenStreetMap
  attribution.

## Acquisition Helpers

Acquisition helpers live under `scripts/acquire/`. They were salvaged from `archive/main-20260702`
and updated to derive output paths from the current repo root instead of dead absolute
`/Users/.../geoai-triage` paths.

One archived script, `construct_viirs_perimeters.py`, is quarantined under
`scripts/acquire/quarantine/` because it depends on old `src/tools` physics modules that do not exist
in the clean R2 data layer. It should be restored only when the R3 physics layer ports those tools.

## GIS Cross-Check Audit

`scripts/run_gis_cross_check_audit.py` is the reviewer-facing GIS audit for this data layer. It uses
CRS-aware checks only:

- Raster/vector bounds are compared only after transforming both bounds polygons into a common CRS.
- Ground-truth DINS latitude/longitude points are transformed into each raster's CRS before sampling.
- Full-coverage physical rasters must sample at least 99% of the ground-truth points on-raster.
- Bounds checks use an explicit raster/vector relationship map. Declared flagship raster pairs are
  PASS/FAIL against their documented threshold; pairs with no declared relationship are INFO, never
  PASS.
- The declared bounds relationships cover every flagship raster against the canonical final Camp Fire
  perimeter, the Camp Fire area building layer, and the Microsoft building footprints. The broad
  `camp_fire_2018_perimeter.geojson` incident-name extract is intentionally not an enforced
  relationship target.
- The audit reports nodata hits separately from alignment failures, because nodata can be a real
  layer-quality finding without proving a CRS or extent mismatch.
- A Paradise DEM spot check verifies that a known Paradise point samples to a physically plausible
  elevation of roughly 500-600 meters.

Raw bounds comparisons across different CRSs are invalid. For example, EPSG:5070 raster bounds are
meter coordinates while Camp Fire vector layers are WGS84 longitude/latitude. Comparing those raw
numbers can produce a false 0% overlap even when CRS-aware point sampling proves the layers align.

The enforced flagship raster sampling scope is:

- `data/events/camp2018/external/dem/paradise_dem_3dep.tif`
- `data/events/camp2018/external/landfire/fbfm40.tif`
- `data/events/camp2018/external/ndvi/camp_fire_ndvi_pre.tif`
- `data/events/camp2018/external/nlcd/tree_canopy_cover.tif`

Other manifest rasters are not silently ignored; they are explicitly out of the flagship
point-sampling scope. The NAIP tile
`data/events/camp2018/external/naip/2018_tiles/m_3912112_sw_10_060_20180718_20190209.tif` is a partial imagery
source tile used for crops, not a full-coverage physical raster. MTBS burn-severity rasters are
post-fire evaluation layers, not live-fire input coverage layers. The secondary
`data/events/camp2018/external/dem/camp_fire_dem_10m.tif` acquisition artifact is superseded for the coverage gate by
the working Paradise DEM listed above.

## Builder Rules

- Never edit locked data in place.
- Never commit large raw data files beyond the manifest-approved files already in the PR.
- Update `data/events/camp2018/MANIFEST.sha256` only after a deliberate data-lock procedure and a full Mini-gate run.
- If `scripts/acquire_verify.py` fails, the data layer is not locked.
