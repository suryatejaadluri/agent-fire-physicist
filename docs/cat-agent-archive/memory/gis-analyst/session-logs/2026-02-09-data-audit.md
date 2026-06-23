# GIS Analyst Session Log: Full Data Audit

**Date:** 2026-02-09 (executed 2026-02-10)
**Task:** Resolve all 4 open issues in the data issues registry + comprehensive data quality audit
**Duration:** Full session

## What Was Asked
Resolve ISSUE-001 through ISSUE-004 in the data issues registry:
1. Mixed CRS identification and verification
2. FEMA data joinability investigation
3. GeoJSON CRS verification
4. Comprehensive data quality audit on camp_fire_full_with_addresses.csv

## What Was Found

### ISSUE-001: Mixed CRS — RESOLVED
- **camp_fire_dins.csv**: Confirmed EPSG:3857 (Web Mercator). The "longitude" and "latitude" columns actually contain Web Mercator projected coordinates (values in millions). All 19,558 points convert to Paradise, CA area.
- **camp_fire_no_damage.csv**: Identified as EPSG:3310 (NAD83 California Albers). This was the hardest to crack — standard candidates (EPSG:2225, 26941, 32610) all failed. Solution: used the full_with_addresses.csv file as a Rosetta Stone since it has both WGS84 lat/lon AND x/y columns in the same projection. EPSG:3310 matched with <0.000014 degree error. All 4,070 points convert correctly.
- **camp_fire_full_with_addresses.csv**: Latitude/Longitude columns are EPSG:4326 (WGS84). The x/y columns are EPSG:3310 (confirmed by converting and comparing to Latitude/Longitude).

### ISSUE-002: FEMA Data Joinability — RESOLVED (documented limitation)
- FEMA data is at city+zipCode granularity across ALL of California (479 rows)
- Butte County subset: 42 rows, only 2 for Paradise (66 FEMA registrations vs 23,653 buildings)
- Building file Zip Code column: 99.9% null (essentially empty)
- The 29 non-null zip codes contain wrong values (96085, 96050, 0)
- **Conclusion: Building-to-FEMA join is impossible. FEMA data is only useful for high-level reasonableness checks.**

### ISSUE-003: GeoJSON CRS — RESOLVED
- All 5 GeoJSON files are WGS84 (EPSG:4326), consistent with RFC 7946 spec
- Key discovery: camp_fire_2018_perimeter.geojson contains 36 features from ALL 2018 fires with "camp" in the name, NOT just the Camp Fire. Includes Camp 8 (Virginia), Camp Two (NM), CABIN CAMP (WY), Winter Camp (ID), Camp Creek (AK), INDIAN CAMP (WA).
- camp_fire_perimeter.geojson (in docs/) is the correct single-feature Camp Fire perimeter
- Building footprint GeoJSON has only 4,634 buildings (20% of CSV data)

### ISSUE-004: Data Quality Audit — COMPLETED
Key findings:
- **Completeness**: All critical columns (Latitude, Longitude, * Damage, * Structure Type) are 100% complete. No nulls in any essential field.
- **Coordinates**: 0 invalid coordinates, 0 zero coordinates, 29 out-of-area buildings (from Happy Camp Complex fire)
- **Duplicates**: 0 duplicate GlobalIDs, 0 duplicate OBJECTIDs, 4 duplicate coordinates (2 locations), 10,698 address duplicates (legitimate: multiple structures per property)
- **Damage Distribution**: 79.5% Destroyed, 17.3% No Damage, 2.7% Affected, 0.4% Minor, 0.1% Major
- **Year Built**: 823 buildings with Year Built = 0 (3.5%), 4 with Year Built = 1
- **Assessed Value**: median $114,576, mean $274,546, range $0-$80.5M
- **Building Features**: Roof (99.6% valid), Eaves (74.9%), Vent Screen (88.3%), Siding (99.8%), Windows (94.3%), Fence (82.2% — 4,094 null)

## Decisions Made
1. **GOLD FILE confirmed**: camp_fire_full_with_addresses.csv is the primary file for the scoring prototype
2. **Filter Happy Camp Complex**: Remove 29 buildings where `* Incident Name == "Happy Camp Complex"`
3. **Use docs/ perimeter**: camp_fire_perimeter.geojson (docs folder) is the correct single-feature Camp Fire perimeter
4. **FEMA data is supplementary only**: Cannot join to buildings, use only for high-level validation
5. **Health Score: B** — no critical issues, 6 warnings, all manageable

## New Issues Discovered
- ISSUE-005: 29 Happy Camp Complex buildings mixed in
- ISSUE-006: Damage label inconsistencies between files
- ISSUE-007: 823 buildings with Year Built = 0
- ISSUE-008: GlobalIDs not joinable across files
- ISSUE-009: OSM building footprints only 20% coverage
- ISSUE-010: Zip Code column 99.9% null
- ISSUE-011: Eaves data 25% Unknown

## Open Questions
1. Should we attempt spatial nearest-neighbor join between dins and full files?
2. For scoring prototype, should Year Built = 0 buildings be imputed or excluded?
3. Is 4,634 building footprints enough for any polygon-based analysis, or should we rely entirely on point data?
4. The 2018 perimeter file has multiple snapshots of the Camp Fire at different sizes (54K to 153K acres) — these show fire progression. Could be useful for temporal analysis.

## Impact on Scoring Prototype
- The GOLD FILE is ready for scoring with minor preprocessing (filter Happy Camp Complex, handle Year Built = 0)
- All 8 building vulnerability features are available with acceptable completeness (worst: Eaves at 75%)
- Damage distribution is heavily skewed toward Destroyed (79.5%) — may need to account for class imbalance in scoring
- Minor damage categories (Minor + Major) have very low counts (129 total) — may need to group
- Address duplicates are legitimate (multiple structures per property) — each row is a separate structure
