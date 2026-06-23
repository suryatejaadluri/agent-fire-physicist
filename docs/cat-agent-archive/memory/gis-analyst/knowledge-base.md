# GIS Analyst Knowledge Base

**Last Updated:** 2026-02-11 (Fire Progression Animation Session)

## Camp Fire 2018 — Key Facts
- Date: November 8-25, 2018
- Location: Paradise, Butte County, California
- Structures destroyed: 18,804+ (DINS data confirms 18,804 destroyed)
- Insured losses: $12.5 billion
- FEMA Disaster Number: DR-4558-CA
- 29 Happy Camp Complex buildings were mixed in the raw data -- removed in clean file

## Data Files Inventory
| File | Rows | CRS (CONFIRMED) | Key Fields | Notes |
|------|------|-----------------|-----------|-------|
| camp_fire_full_with_addresses.csv | 23,653 | Latitude/Longitude: EPSG:4326 (WGS84); x/y: EPSG:3310 (NAD83 CA Albers) | Address, damage, building features, year built, assessed value | GOLD FILE - use Latitude/Longitude columns |
| camp_fire_dins.csv | 19,558 | EPSG:3857 (Web Mercator) — columns mislabeled as "longitude"/"latitude" | Damage, building features, GLOBALID | Convert with pyproj from 3857 to 4326 |
| camp_fire_no_damage.csv | 4,070 | EPSG:3310 (NAD83 CA Albers) — columns mislabeled as "longitude"/"latitude" | Damage=No Damage only, STRUCTUREDEFENSEACTIONSTAKEN | Convert with pyproj from 3310 to 4326 |
| camp_fire_housing_assistance.csv | 479 | N/A (by city+zip) | FEMA payouts aggregated by city+zip across ALL of CA | 377 unique zip codes, most outside Paradise |
| camp_fire_fema_butte_only.csv | 42 | N/A (by city+zip) | FEMA payouts, Butte County only | Only 2 Paradise rows (zip 95967 & 95969), 66 registrations total |
| camp_fire_perimeter.geojson (docs/) | 1 MultiPolygon | EPSG:4326 (WGS84) | Camp Fire ONLY perimeter, 153,336 acres | USE THIS for spatial analysis |
| camp_fire_2018_perimeter.geojson (sprint2/) | 36 features | EPSG:4326 (WGS84) | ALL 2018 fires with "Camp" in name (not just Camp Fire!) | Filter by incidentname="CAMP" and gisacres>100000 |
| camp_fire_final.geojson | 1 MultiPolygon | EPSG:4326 (WGS84) | Camp Fire perimeter (153,438 acres) | Extracted from multi-fire file |
| camp_fire_area_buildings.geojson | 4,634 Polygons | EPSG:4326 (WGS84) | Building footprints (OpenStreetMap) | Only 4,634 vs 23,653 in CSV — incomplete coverage |
| affected_buildings.geojson | 1,598 Polygons | EPSG:4326 (WGS84) | Buildings within fire perimeter | All have in_fire_perimeter=True |
| **camp_fire_clean.csv** | **23,624** | **EPSG:4326 (lat/lon)** | **All clean columns + vulnerability scores** | **PROTOTYPE-READY: use this for scoring** |

## CRS Conversion Reference

### EPSG:3857 (Web Mercator) to WGS84
```python
from pyproj import Transformer
t = Transformer.from_crs("EPSG:3857", "EPSG:4326", always_xy=True)
lon, lat = t.transform(x_mercator, y_mercator)
```

### EPSG:3310 (NAD83 California Albers) to WGS84
```python
from pyproj import Transformer
t = Transformer.from_crs("EPSG:3310", "EPSG:4326", always_xy=True)
lon, lat = t.transform(x_albers, y_albers)
```
- Confirmed via full_with_addresses.csv which has BOTH WGS84 and Albers columns
- Max conversion error: ~0.000014 degrees (~1.5 meters)

## DINS Damage Categories
| Category | DINS Label | Full File Label | Count in Full | % |
|----------|-----------|----------------|---------------|---|
| Destroyed | Destroyed (>50%) | Destroyed (>50%) | 18,814 | 79.5% |
| No Damage | No Damage (0%) | No Damage | 4,082 | 17.3% |
| Affected | Affected (1-9%) | Affected (>0-10%) | 628 | 2.7% |
| Minor | Minor (10-25%) | Minor (10-25%) | 101 | 0.4% |
| Major | Major (26-50%) | Major (25-50%) | 28 | 0.1% |

**WARNING: Damage labels differ between files!**
- "Affected (1-9%)" in DINS vs "Affected (>0-10%)" in full file
- "Major (26-50%)" in DINS vs "Major (25-50%)" in full file
- "No Damage (0%)" in no_damage file vs "No Damage" in full file
- Normalize labels when joining across files

## Structure Type Distribution (Full File)
| Structure Type | Count | % |
|---------------|-------|---|
| Single Family Residence Single Story | 10,322 | 43.6% |
| Utility Misc Structure | 4,964 | 21.0% |
| Mobile Home Double Wide | 3,019 | 12.8% |
| Single Family Residence Multi Story | 2,438 | 10.3% |
| Mobile Home Single Wide | 970 | 4.1% |
| Commercial Building Single Story | 798 | 3.4% |
| Others (12 categories) | 1,142 | 4.8% |
| NOTE: "Single Famliy" typo in 4 rows | 4 | <0.1% |

## Building Vulnerability Factors (from DINS data)
- **Roof**: Asphalt, Tile, Metal, Other — fire-resistant roofs reduce ignition from embers (99.6% valid)
- **Eaves**: Enclosed vs Unenclosed — open eaves let embers into attic (74.9% valid, 25.1% Unknown)
- **Vent Screen**: Mesh size matters — >1/8" lets embers through (88.3% valid)
- **Exterior Siding**: Ignition Resistant vs Combustible (99.8% valid)
- **Windows**: Single Pane (breaks in radiant heat) vs Multi Pane (more resistant) (94.3% valid)
- **Deck/Porch**: Wood decks = fuel, Masonry/Concrete = resistant (99.4% valid)
- **Fence**: Combustible fence attached to structure = fire pathway (82.2% valid, 17.3% null)

## Coordinate Reference Systems Cheat Sheet
| CRS | EPSG Code | Units | Typical Coordinate Range | Use Case |
|-----|-----------|-------|-------------------------|----------|
| WGS84 | 4326 | degrees | lat: -90 to 90, lon: -180 to 180 | GPS, web maps, GeoJSON standard |
| Web Mercator | 3857 | meters | x/y: -20M to 20M | Web map tiles (Google, Esri) |
| NAD83 CA Albers | 3310 | meters | x: -400K to 0, y: -600K to 500K (CA) | CAL FIRE data, California-wide analysis |
| UTM Zone 10N | 32610 | meters | E: 100K-900K, N: 0-10M | Northern CA accurate distances |
| CA State Plane Zone 1 | 2225 | feet | varies | California surveying |
| NAD83 CA Zone 1 | 26941 | meters | varies | California government data |

## Paradise, CA Reference Coordinates
- WGS84: lat 39.7596, lon -121.6219
- Web Mercator: x -13,537,454, y 4,830,966 (approximate)
- NAD83 CA Albers: x -136,158, y 197,454 (approximate)
- Bounding box (approx): lat 39.62-39.86, lon -121.78 to -121.44

## Key Relationships Between Datasets
- **GlobalIDs DO NOT MATCH** between dins and full files — they use completely different UUID values
- Row count reconciliation: full (23,653) = dins (19,558) + no_damage (4,070) + 25 extra buildings
- The 25 extra buildings' damage distribution accounts for the per-category differences between files
- Address duplicates (10,698 rows) are mostly legitimate: multiple structures per property (e.g., house + utility shed)
- FEMA data is essentially unjoinable at building level — Zip Code column is 99.9% null in the building data
- 29 buildings from Happy Camp Complex fire are mixed into the Camp Fire dataset

## FEMA Join Strategy (ISSUE-002 Resolution)
- FEMA data is at city+zipCode granularity (479 rows across all CA)
- Building data Zip Code column is 99.9% null — cannot join
- Only 2 FEMA rows for "Paradise" (zip 95967 and 95969), covering just 66 registrations
- Alternative: Use City column (7% null) for approximate comparison
- Best approach: Use FEMA data ONLY for high-level reasonableness checks, not per-building validation
- For zip-level validation, would need to geocode zip codes and spatially join to buildings

## Important Column Names (CORRECTED)
### camp_fire_full_with_addresses.csv (47 columns)
- `Latitude`, `Longitude` — WGS84 coordinates (USE THESE)
- `x`, `y` — NAD83 CA Albers coordinates (EPSG:3310)
- `* Street Number`, `* Street Name`, `* City`, `Zip Code` — address (Zip Code 99.9% null!)
- `* Damage` — damage category (5 labels: Destroyed, No Damage, Affected, Minor, Major)
- `* Structure Type`, `Structure Category`
- `Year Built (parcel)`, `Assessed Improved Value (parcel)`
- `* Roof Construction`, `* Eaves`, `* Vent Screen`, `* Exterior Siding`, `* Window Pane`
- `* Deck/Porch On Grade`, `* Deck/Porch Elevated`, `* Patio Cover/Carport Attached to Structure`
- `* Fence Attached to Structure`
- `GLOBALID`, `OBJECTID`
- `* Incident Name` — "Camp" for Camp Fire, "Happy Camp Complex" for the 29 out-of-area buildings

### camp_fire_dins.csv (16 columns)
- `longitude`, `latitude` — MISLABELED: actually Web Mercator x/y (EPSG:3857)
- `DAMAGE`, `STRUCTURETYPE`
- `GLOBALID` — different values from full file, cannot join by GlobalID
- Building feature columns: ROOFCONSTRUCTION, EAVES, VENTSCREEN, EXTERIORSIDING, WINDOWPANE, etc.

### camp_fire_no_damage.csv (7 columns)
- `longitude`, `latitude` — MISLABELED: actually NAD83 CA Albers x/y (EPSG:3310)
- `DAMAGE` — always "No Damage (0%)"
- `STRUCTUREDEFENSEACTIONSTAKEN` — unique to this file
- `GlobalID` — different values from full and dins files

## Domain Concepts Learned
- NAD83 California Albers (EPSG:3310) is commonly used by CAL FIRE for statewide datasets
- When CRS is unknown, use a known dual-coordinate file as a Rosetta Stone to reverse-engineer the projection
- FEMA Housing Assistance data (OpenFEMA API) is aggregated at city+zip level, never per-building
- DINS = Damage INSpection — CAL FIRE inspectors visit each structure and categorize damage
- Damage labels can vary slightly between data exports from the same source
- Building footprints from OSM (4,634) cover only ~20% of the buildings in DINS data (23,653) — significant gap

## Entity Matching & Data Linkage (2026-04-09)

### APN (Assessor Parcel Number) Matching
- DINS APN format: XXX-XXX-XXX-XXX (15 chars, 4 segments) — 4th segment is sub-parcel unit (usually "000")
- Parcel APN format: XXX-XXX-XXX (11 chars, 3 segments)
- **Match rate on first 3 segments: 98.1%** (23,176 / 23,613 non-null APNs)
- `normalize_apn()` in `src/validation/parcel_matching.py` strips trailing "-000"
- APN is the BEST join key between DINS and Parcels

### Address Matching: BROKEN (0% match)
- DINS `site_address`: "1400 KILCREASE CIR PARADISE CA 95969" (full address)
- Parcel `SITE_ADDR`: "227 COHASSET LOOP" (street only, no city/zip)
- Formats are completely incompatible for direct string matching
- Fix: Parse with `usaddress` library, match on (number + normalized_street_name)

### Spatial Join Quality
- DINS -> Fire perimeter (contains): 96.8% inside (755 outside, mostly No Damage)
- DINS -> Parcels (point-in-polygon): ~100% but creates 59% duplicate inflation (boundary effects)
- DINS -> Parcels: APN cross-validation 98.6% agreement where both APNs exist
- DINS -> MS Footprints (nearest neighbor): 77.6% < 50m, 95.0% < 100m (mean 25.3m)
- DINS -> NSI (nearest neighbor): 46.6% < 50m (mean 21.0m) — POOR due to census-block placement
- MS Footprint many-to-one: 55.6% of matched footprints serve multiple DINS (max 40 DINS per footprint)

### CAL FIRE DINS Data Collection Flow (KEY INSIGHT)
1. Inspector visits, records GPS + damage + building features + "field-determined" street address
2. CAL FIRE GIS team spatially joins to parcels, adding APN, site_address, assessed_value, year_built
3. The site_address and APN come from the parcel layer, NOT from field collection
4. This explains why field street_name may differ from site_address

### NSI Placement Methodology (KEY INSIGHT)
- NSI places structures at parcel centroids or address geocode points
- If no good data, falls back to census-block centroids
- This explains our poor 46.6% match rate — NSI points are often 100m+ from actual buildings
- Fix: Use parcel-mediated matching (DINS -> APN -> Parcel -> NSI within same parcel)

### Recommended Matching Pipeline
1. **APN match** (98.1%): DINS.apn_normalized -> Parcels.PARCEL_APN
2. **Parcel-constrained spatial enrichment**: Match MS footprints and NSI WITHIN the same parcel
3. **Address parsing**: usaddress to normalize, match on components
4. **Probabilistic linkage**: splink (Fellegi-Sunter) for cross-source matching
5. **Overture GERS**: Future-proof with universal building IDs (IoU-based footprint matching)

### Key Tools Identified
- `splink`: Probabilistic record linkage at scale (Fellegi-Sunter, DuckDB backend)
- `usaddress`: Python US address parser (probabilistic, customizable)
- `Overture Maps GERS`: Universal building IDs (2.6B buildings, IoU > 50% matching)
- `Placekey`: Universal place identifier (What@Where, H3 hex + POI)
- GeoPandas `sjoin_nearest()`: Nearest neighbor spatial join with distance column

## Data Quality Health Score: B+ (updated 2026-04-09)
- 0 Critical issues (2 found and fixed during 2026-04-09 audit)
- 3 Warning-level issues: wind tool path bug, DEM edge coverage gap (2.1%), MTBS only 81.7% coverage
- 4 Info-level issues (cosmetic)
- All critical columns (coordinates, damage, structure type, vulnerability_score) are 100% complete
- CLEAN FILE is ready for scoring prototype

## geoai-triage Data Inventory (Mac Mini)
**Root:** `/Users/jarvis-ops/geoai-triage/data/`
**Total size:** 778 MB

### Raster Coverage vs DINS Buildings
| Raster | CRS | Coverage | Missing Buildings |
|--------|-----|----------|-------------------|
| camp_fire_dem_10m.tif | EPSG:4269 | 97.9% | 495 (edge buildings) |
| paradise_dem_3dep.tif | EPSG:4326 | 100% | 0 |
| fbfm40.tif (LANDFIRE) | EPSG:5070 | 99.9% | 21 |
| camp_fire_ndvi_pre.tif | EPSG:4326 | 100% | 0 |
| tree_canopy_cover.tif | EPSG:5070 | 99.9% | 21 |
| camp_fire_2018_burn_severity.tif | ESRI:102039 | 81.8% | 4,309 |

### Building Footprint Sources
| Source | Count | Coverage vs DINS |
|--------|-------|-----------------|
| Microsoft Buildings | 22,635 | 95.8% |
| OSM Buildings | 4,634 | 19.6% |
| DINS point locations | 23,624 | 100% |

### GIS Tools (geoai-triage/src/tools/gis_tools.py)
- 6 sub-tools: fire_exposure, terrain, vegetation, wind, building vulnerability, neighborhood cascade
- CRITICAL: weather_data_path must be a DIRECTORY (data/raw/camp_fire_weather/), NOT a file path
- The _load_hrrr_wind function navigates from weather dir to external/hrrr/hrrr_campfire_wind_analysis.csv
- Terrain/vegetation return None for buildings outside raster extents — need fallback or defaults
- Wind tool has hardcoded Camp Fire fallback (45 km/h NE) when all else fails

### Supplementary Data Match Rates
| Dataset | Matched to DINS | Match Rate |
|---------|----------------|------------|
| MTBS burn severity | 19,315 | 81.7% |
| NSI structures | 10,998 | 46.6% |
| Microsoft buildings | 22,635 | 95.8% |
| Butte County parcels | 100,616 (county-wide) | spatial join needed |

### NSI 2.0 Data Details (camp_fire_nsi.csv)
- **Records:** 81,108 in Butte County area
- **CRS:** WGS84 (latitude/longitude columns)
- **Coordinate extent:** lat 39.30-40.12, lon -122.06 to -121.10
- **Key columns:** bldgtype (W/M/H/C/S), found_type (S/C/B), num_story, sqft, val_struct, med_yr_blt
- **Zero nulls** on all key columns (bldgtype, found_type, num_story, sqft, val_struct, med_yr_blt)
- **Building types:** W=36,853 (45%), M=28,635 (35%), H=8,613 (11%), C=4,080 (5%), S=2,927 (4%)
- **Foundation types:** S=38,665 (48%), C=33,065 (41%), B=9,378 (12%)
- **Year built range:** 1939-2017 (median 1978, std 13.2)
- **Stories:** 1 median, max 205 (some outliers in commercial/institutional)
- **Sqft:** 14-662,872 (median 1,662)
- **Structure value:** $0-$82.9M (median $192K)

### DINS-NSI Match File (dins_nsi_matched.csv)
- **Records:** 10,998 (46.6% of 23,624 DINS clean)
- **Join method:** Spatial nearest-neighbor within 50m threshold
- **Match distance:** median 19.0m, max 50.0m, p90=44.4m
- **NSI columns prefixed with `nsi_`:** nsi_bldgtype, nsi_found_type, nsi_num_story, nsi_sqft, nsi_val_struct, nsi_med_yr_blt
- **Known issues:**
  - 619 matches (5.6%) have NSI stories > 3 (many are mismatch to nearby commercial/institutional)
  - 339 mobile homes matched to >2 story NSI records (many-to-one spatial join artifact)
  - Heavy deduplication: only 5,133 unique NSI records matched, mean 2.1 DINS per NSI
  - 227 NSI records matched to 6+ DINS buildings (max 19) -- apartment complexes/dense areas

## Clean File: camp_fire_clean.csv
**Location (Mac Mini):** `/Users/jarvis-ops/geoai-triage/data/processed/camp_fire_clean.csv`
**Location (local):** `/Users/suryatejaadluri/Desktop/Virtual-AI-CAT-Agent/sprint2_technical_validation/data/camp_fire_clean.csv`
**Rows:** 23,624 | **Columns:** 54

### Column Reference (54 columns, all snake_case)
| Column | Type | Nulls | Description |
|--------|------|-------|-------------|
| objectid | int64 | 0 | Unique row ID |
| globalid | object | 0 | CAL FIRE GlobalID |
| damage | object | 0 | Damage label (original: Destroyed (>50%), No Damage, etc.) |
| damage_score | int64 | 0 | Numeric: 0=No Damage, 1=Affected, 2=Minor, 3=Major, 4=Destroyed |
| is_destroyed | bool | 0 | Binary: True if Destroyed (>50%) |
| structure_type | object | 0 | Building type (Single Family, Mobile Home, etc.) |
| lat | float64 | 0 | WGS84 latitude |
| lon | float64 | 0 | WGS84 longitude |
| year_built | float64 | 846 (3.6%) | Parcel year built (NaN for unknown, range 1543-2018) |
| assessed_value | float64 | 354 (1.5%) | Parcel assessed improved value ($) |
| roof | object | 0 | Roof construction type |
| eaves | object | 0 | Eaves type (25% Unknown) |
| vent_screen | object | 0 | Vent screen type |
| exterior_siding | object | 0 | Siding type |
| window_pane | object | 0 | Window pane type |
| deck_on_grade | object | 0 | Deck/porch on grade material |
| deck_elevated | object | 0 | Elevated deck/porch material |
| fence | object | 4,094 (17.3%) | Fence type |
| vulnerability_score | int64 | 0 | Count of vulnerability factors (0-6) |
| roof_combustible | bool | 0 | True if roof is NOT Tile/Metal/Concrete |
| eaves_open | object | 5,925 (25.1%) | True if eaves are Unenclosed |
| has_combustible_deck | bool | 0 | True if deck is Wood/Combustible |
| single_pane_windows | object | 1,337 (5.7%) | True if Single Pane |
| combustible_siding | object | 44 (0.2%) | True if Combustible siding |
| has_combustible_fence | object | 4,205 (17.8%) | True if Combustible fence |
| city | object | 1,649 (7%) | City name |
| street_number | float64 | 4,158 (17.6%) | Street number |
| street_name | object | 4,071 (17.2%) | Street name |
| site_address | object | 62 (0.3%) | Full site address from parcel data |
| apn | object | 11 (0%) | Assessor Parcel Number |
| incident_name | object | 0 | Always "Camp" in clean file |
| structure_category | object | 0 | Structure category |
| (+ 23 more address/incident/distance columns) | | | See cleaning script for full list |

## Vulnerability Score Analysis (KEY INSIGHT)

### Destruction Rate by Vulnerability Score
| Score | n | % Destroyed | Interpretation |
|-------|---|-------------|---------------|
| 0 | 441 | 85.5% | Anomalously high -- location/fire intensity dominates |
| 1 | 5,754 | 27.4% | **Massive drop** -- most survivors are score-1 buildings |
| 2 | 4,668 | 97.0% | Jump back to near-total destruction |
| 3 | 5,835 | 96.4% | Near-total destruction |
| 4 | 4,431 | 96.5% | Near-total destruction |
| 5 | 2,010 | 97.1% | Near-total destruction |
| 6 | 485 | 97.5% | Highest vulnerability, highest destruction |

### Key Observations
1. **Score 1 is the sweet spot for survival**: 72.6% of score-1 buildings survived vs <5% for scores 2-6. This suggests that having EXACTLY ONE vulnerability factor (commonly a combustible roof alone) is the profile of surviving buildings.
2. **Score 0 anomaly (85.5% destroyed)**: These 441 buildings have NO vulnerability factors flagged, yet 85.5% were destroyed. This strongly suggests that **location/fire intensity is the dominant predictor**, not just building materials. Buildings with perfect construction in the direct fire path still got destroyed.
3. **Binary pattern**: The data suggests a near-binary outcome -- if a building has 2+ vulnerability factors AND is in the fire path, it is almost certainly destroyed (~97%). The scoring model should weight location/proximity heavily alongside building features.
4. **Mean vulnerability by damage level**: No Damage buildings have mean score 1.00, Destroyed have mean 3.04. This confirms vulnerability score has predictive value, but the relationship is not linear.
5. **Implication for scoring prototype**: A simple vulnerability score alone is not enough. The model MUST incorporate spatial features (distance to fire perimeter, fire intensity zone) to be accurate. Buildings survive through a combination of low vulnerability AND favorable location.

## Fire Progression Data (Camp Fire)

### GeoMAC Daily Perimeters
- **File:** `camp_fire_daily_perimeters.geojson` (25 MB raw, simplifies to 829 KB)
- 28 snapshots spanning Nov 8 - Nov 25, 2018
- Timestamps are UTC epoch milliseconds in `perimeterdatetime` property
- First available perimeter: Nov 8, 09:54 PST (54,586 acres) -- by then fire had already ripped through Paradise
- Geometry types: mix of Polygon and MultiPolygon
- Geometry simplification with tolerance=0.0005 degrees achieves 96.7% size reduction

### NIST Fire Observations Timeline
- **File:** `nist_fire_observations_timeline.csv`
- 1,675 timestamped records, Nov 8 06:25 - Nov 9 16:55
- Columns: date, time_start, time_end, description
- Mix of narrative field observations and raw technical data (GPS coords, AVL, TD codes)
- Only ~490 have meaningful narrative descriptions (need filtering)
- Key filter rules: skip entries <30 chars, skip AVL/Inferred/PPD prefixes, require 4+ English words

### DEM Data (USGS 3DEP)
- **File:** `paradise_dem_3dep.tif`
- CRS: EPSG:4326, Resolution: ~10m (0.000278 deg)
- Bounds: -121.8 to -121.4 lon, 39.55 to 39.95 lat
- Paradise area elevation: 187-954m (full tile: 34-1741m)
- Contour generation: matplotlib contour() + simplification works well

### Camp Fire Wind History (from NIST/historical records)
- Fire driven by extreme NE "Diablo" winds through Jarbo Gap
- Nov 8 06:00-07:00: NE 35-50 mph peak (fire explosive growth phase)
- Nov 8 08:00: Fire enters Paradise proper, winds 40 mph
- Nov 8 11:00-14:00: Winds gradually easing to 20-15 mph
- Nov 8 16:00-18:00: Wind direction shifts from NE to ESE to SSE
- Nov 9: Winds subside to 5-10 mph, direction shifts to SSW/WSW
- Wind shift timing is critical -- explains why fire burned preferentially SW initially

### Animation Architecture
- Self-contained HTML (Leaflet.js + inline JSON data, ~4.3 MB)
- Canvas renderer required for 18k+ building markers
- Synthetic fire expansion before first perimeter using elliptical model
- PST display via UTC offset math (avoids browser timezone issues)
- 42-hour animation window (Nov 8 06:00 - Nov 10 00:00)
- 1x speed = 1 hour per 2 seconds real time

### Paradise Building Distribution (Animation View)
- 18,381 buildings in expanded Paradise area
- 176 buildings in 110-acre test zone
- Damage: 86% destroyed, 10% no damage, 3% affected, <1% minor/major

### Micro Animation (Experiment 1b) — 110-Acre Test Zone
- **File:** `fire_micro_animation.html` (235 KB, self-contained)
- **Data script:** `scripts/prepare_micro_animation_data.py`
- **Data JSON:** `scripts/micro_animation_data.json` (202 KB)
- 180 buildings in test zone: 98 destroyed, 67 survived, 15 affected/minor/major
- Fire model: NE wind bearing 225, effective ROS 25 m/min (building-to-building)
- Ignition window: ~8 minutes (06:26-06:34 PST), consistent with Camp Fire's extreme speed
- 13 ember spot fires identified (high-vulnerability buildings igniting ahead of main front)
- Terrain: 525-565m elevation, 9 contour lines at 5m intervals from USGS 3DEP DEM
- 169 wind vectors with terrain channeling effects
- 91 fire front timesteps sweeping NE to SW
- Visualization: dark basemap, multi-layer fire front glow, pulsing burning buildings with halos,
  ember arcs, contour lines, wind arrows, interactive scrubber, speed controls (1x-20x)

### Fire Spread Physics (Micro-Level)
- At extreme wind speeds (40-50 mph), Camp Fire ROS was ~70 m/min (pure wind-driven)
- Effective building-to-building spread is slower (~25 m/min) due to ignition delays
- 700m test area crossed by fire in ~8 minutes — consistent with historical reports
- Vulnerability score strongly influences ignition probability but not timing
  - Score 0 buildings: 85% still destroyed (location dominates)
  - Score 1 buildings: 72.6% survived (sweet spot)
  - Score 2-6: ~97% destroyed regardless of specific score
- Ember transport distances: 100-500m ahead of main front
- Slope effect: every 10 degrees doubles ROS uphill; ~0.5x downhill
- Terrain channeling: wind deflects partially (25%) along steep slopes
