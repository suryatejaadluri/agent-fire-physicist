# Session Log: NSI Data Quality Check + GIS Tool Update

**Date:** 2026-04-09
**Task:** Check NSI 2.0 data quality, validate DINS-NSI match, update compute_building_vulnerability to include NSI fields

## What Was Asked
1. Run data quality check on NSI data and DINS-NSI match file on Mac Mini
2. Check if GIS tools need updating to use NSI data
3. If match looks good, update compute_building_vulnerability with NSI fields
4. Test on 2-3 buildings

## What Was Found

### NSI Data Quality (camp_fire_nsi.csv)
- 81,108 records, 31 columns, zero nulls on key fields
- WGS84 coordinates covering Butte County area
- Building types: W (45%), M (35%), H (11%), C (5%), S (4%)
- Foundation types: S=Slab (48%), C=Crawlspace (41%), B=Basement (12%)
- Year built: 1939-2017, median 1978
- Stories: 1-205 (median 1, but outliers up to 205 in commercial/institutional)
- Sqft: 14-662,872 (median 1,662)
- Structure value: $0-$82.9M (median $192K)
- firmzone 94% null (not useful)

### DINS-NSI Match Quality
- 10,998 matches = 46.6% of DINS clean (23,624)
- Match distance: median 19m, max 50m, all within threshold
- Distance buckets: <10m: 4,417 (40%), 10-30m: 2,801 (25%), 30-50m: 3,780 (34%)
- Only 5,133 unique NSI records (heavy many-to-one: mean 2.1 DINS per NSI)
- 227 NSI records matched to 6+ DINS buildings (max 19)
- Mismatch concern: 339 mobile homes matched to >2 story NSI records
- 619 matches (5.6%) have >3 stories -- suspicious for residential Paradise area
- 42 matches have val_struct = 0

### GIS Tool Update
- Added `_load_nsi_match()` function with KDTree for spatial lookup
- Added `NSI_BLDGTYPE_MAP` and `NSI_FOUNDTYPE_MAP` dictionaries
- Updated `compute_building_vulnerability` with optional `nsi_match_path` parameter
- New fields returned: construction_material, foundation_type, num_stories, sqft, replacement_value, nsi_year_built, nsi_match_distance_m
- 50m threshold enforced in tool (matches original join threshold)
- Backward compatible: works without nsi_match_path

### Test Results (4 buildings)
1. Destroyed mobile home: matched to Steel/5-story/12,752 sqft NSI (mismatch -- apartment complex nearby)
2. Surviving multi-family: matched to Steel/1-story/3,513 sqft NSI (reasonable)
3. Without NSI path: returns original 6 fields only (backward compat confirmed)
4. Edge SFR: matched to Wood/Crawlspace/1-story/2,066 sqft (reasonable)

## Files Modified
- `/Users/jarvis-ops/geoai-triage/src/tools/gis_tools.py` -- added NSI enrichment

## Decisions Made
- Keep 50m match threshold (same as original join)
- Return None for NSI fields when no match within threshold, with nsi_note explaining
- Do NOT filter suspicious matches in the tool itself -- leave that to downstream logic
- NSI enrichment is supplementary, not a replacement for DINS building features

## Open Questions
- Should we add a mismatch flag when DINS structure_type conflicts with NSI bldgtype? (e.g., Mobile Home + Steel/5-story)
- Is 46.6% match rate acceptable or should we try wider radius / different matching strategy?
- Should num_stories be capped at 3 for residential occupancy types to prevent outlier contamination?

## Data Issues Registered
- ISSUE-017: NSI Match Only 46.6% Coverage
- ISSUE-018: NSI Many-to-One Match Creates Duplicate Attributes
- ISSUE-019: NSI Stories Outliers (max 205)
- ISSUE-020: NSI val_struct = 0 for 42 Matched Buildings
