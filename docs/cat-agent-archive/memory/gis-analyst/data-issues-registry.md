# GIS Analyst — Data Issues Registry

**Last Updated:** 2026-02-10 (Data Cleaning Session)

## Resolved Issues

### ISSUE-001: Mixed Coordinate Reference Systems [RESOLVED]
- **Severity:** Critical
- **Files Affected:** camp_fire_dins.csv, camp_fire_no_damage.csv, camp_fire_full_with_addresses.csv
- **Description:** Three different CRS across files, with mislabeled column names
- **Resolution (2026-02-10):**
  - `camp_fire_full_with_addresses.csv`: Latitude/Longitude = EPSG:4326 (WGS84); x/y = EPSG:3310 (NAD83 CA Albers)
  - `camp_fire_dins.csv`: longitude/latitude columns = EPSG:3857 (Web Mercator) — **MISLABELED**
  - `camp_fire_no_damage.csv`: longitude/latitude columns = EPSG:3310 (NAD83 CA Albers) — **MISLABELED**
  - All confirmed by converting to WGS84 and verifying 100% of points land in Paradise, CA area
  - EPSG:3310 was identified by using the full file as a Rosetta Stone (has both WGS84 and projected coords)
- **Status:** RESOLVED

### ISSUE-002: FEMA Data Not Joinable to Buildings [RESOLVED — DOCUMENTED LIMITATION]
- **Severity:** High
- **Files Affected:** camp_fire_housing_assistance.csv, camp_fire_fema_butte_only.csv, camp_fire_full_with_addresses.csv
- **Description:** FEMA payout data is aggregated by city+zip code (479 rows across ALL of CA). Building file Zip Code column is 99.9% null. No building-level join is possible.
- **Resolution (2026-02-10):**
  - FEMA data granularity: city + zipCode (not per-building)
  - Housing assistance file: 479 rows, 377 unique zip codes, 294 unique cities (spans all CA, not just Paradise)
  - Butte County subset: 42 rows, 35 unique zips, only 2 rows for Paradise proper
  - Building file Zip Code: 99.9% null (only 29 non-null values, and those are wrong zips like 96085/96050)
  - Building file * City: 7.0% null, but does have cities like "Paradise Northwest B", "Magalia", etc. — different naming from FEMA
  - **Conclusion: FEMA data cannot be joined to buildings. Use only for high-level reasonableness checks.**
  - For future: could spatially join buildings to zip code polygons using geocoded zip boundaries
- **Status:** RESOLVED (documented as permanent limitation)

### ISSUE-003: GeoJSON Files CRS Not Verified [RESOLVED]
- **Severity:** Medium
- **Files Affected:** All GeoJSON files
- **Resolution (2026-02-10):** ALL GeoJSON files are EPSG:4326 (WGS84), consistent with RFC 7946 spec.
  - `camp_fire_perimeter.geojson` (docs/): WGS84, 1 MultiPolygon, CAMP FIRE ONLY (153,336 acres) — **USE THIS**
  - `camp_fire_2018_perimeter.geojson` (sprint2/): WGS84, 36 features — contains ALL fires with "camp" in name (Camp 8, Camp Two, CABIN CAMP, Winter Camp, Camp Creek, INDIAN CAMP, and CAMP). **Filter carefully!**
  - `camp_fire_final.geojson`: WGS84, 1 MultiPolygon, Camp Fire perimeter (153,438 acres)
  - `camp_fire_area_buildings.geojson`: WGS84, 4,634 building footprint polygons (from OSM)
  - `affected_buildings.geojson`: WGS84, 1,598 buildings with in_fire_perimeter=True
- **Status:** RESOLVED

### ISSUE-004: camp_fire_no_damage.csv Coordinate System Unknown [RESOLVED — MERGED INTO ISSUE-001]
- **Severity:** High
- **Files Affected:** camp_fire_no_damage.csv
- **Resolution (2026-02-10):** CRS confirmed as EPSG:3310 (NAD83 California Albers).
  - Coordinates (x: ~-137,706, y: ~194,780) are in meters, Albers projection
  - 100% of converted points land in Paradise, CA area
  - Identified by cross-referencing with full_with_addresses.csv x/y columns (same CRS)
- **Status:** RESOLVED (merged into ISSUE-001)

### ISSUE-005: Happy Camp Complex Buildings Mixed into Camp Fire Data [RESOLVED]
- **Severity:** Medium
- **Files Affected:** camp_fire_full_with_addresses.csv
- **Description:** 29 buildings from the "Happy Camp Complex" fire (Siskiyou County) mixed into the Camp Fire dataset.
- **Resolution (2026-02-10):** Removed 29 buildings by filtering on `* Incident Name == "Happy Camp Complex"` AND coordinate outliers (lat>40 or lat<39.5). Both methods identified the same 29 buildings. Clean file: `camp_fire_clean.csv` (23,624 rows).
- **Status:** RESOLVED

### ISSUE-006: Damage Label Inconsistencies Between Files [RESOLVED]
- **Severity:** Medium
- **Files Affected:** camp_fire_dins.csv, camp_fire_no_damage.csv, camp_fire_full_with_addresses.csv
- **Description:** Same damage categories had different label strings across files.
- **Resolution (2026-02-10):** Clean file adds standardized `damage_score` column (0-4 numeric) and `is_destroyed` binary column. All labels mapped successfully.
- **Status:** RESOLVED

### ISSUE-007: Year Built Anomalies (823 buildings with Year=0) [RESOLVED]
- **Severity:** Low
- **Files Affected:** camp_fire_full_with_addresses.csv
- **Description:** 823 buildings with Year Built = 0, 4 with Year Built = 1.
- **Resolution (2026-02-10):** Set 827 values to NaN in clean file. 96.4% of buildings now have valid year_built (range 1543-2018, median 1974).
- **Status:** RESOLVED

## Open Issues

### ISSUE-008: GlobalIDs Are Not Joinable Across Files
- **Severity:** Medium
- **Files Affected:** camp_fire_dins.csv, camp_fire_no_damage.csv, camp_fire_full_with_addresses.csv
- **Description:** All three files have GlobalID columns but use completely different UUID values. Zero overlap between any pair of files.
- **Impact:** Cannot join files using GlobalID. Must rely on spatial proximity matching or coordinate conversion + matching.
- **Status:** Open
- **Recommended Fix:** For dins<->full matching: convert dins Web Mercator to WGS84, then spatial nearest-neighbor join. Row count difference is only 25, so most should match.

### ISSUE-009: Building Footprint GeoJSON Has Only 20% Coverage
- **Severity:** Low
- **Files Affected:** camp_fire_area_buildings.geojson
- **Description:** OSM building footprints contain only 4,634 buildings vs 23,653 in the DINS CSV data. That's only ~20% coverage.
- **Impact:** Cannot use building footprint polygons for comprehensive spatial analysis. Will need to use DINS point locations instead.
- **Status:** Open (informational — no fix needed, just use point data)

### ISSUE-010: Zip Code Column 99.9% Null
- **Severity:** Low
- **Files Affected:** camp_fire_full_with_addresses.csv
- **Description:** Zip Code column has 23,624 nulls (99.9%). The 29 non-null values contain incorrect zip codes (96085, 96050, 0) that don't match Paradise area.
- **Impact:** Cannot use Zip Code for any analysis or FEMA joining.
- **Status:** Open (informational — use City column or spatial join to zip boundaries instead)

### ISSUE-011: Eaves Data 25% Unknown
- **Severity:** Low
- **Files Affected:** camp_fire_full_with_addresses.csv
- **Description:** Eaves column has 5,927 "Unknown" values (25.1%), the highest missing rate among building features.
- **Impact:** Eaves are a key fire vulnerability factor. Missing data reduces model accuracy.
- **Status:** Open
- **Recommended Fix:** Consider using eaves as an optional feature or impute based on structure type and year built

### ISSUE-012: GIS Wind Tool Fails with File Path [RESOLVED — DOCUMENTED]
- **Severity:** High
- **Files Affected:** geoai-triage/src/tools/gis_tools.py
- **Description:** compute_wind_exposure() expects weather_data_path to be a DIRECTORY (data/raw/camp_fire_weather/), not a file. When passed a JSON file path, _load_hrrr_wind tries pd.read_csv() on it and fails silently, returning all-None wind values.
- **Impact:** All 5 wind features return None if called with wrong path type.
- **Status:** RESOLVED (documented — pass directory path, not file path)
- **Resolution (2026-04-09):** The correct path is `data/raw/camp_fire_weather/` (directory). The function navigates to `external/hrrr/hrrr_campfire_wind_analysis.csv` from there.

### ISSUE-013: DEM (10m) Missing 495 Edge Buildings [OPEN]
- **Severity:** Medium
- **Files Affected:** geoai-triage/data/external/dem/camp_fire_dem_10m.tif
- **Description:** DEM bounds (-121.70 to -121.30, 39.65 to 39.85) do not fully cover the Camp Fire DINS extent. 495 buildings (2.1%) at western/eastern edges get None for terrain features.
- **Impact:** Terrain risk returns None for 2.1% of buildings.
- **Status:** Open
- **Recommended Fix:** Fallback to paradise_dem_3dep.tif (100% coverage, ~30m res) for buildings outside the 10m DEM extent.

### ISSUE-014: MTBS Burn Severity Only 81.7% Coverage [OPEN]
- **Severity:** Medium
- **Files Affected:** geoai-triage/data/external/mtbs/camp_fire_2018_burn_severity.tif, dins_with_burn_severity.csv
- **Description:** 4,338 buildings (18.3%) have burn severity = -1 (no data). The raster footprint is smaller than the full fire area.
- **Impact:** Burn severity is unavailable for nearly 1 in 5 buildings.
- **Status:** Open (acceptable — burn severity is supplementary, not a primary GIS tool feature)

### ISSUE-015: Invalid Geometries in Vector Files [RESOLVED]
- **Severity:** Medium
- **Files Affected:** camp_fire_2018_perimeter.geojson (8 invalid), butte_county_parcels.geojson (44 invalid)
- **Description:** Self-intersecting or otherwise invalid polygon geometries.
- **Resolution (2026-04-09):** Applied buffer(0) fix to all invalid geometries. Both files now have 0 invalid geometries. Files saved in-place on Mac Mini.

### ISSUE-016: MTBS CRS Has No Standard EPSG Code [OPEN]
- **Severity:** Low
- **Files Affected:** camp_fire_2018_burn_severity.tif, camp_fire_severity.tif
- **Description:** CRS is ESRI:102039 (USA Contiguous Albers Equal Area Conic). No standard EPSG code — rasterio reports EPSG as None.
- **Impact:** Requires special handling when transforming coordinates for raster queries. pyproj can handle ESRI:102039 but some tools may not.
- **Status:** Open (informational)

### ISSUE-017: NSI Match Only 46.6% Coverage [OPEN]
- **Severity:** Medium
- **Files Affected:** dins_nsi_matched.csv, camp_fire_nsi.csv
- **Description:** Only 10,998 of 23,624 DINS buildings (46.6%) got an NSI match within 50m. NSI has 81,108 records in the area but uses census-block-level placement, not actual building locations. The remaining 53.4% of DINS buildings have no NSI enrichment.
- **Impact:** Construction material, foundation type, stories, sqft, and replacement value are unavailable for >half of buildings. The GIS tool returns None for NSI fields on unmatched buildings.
- **Status:** Open (acceptable for MVP -- NSI enrichment is supplementary, not primary)
- **Recommended Fix:** Could try larger match radius (100m) but would increase false matches. Better approach: use Microsoft Building Footprints as an intermediary spatial join layer.

### ISSUE-018: NSI Many-to-One Match Creates Duplicate Attributes [OPEN]
- **Severity:** Medium
- **Files Affected:** dins_nsi_matched.csv
- **Description:** Only 5,133 unique NSI records matched to 10,998 DINS buildings. Mean 2.1 DINS buildings per NSI record. 227 NSI records matched to 6+ DINS buildings (max 19). This happens because NSI places one point per census block, and multiple DINS buildings near that point all match to it.
- **Impact:** Multiple distinct buildings (e.g., a house, a shed, and a mobile home) get the same NSI attributes. A mobile home may be tagged as Steel/5-story if the nearest NSI point represents an apartment complex.
- **Status:** Open
- **Recommended Fix:** Filter suspicious matches: if DINS structure_type is "Mobile Home" but NSI says >2 stories or Steel, flag as unreliable. 339 mobile home records affected.

### ISSUE-019: NSI Stories Outliers (max 205) [OPEN]
- **Severity:** Low
- **Files Affected:** camp_fire_nsi.csv, dins_nsi_matched.csv
- **Description:** NSI num_story has values up to 205. In the matched file, 619 records (5.6%) have >3 stories, 264 have >5 stories, 58 have >10 stories. Paradise is predominantly 1-2 story residential -- multi-story records are either commercial buildings or NSI data errors.
- **Impact:** Stories values >3 for residential buildings are almost certainly wrong matches. Could mislead the vulnerability model.
- **Status:** Open
- **Recommended Fix:** Cap num_stories at 3 for residential occupancy types (RES1-*). Flag >3 story matches on SFR/mobile homes as unreliable.

### ISSUE-020: NSI val_struct = 0 for 42 Matched Buildings [OPEN]
- **Severity:** Low
- **Files Affected:** dins_nsi_matched.csv
- **Description:** 42 matched records have val_struct = 0 (zero replacement value).
- **Impact:** Minor -- only 0.4% of matches. Should be treated as null in downstream analysis.
- **Status:** Open (informational)

### ISSUE-021: APN Format Mismatch Between DINS and Parcels [OPEN — WORKAROUND]
- **Severity:** Medium
- **Files Affected:** camp_fire_clean.csv, butte_county_parcels.geojson
- **Description:** DINS APN format is XXX-XXX-XXX-XXX (15 chars, 4 segments). Parcel APN format is XXX-XXX-XXX (11 chars, 3 segments). Direct string match yields 0%. The 4th DINS segment is a sub-parcel unit number (usually "000").
- **Impact:** Cannot do simple string join on APN without normalization.
- **Status:** Open — Workaround exists
- **Workaround:** Strip trailing "-000" from DINS APN (or match on first 3 segments). Achieves 98.1% match rate. `normalize_apn()` in `src/validation/parcel_matching.py` implements this.

### ISSUE-022: Address Matching Between DINS and Parcels is Broken (0%) [OPEN]
- **Severity:** High
- **Files Affected:** camp_fire_clean.csv (site_address), butte_county_parcels.geojson (SITE_ADDR)
- **Description:** DINS site_address format is "1400 KILCREASE CIR PARADISE CA 95969" (full address with city/state/zip). Parcel SITE_ADDR format is "227 COHASSET LOOP" (street-only, no city/state/zip). 0% direct match even after normalization.
- **Impact:** Cannot link buildings to external address-based databases (insurance, utilities, permits) without fixing this.
- **Status:** Open
- **Recommended Fix:** Parse both fields with `usaddress` Python library to extract components (number, street_name, street_type), then match on (number + normalized_street_name). This should recover most matches.

### ISSUE-023: Spatial Join Boundary Duplicates (59% inflation) [OPEN]
- **Severity:** Medium
- **Files Affected:** DINS points + butte_county_parcels.geojson
- **Description:** Point-in-polygon spatial join creates 37,548 results for 23,624 DINS buildings (59% inflation) because points near parcel boundaries match multiple polygons.
- **Impact:** Any aggregation or counting based on spatial join results will be inflated.
- **Status:** Open
- **Recommended Fix:** De-duplicate by preferring the parcel whose APN matches the DINS APN field. Where APN agrees, keep that match; where no APN, keep the parcel with greatest overlap.

### ISSUE-024: MS Footprint Many-to-One Problem (55.6%) [OPEN]
- **Severity:** Medium
- **Files Affected:** microsoft_buildings/camp_fire_buildings.geojson, camp_fire_clean.csv
- **Description:** 55.6% of matched MS footprints serve multiple DINS buildings. Max: 40 DINS per one MS footprint. Only 8,507 unique footprints matched for 22,436 DINS records within 100m.
- **Impact:** Cannot reliably determine which specific footprint corresponds to which DINS record. Square footage and building outline attribution is unreliable.
- **Status:** Open
- **Recommended Fix:** Use parcel-constrained matching: match DINS to footprints only within the same parcel polygon. This eliminates cross-parcel false matches.

## Issue Template
```
### ISSUE-XXX: Title
- **Severity:** Critical/High/Medium/Low
- **Files Affected:** file1.csv, file2.geojson
- **Description:** What's wrong
- **Impact:** How it affects analysis
- **Status:** Open/In Progress/Resolved/Workaround
- **Resolution:** How it was fixed (if resolved)
```
