# Data Quality Audit Report — geoai-triage

**Date:** 2026-04-09
**Auditor:** GIS Analyst Agent
**Data Location:** `/Users/jarvis-ops/geoai-triage/data/`
**Total Data Size:** 778 MB

---

## Executive Summary

The geoai-triage dataset is **demo-ready** with two important caveats. All CSV and vector data is clean, correctly projected, and consistent. Two CRITICAL issues were found and fixed during this audit (CRS conversions for raw files, invalid geometries in vector files). Three WARNING-level issues remain that the GIS tools must handle gracefully: (1) the wind tool fails when passed a file path instead of a directory, (2) the DEM raster misses 2.1% of buildings at the edges, and (3) MTBS burn severity data covers only 81.7% of buildings. All other datasets are in excellent shape.

**Overall Health Score: B+**
- 0 remaining CRITICAL issues (2 found and fixed)
- 3 WARNING issues (documented with workarounds)
- 4 INFO issues (cosmetic / by design)

---

## 1. CSV Datasets

### 1.1 camp_fire_clean.csv (PRIMARY / PROTOTYPE-READY)
| Metric | Value |
|--------|-------|
| Path | `data/processed/camp_fire_clean.csv` |
| Rows | 23,624 |
| Columns | 54 |
| CRS | EPSG:4326 (WGS84) — `lat`, `lon` columns |
| Lat range | 39.621744 to 39.862516 |
| Lon range | -121.778188 to -121.438435 |

**Damage Distribution:**
| Category | Count | % |
|----------|-------|---|
| Destroyed (>50%) | 18,804 | 79.6% |
| No Damage | 4,066 | 17.2% |
| Affected (>0-10%) | 626 | 2.6% |
| Minor (10-25%) | 101 | 0.4% |
| Major (25-50%) | 27 | 0.1% |

**Key Column Completeness:**
| Column | Null % | Notes |
|--------|--------|-------|
| lat, lon | 0% | Clean WGS84 |
| damage, damage_score | 0% | Standardized |
| vulnerability_score | 0% | Range 0-6 |
| structure_type | 0% | 10 types |
| year_built | 3.6% | Range 1543-2018, median 1974 |
| assessed_value | 1.5% | |
| eaves_open | 25.1% | Known issue — 25% "Unknown" |
| fence | 17.3% | |
| zip_code | 100% | Known issue — entirely null |

**Status:** CLEAN. Ready for scoring prototype.

### 1.2 camp_fire_dins.csv (RAW)
| Metric | Value |
|--------|-------|
| Path | `data/raw/camp_fire_dins.csv` |
| Rows | 19,558 |
| Columns | 16 |
| CRS | EPSG:3857 (Web Mercator) — columns MISLABELED as "longitude"/"latitude" |
| Damage | Destroyed + Affected + Minor + Major only (no "No Damage") |

**CRS Issue:** FIXED. Created `data/processed/camp_fire_dins_wgs84.csv` with converted WGS84 coordinates. 100% of points land in Camp Fire area after conversion.

### 1.3 camp_fire_no_damage.csv (RAW)
| Metric | Value |
|--------|-------|
| Path | `data/raw/camp_fire_no_damage.csv` |
| Rows | 4,070 |
| Columns | 7 |
| CRS | EPSG:3310 (NAD83 CA Albers) — columns MISLABELED as "longitude"/"latitude" |
| Damage | "No Damage (0%)" only |

**CRS Issue:** FIXED. Created `data/processed/camp_fire_no_damage_wgs84.csv` with converted WGS84 coordinates. 100% of points land in Camp Fire area after conversion. Original projected coordinates preserved in `longitude_original_3310` and `latitude_original_3310` columns.

### 1.4 Row Count Reconciliation
| Source | Rows |
|--------|------|
| full_with_addresses.csv | 23,653 |
| dins.csv + no_damage.csv | 23,628 |
| clean.csv (processed) | 23,624 |
| Difference (full - clean) | 29 (Happy Camp Complex buildings removed) |

### 1.5 FEMA Data
| File | Rows | Joinable? |
|------|------|-----------|
| camp_fire_housing_assistance.csv | 479 | NO — city+zip granularity only |
| camp_fire_fema_butte_only.csv | 42 | NO — same limitation |

**Known Limitation:** FEMA data is aggregated by city+zipCode across all of California. Building-level join is impossible (zip_code column is 100% null in DINS data). Use only for high-level reasonableness checks.

---

## 2. Raster Data

### 2.1 DEM (Digital Elevation Model)

| File | CRS | Resolution | Coverage | Status |
|------|-----|------------|----------|--------|
| `dem/camp_fire_dem_10m.tif` | EPSG:4269 (NAD83) | ~10m | 97.9% (495 buildings missed) | WARNING |
| `dem/paradise_dem_3dep.tif` | EPSG:4326 (WGS84) | ~30m | 100% | OK |

- **camp_fire_dem_10m.tif** bounds: lon -121.70 to -121.30, lat 39.65 to 39.85
  - Misses 495 buildings (2.1%) along the western and eastern edges
  - CRS is EPSG:4269 (NAD83 geographic), NOT WGS84 — difference is ~1-2m, negligible for this use case
  - Value range: 65.9m to 1688.2m, no nodata pixels, 100% valid
- **paradise_dem_3dep.tif** bounds: lon -121.80 to -121.40, lat 39.55 to 39.95
  - Covers all buildings, but lower resolution (~30m)
  - CRS is EPSG:4326 (WGS84)
  - Value range: 33.7m to 1741.3m

**Recommendation:** Use paradise_dem_3dep.tif as the primary DEM (100% coverage), or use camp_fire_dem_10m.tif for higher resolution with fallback to 3dep for the 495 edge buildings.

### 2.2 LANDFIRE Fuel Model

| File | CRS | Resolution | Coverage | Status |
|------|-----|------------|----------|--------|
| `landfire/fbfm40.tif` | EPSG:5070 (Conus Albers) | 30m | 99.9% (21 missed) | OK |

- Fuel model codes: 91-189 (FBFM40 standard)
- No nodata pixels within bounds
- 21 buildings at extreme edges are outside raster extent — acceptable

### 2.3 NDVI (Vegetation Index)

| File | CRS | Resolution | Coverage | Status |
|------|-----|------------|----------|--------|
| `ndvi/camp_fire_ndvi_pre.tif` | EPSG:4326 | ~10m | 100% | OK |

- Pre-fire NDVI, range: -0.99 to 1.00, mean 0.58
- No nodata value set (100% valid pixels)
- Good coverage of entire Camp Fire area

### 2.4 NLCD Tree Canopy

| File | CRS | Resolution | Coverage | Status |
|------|-----|------------|----------|--------|
| `nlcd/tree_canopy_cover.tif` | EPSG:5070 (Conus Albers) | 30m | 99.9% (21 missed) | OK |

- Canopy cover: 1-90%, mean 47.9%
- NoData=0, 79.2% valid pixels (20.8% are developed/non-forest areas with 0 canopy)
- Same 21 edge buildings missed as LANDFIRE

### 2.5 MTBS Burn Severity

| File | CRS | Resolution | Coverage | Status |
|------|-----|------------|----------|--------|
| `mtbs/camp_fire_2018_burn_severity.tif` | ESRI:102039 | 30m | 81.8% (4,309 missed) | WARNING |
| `mtbs/camp_fire_severity.tif` | ESRI:102039 | 30m | wider extent | INFO |

- CRS is ESRI:102039 (USA Contiguous Albers) — no standard EPSG code, needs special handling
- Severity classes: 0=Unburned, 1=Low, 2=Moderate-Low, 3=Moderate-High, 4=High, 5=Increased greenness
- 18.3% of buildings have no burn severity data (severity=-1 in dins_with_burn_severity.csv)
- The wider camp_fire_severity.tif has more extent but same CRS issue

**Severity Distribution (dins_with_burn_severity.csv):**
| Code | Label | Count | % |
|------|-------|-------|---|
| -1 | No data | 4,338 | 18.3% |
| 0 | Unburned | 186 | 0.8% |
| 1 | Low | 1,910 | 8.1% |
| 2 | Moderate-Low | 8,215 | 34.7% |
| 3 | Moderate-High | 8,449 | 35.7% |
| 4 | High | 542 | 2.3% |
| 5 | Increased greenness | 13 | 0.1% |

### CRS Summary for All Rasters
| Raster | CRS | Needs Reprojection for WGS84 Query? |
|--------|-----|-------------------------------------|
| camp_fire_dem_10m.tif | EPSG:4269 | Negligible (NAD83 ≈ WGS84) |
| paradise_dem_3dep.tif | EPSG:4326 | No |
| fbfm40.tif | EPSG:5070 | YES — Conus Albers to WGS84 |
| camp_fire_ndvi_pre.tif | EPSG:4326 | No |
| tree_canopy_cover.tif | EPSG:5070 | YES — Conus Albers to WGS84 |
| camp_fire_2018_burn_severity.tif | ESRI:102039 | YES — USA Albers to WGS84 |

---

## 3. Vector Data (GeoJSON)

### 3.1 Fire Perimeters

| File | Records | CRS | Geometry | Status |
|------|---------|-----|----------|--------|
| `processed/camp_fire_final.geojson` | 1 | EPSG:4326 | MultiPolygon | OK — Use this |
| `processed/camp_fire_2018_perimeter.geojson` | 36 | EPSG:4326 | Mixed | FIXED (8 invalid geoms repaired) |

- `camp_fire_final.geojson` — Single Camp Fire perimeter (153,438 acres). Primary file for all spatial queries.
- `camp_fire_2018_perimeter.geojson` — 36 features for ALL 2018 fires with "Camp" in name. Must filter by incidentname="CAMP" and gisacres>100000. 8 invalid geometries were repaired using buffer(0).

### 3.2 Building Footprints

| File | Records | CRS | Coverage vs DINS | Status |
|------|---------|-----|-----------------|--------|
| `external/microsoft_buildings/camp_fire_buildings.geojson` | 22,635 | EPSG:4326 | 95.8% | OK |
| `processed/camp_fire_area_buildings.geojson` | 4,634 | EPSG:4326 | 19.6% | INFO (OSM sparse) |

- Microsoft Buildings: 22,635 footprints — excellent coverage (95.8% of DINS)
- OSM Buildings: Only 4,634 — too sparse for comprehensive analysis

### 3.3 Parcel Data

| File | Records | CRS | Status |
|------|---------|-----|--------|
| `external/butte_county_parcels.geojson` | 100,616 | EPSG:4326 | FIXED (44 invalid geoms repaired) |

- Covers all of Butte County
- 11.5% null addresses (SITE_ADDR)
- 44 invalid geometries repaired using buffer(0)

---

## 4. Weather & Wind Data

### 4.1 Station Weather

| File | Rows | Date Range | Variables |
|------|------|------------|-----------|
| camp_fire_paradise_weather.csv | 96 | Nov 7-10, 2018 | temp, RH, wind speed/dir/gusts |
| camp_fire_jarbo_gap_weather.csv | 96 | Nov 7-10, 2018 | temp, RH, wind speed/dir/gusts |
| camp_fire_chico_weather.csv | 20 | — | METAR format, limited |
| camp_fire_redbluff_weather.csv | 48 | — | METAR format |

### 4.2 HRRR Wind Model

| Component | Count | Details |
|-----------|-------|---------|
| GRIB2 files | 48 | 16 hours x 3 variables (GUST, UGRD, VGRD) |
| Hours available | 06z-22z | Nov 8, 2018 (missing 21z) |
| Analysis CSV | 1 | `hrrr_campfire_wind_analysis.csv` — 32 rows, Paradise + Jarbo Gap |
| Analysis JSON | 3 | Full and summary versions |

**Status:** Complete for the critical fire day (Nov 8). Covers 06:00-22:00 UTC (22:00 PST Nov 7 to 14:00 PST Nov 8).

---

## 5. Supplementary Data

### 5.1 MTBS Burn Severity (Pre-matched)
- `mtbs/dins_with_burn_severity.csv`: 23,653 rows (includes 29 Happy Camp buildings)
- 81.7% valid severity, 18.3% no-data

### 5.2 NSI (National Structure Inventory)
- `nsi/butte_county_nsi.json`: 81,108 structures in Butte County
- `nsi/dins_nsi_matched.csv`: 10,998 DINS buildings matched to NSI (46.6% match rate)
- NSI provides: occupancy type, damage category, building type, foundation, sqft, stories, structural value

### 5.3 IRWIN / ICS-209 / GeoMAC
- 20+ JSON files with incident data, situation reports, fire progression
- ICS-209 Plus CSV: 1999-2020 wildfire incidents and sitreps
- Key for historical context, not directly used in GIS tools

---

## 6. GIS Tools Validation

### 6.1 Function Signatures
```
compute_all_features(lat, lon, fire_perimeter_path, dem_path, landfire_path, 
                     ndvi_path, nlcd_path, weather_data_path, dins_data_path, 
                     hour=None) -> Dict[str, Any]
```

**Sub-tools:**
| Tool | Inputs | Outputs |
|------|--------|---------|
| compute_fire_exposure | lat, lon, perimeter | inside_perimeter, distance_to_edge_m, bearing |
| compute_terrain_risk | lat, lon, dem | elevation_m, slope_degrees, aspect_degrees, terrain_class |
| compute_vegetation_fuel | lat, lon, landfire, ndvi, nlcd | fuel_model, spread_rate, flame_length, ember_gen, ndvi, canopy |
| compute_wind_exposure | lat, lon, weather_dir, perimeter | speed, direction, is_downwind, alignment, ember_reach |
| compute_building_vulnerability | lat, lon, dins | year_built, code_era, survival_rate, structure_type, vuln_score |
| compute_neighborhood_cascade | lat, lon, dins | neighbor counts, destruction fraction, adjacency, position |

### 6.2 Test Results

**Test 1: Center of Paradise (39.7596, -121.6219) — inside fire perimeter**
| Tool | Result | Issues |
|------|--------|--------|
| fire_exposure | 3/3 OK | inside=True, distance=-4128.7m |
| terrain | 4/4 OK | elevation=536.3m, slope=8.5deg |
| vegetation | 7/7 OK | fuel=NB1 Urban, ndvi=0.68, canopy=29% |
| wind | 5/5 OK | speed=36.9 km/h, dir=80.5deg ENE |
| building | 6/6 OK | matched at 38.8m |
| neighborhood | 9/9 OK | 7/9 destroyed within 100m |

**Test 2: Edge of fire (39.82, -121.55)**
| Tool | Result | Issues |
|------|--------|--------|
| fire_exposure | 3/3 OK | |
| terrain | 4/4 OK | |
| vegetation | 7/7 OK | |
| wind | 5/5 OK | |
| building | 6/6 OK | |
| neighborhood | 8/9 | min_separation_m=None (no neighbors within 10m) |

**Test 3: Outside fire perimeter (39.90, -121.65)**
| Tool | Result | Issues |
|------|--------|--------|
| fire_exposure | 3/3 OK | outside perimeter (positive distance) |
| terrain | 1/5 FAIL | Outside DEM extent — 4 Nones |
| vegetation | 3/9 FAIL | Outside raster extents — 6 Nones |
| wind | 5/5 OK | |
| building | 6/6 OK | |
| neighborhood | 8/9 | min_separation_m=None |

### 6.3 Correct Usage

**CRITICAL:** The `weather_data_path` parameter must be a DIRECTORY path (e.g., `data/raw/camp_fire_weather/`), NOT a file path. Passing a file path (like the HRRR JSON) causes a CSV parsing error that returns all-None wind values. The function navigates from the weather directory to find the HRRR analysis CSV at `data/external/hrrr/hrrr_campfire_wind_analysis.csv`.

---

## 7. Issues Found

### CRITICAL (Fixed During Audit)

| # | Issue | Files Affected | Fix Applied |
|---|-------|---------------|-------------|
| C-1 | no_damage.csv coordinates in EPSG:3310, not WGS84 | camp_fire_no_damage.csv | Created camp_fire_no_damage_wgs84.csv with WGS84 coords |
| C-2 | dins.csv coordinates in EPSG:3857, not WGS84 | camp_fire_dins.csv | Created camp_fire_dins_wgs84.csv with WGS84 coords |
| C-3 | 8 invalid geometries in 2018 perimeter file | camp_fire_2018_perimeter.geojson | Repaired with buffer(0) |
| C-4 | 44 invalid geometries in parcel file | butte_county_parcels.geojson | Repaired with buffer(0) |

### WARNING (Require Attention)

| # | Issue | Impact | Recommendation |
|---|-------|--------|----------------|
| W-1 | Wind tool fails when weather_data_path is a file (not directory) | All wind features return None | Always pass directory path: `data/raw/camp_fire_weather/` |
| W-2 | DEM (10m) misses 495 buildings (2.1%) at edges | Terrain features return None for edge buildings | Use paradise_dem_3dep.tif as fallback (100% coverage, lower res) |
| W-3 | MTBS burn severity covers only 81.7% of buildings | 4,338 buildings have no severity data | Acceptable — burn severity is supplementary, not primary feature |

### INFO (No Action Needed)

| # | Issue | Details |
|---|-------|---------|
| I-1 | DEM CRS is EPSG:4269 (NAD83), not EPSG:4326 (WGS84) | Difference is 1-2m, negligible |
| I-2 | LANDFIRE/NLCD CRS is EPSG:5070 (Conus Albers) | GIS tools handle reprojection internally |
| I-3 | OSM buildings only 19.6% coverage | Use Microsoft Buildings (95.8%) or DINS points instead |
| I-4 | NSI match rate is 46.6% | Not all DINS structures have NSI counterparts (utility structures, etc.) |

---

## 8. Files Created During Audit

| File | Description |
|------|-------------|
| `data/processed/camp_fire_no_damage_wgs84.csv` | No-damage buildings with WGS84 coordinates (4,070 rows) |
| `data/processed/camp_fire_dins_wgs84.csv` | DINS damage buildings with WGS84 coordinates (19,558 rows) |
| `data/processed/camp_fire_2018_perimeter.geojson` | Repaired (invalid geometries fixed) |
| `data/external/butte_county_parcels.geojson` | Repaired (invalid geometries fixed) |

---

## 9. Recommendations for Demo

1. **Use `camp_fire_clean.csv` as the primary dataset** — it is clean, correctly projected, and has all vulnerability scores pre-computed.

2. **Pass weather_data_path as a directory**, not a file: `data/raw/camp_fire_weather/`

3. **Add DEM fallback logic** — when camp_fire_dem_10m.tif returns None, fall back to paradise_dem_3dep.tif for the 495 edge buildings.

4. **For building footprint matching**, use Microsoft Buildings (22,635 polygons, 95.8% coverage) over OSM (4,634, 19.6%).

5. **Handle None gracefully** in the scoring model — terrain and vegetation tools will return None for buildings outside raster extents. Use reasonable defaults or mark as "insufficient data."

6. **Consider the HRRR gap at 21z UTC** — there are 16 hours of HRRR data but hour 21 (13:00 PST) is missing. The wind tool falls back to peak wind when a specific hour is unavailable.
