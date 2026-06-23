# GIS Entity Matching & Spatial Join Research

**Date:** 2026-04-09
**Purpose:** Establish best practices for building-level entity matching across geospatial datasets for wildfire damage assessment
**Related:** [[BUILDING_DAMAGE_FEATURES_RESEARCH]], [[WILDFIRE_DATA_SOURCES_INVENTORY]], [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]]

---

## 1. Industry SOPs for Building-Level Entity Matching

### The Core Problem

No universal building ID exists across datasets. FEMA uses one system, CAL FIRE another, county assessors another, Microsoft/Google/OSM footprints have no shared ID. Every organization that collects building data creates its own identifiers. Joining these datasets is a fundamental unsolved problem in GIS.

### Standard Approaches (Ranked by Reliability)

#### Tier 1: Assessor Parcel Number (APN) Matching
- **What:** Every parcel of real property in the US has an APN assigned by the county assessor. APNs are the closest thing to a universal property identifier in US real estate.
- **How it works:** Match records across datasets using APN as a common key. APNs are available in county assessor databases, many DINS records (CAL FIRE adds them via post-collection spatial join), and property tax records.
- **Strengths:** Deterministic, high accuracy, persistent over time (APNs rarely change), covers all taxable property.
- **Weaknesses:** APN identifies a *parcel*, not a *building*. Multiple buildings can exist on one parcel (house + shed + garage). Format varies by county (Butte County uses XXX-XXX-XXX, DINS uses XXX-XXX-XXX-XXX with sub-parcel suffix). APNs can change during lot splits, merges, or reassessments.
- **Coverage:** In our data, DINS has APN for 99.96% of buildings (23,613 / 23,624). Butte County parcels have APN for 100%.

#### Tier 2: Spatial Join (Point-in-Polygon)
- **What:** Drop a building's GPS point into a polygon layer (parcels, fire perimeters, census tracts) and inherit the polygon's attributes.
- **How it works:** GeoPandas `sjoin()` with predicate "within" or "intersects". PostGIS `ST_Contains()` or `ST_Within()`.
- **Strengths:** Works regardless of naming conventions or ID formats. Deterministic if geometries are clean. Fast with spatial indexes (R-tree).
- **Weaknesses:** Points on parcel boundaries can match multiple polygons (our data: 37,548 matches for 23,624 buildings due to boundary effects). Requires both datasets in the same CRS. Doesn't work if only one dataset has coordinates.
- **Coverage:** 96.8% of our DINS buildings fall within the fire perimeter polygon.

#### Tier 3: Nearest Neighbor Spatial Join
- **What:** For each record in dataset A, find the closest record in dataset B within a distance threshold.
- **How it works:** GeoPandas `sjoin_nearest()`, PostGIS KNN `<->` operator, scipy `cKDTree`.
- **Strengths:** Handles coordinate offsets between different geocoding sources. Works for point-to-point matching (DINS to NSI, DINS to MS footprints).
- **Weaknesses:** Creates many-to-one matches when datasets have different densities. Distance threshold is arbitrary. No guarantee the "nearest" record is the "correct" match. Our NSI match: only 5,133 unique NSI records for 10,998 DINS matches (2.1:1 ratio).
- **Coverage:** DINS to MS footprints: 77.6% within 50m. DINS to NSI: 46.6% within 50m.

#### Tier 4: Address Matching (String-Based)
- **What:** Normalize addresses in both datasets to a standard format, then join on matching addresses.
- **How it works:** Parse addresses into components (number, street, type, city, zip), normalize abbreviations (Dr -> Drive, St -> Street), standardize casing and whitespace, then exact or fuzzy match.
- **Tools:** `usaddress` (Python parser), `libpostal` (ML-based multinational parser), USPS Address Standardization API, SmartyStreets (commercial CASS-certified).
- **Strengths:** Intuitive, works across systems that share addresses.
- **Weaknesses:** Different geocoding sources produce different address formats. DINS `site_address` format ("1400 KILCREASE CIR PARADISE CA 95969") is completely different from Parcel `SITE_ADDR` format ("227 COHASSET LOOP") -- 0% direct match in our data. Addresses for outbuildings, sheds, mobile homes often don't have independent addresses.
- **Coverage:** 0% in our data without significant normalization work.

#### Tier 5: Fuzzy/Probabilistic Record Linkage
- **What:** Use multiple weak signals (partial address, approximate location, building type, year built) to compute a match probability.
- **How it works:** Blocking (reduce candidate pairs), comparison vectors, Fellegi-Sunter probabilistic scoring, EM-based parameter estimation.
- **Tools:** `splink` (Fellegi-Sunter at scale, DuckDB/Spark backends), `dedupe` (active learning), `recordlinkage` (Python toolkit).
- **Strengths:** Can recover matches that no single method finds. Quantifies match confidence.
- **Weaknesses:** Requires labeled training data or manual review. Complex to implement. Risk of false positives. Computationally expensive without good blocking.
- **Best for:** Linking across fundamentally different data sources (insurance claims to assessor records to damage inspections).

### Emerging Standards

#### Overture Maps GERS (Global Entity Reference System)
- Launched June 2025 by the Overture Maps Foundation (backed by Amazon, Microsoft, Meta, TomTom).
- Assigns persistent unique IDs to 2.6 billion building footprints globally.
- Building matching uses IoU (Intersection over Union) > 50% on footprint geometry.
- Conflates 7 source datasets (OSM, Microsoft, Esri, etc.) into a single canonical building.
- Bridge files connect GERS IDs back to source dataset IDs.
- **Potential for our use case:** If we can match our buildings to Overture footprints, we get a universal ID that bridges to OSM, Microsoft, and other datasets.

#### Placekey
- Universal place identifier using What@Where structure (H3 hexagon + POI descriptor).
- Works well for commercial POIs but less proven for residential buildings.
- Available via free API. QGIS plugin exists.
- Applied to 103M+ Foursquare places and 42M+ Overture places.

### FEMA's Approach to Post-Disaster Data Linking

FEMA uses Survey123 (ArcGIS-based) for electronic damage assessment collection. Field inspectors record damage at GPS coordinates. Post-collection, FEMA spatially joins damage points to building registries and parcel layers. No universal building-level linkage exists in FEMA's public data -- their Housing Assistance data is aggregated to city + zip code level (as we confirmed: camp_fire_housing_assistance.csv has 479 rows at city+zip granularity, not per-building).

### CAL FIRE DINS Data Collection Methodology

This is directly relevant to our data:
1. **Field Phase:** Inspectors visit each structure, record GPS coordinates (from handheld device), damage level, building features (roof, eaves, siding, etc.), and "field-determined" street address.
2. **Post-Processing Phase:** CAL FIRE GIS team performs a spatial join to add parcel-derived fields: APN, site address (from assessor), assessed value, year built. The `site_address` and `apn` columns in our clean file come from this spatial join, NOT from field collection.
3. **Implication:** The DINS GPS point and the parcel centroid may not align perfectly. The `street_name`/`street_number` (field-observed) may differ from `site_address` (assessor-derived). Both are "correct" but from different sources.

### NSI (National Structure Inventory) Placement Methodology

NSI is maintained by USACE, not FEMA. Key accuracy limitations:
- Structures are initially placed at parcel centroids or address geocode points, then shifted to the nearest building footprint within the same parcel.
- If multiple structures exist in a parcel, they're "stacked" into footprints by priority (schools first, then commercial, then residential).
- For areas without good footprint coverage, structures may remain at census-block-level centroids.
- **This explains our poor NSI match rate (46.6%):** NSI points in Paradise are often placed at generic census-block locations, not actual building locations. The 50m match threshold isn't enough when NSI placement error can be 100m+.

---

## 2. Our Current Data Linkage Map

### Dataset Inventory

| # | Dataset | Records | CRS | Key Join Fields |
|---|---------|---------|-----|-----------------|
| 1 | DINS Clean | 23,624 | EPSG:4326 | lat, lon, apn, site_address, globalid, objectid |
| 2 | No-Damage WGS84 | 4,070 | EPSG:4326 | latitude, longitude, GlobalID, OBJECTID |
| 3 | NSI 2.0 | 81,108 | EPSG:4326 | longitude, latitude, fd_id, bid, cbfips |
| 4 | MS Building Footprints | 22,635 | EPSG:4326 | id (UUID), geometry (Polygon) |
| 5 | Butte County Parcels | 100,616 | EPSG:4326 | PARCEL_APN, SITE_ADDR, SITE_CITY, geometry (Polygon) |
| 6 | Fire Perimeter | 1 | EPSG:4326 | geometry (MultiPolygon) |
| 7 | NIST Observations | ~1,675 | N/A | date, time, description (narrative text) |
| 8 | VIIRS Hotspots | 4,658 | EPSG:4326 | latitude, longitude, acq_date, acq_time, frp |
| 9 | Rasters (DEM, LANDFIRE, NDVI, NLCD) | N/A | Various | Queried by (lat, lon) coordinate |

### Current Join Methods and Quality

#### DINS <-> Fire Perimeter: EXCELLENT
- **Method:** Spatial contains (`shapely.contains`)
- **Match rate:** 96.8% (22,869 inside, 755 outside)
- **Quality:** Excellent. Outside buildings are almost all No Damage (744/755), which makes physical sense -- buildings outside the fire perimeter survived.
- **Code location:** `src/tools/gis_tools.py` (fire_exposure tool)

#### DINS <-> Butte County Parcels via APN: EXCELLENT
- **Method:** Attribute join on APN (first 3 segments of DINS APN match Parcel APN after stripping trailing `-000` sub-parcel suffix)
- **Match rate:** 98.1% (23,176 / 23,613 with non-null APNs)
- **Quality:** Excellent. The `normalize_apn()` function in `src/validation/parcel_matching.py` already handles this by stripping the `-000` suffix.
- **Key insight:** DINS APN format is `XXX-XXX-XXX-XXX` (15 chars, 4 segments). Parcel APN format is `XXX-XXX-XXX` (11 chars, 3 segments). The 4th segment is a sub-parcel unit number.

#### DINS <-> Butte County Parcels via Spatial Join: GOOD (with caveats)
- **Method:** Point-in-polygon (`gpd.sjoin` with predicate "within")
- **Match rate:** ~100% (nearly all DINS points fall within some parcel polygon)
- **Quality:** Good but creates duplicates. 37,548 join results for 23,624 buildings because points near parcel boundaries match multiple polygons. 15,227 unique parcels matched. Mean 2.5 buildings per parcel.
- **APN cross-validation:** Where both spatial-join APN and DINS APN exist, they agree 98.6% of the time (37,006 / 37,547). The 541 mismatches are likely boundary-effect false matches.

#### DINS <-> MS Building Footprints: MODERATE
- **Method:** Nearest neighbor (`gpd.sjoin_nearest` with distance threshold)
- **Match rate at thresholds:**
  - Within 10m: 36.4% (8,592)
  - Within 25m: 54.4% (12,852)
  - Within 50m: 77.6% (18,323)
  - Within 100m: 95.0% (22,436)
  - No match <100m: 5.0% (1,188)
- **Distance stats:** mean 25.3m, median 19.5m, p90 63.0m
- **Many-to-one problem:** Only 8,507 unique MS footprints matched (37.6% of 22,635). 55.6% of matched MS footprints serve multiple DINS buildings. Max: 40 DINS per one MS footprint.
- **Root cause:** MS footprints represent physical building outlines from satellite imagery. DINS points represent individual damage inspections. One large building footprint (e.g., apartment complex) can contain multiple DINS records. Conversely, small structures (sheds, mobile homes under tree canopy) may have no MS footprint at all.
- **Code location:** Not currently in the pipeline. The `parcel_matching.py` validation script uses MS footprints but only for recall analysis.

#### DINS <-> NSI 2.0: POOR
- **Method:** Nearest neighbor within 50m (`dins_nsi_matched.csv`)
- **Match rate:** 46.6% (10,998 / 23,624)
- **Distance stats:** mean 21.0m, median 19.0m, p90 44.4m, max 50.0m
- **Many-to-one problem:** Only 5,133 unique NSI records for 10,998 matches (2.1:1 ratio).
- **Quality issues:**
  - 339 mobile homes matched to >2 story NSI records (structure type mismatch)
  - NSI placement uses census-block centroids, not actual building locations
  - 619 matches have NSI stories > 3 (suspicious for residential Paradise)
- **Code location:** `src/tools/gis_tools.py` (_load_nsi_match function)

#### DINS <-> Address Matching: BROKEN
- **Method:** String comparison of DINS `site_address` to Parcel `SITE_ADDR`
- **Match rate:** 0.0%
- **Root cause:** Completely different formats.
  - DINS: "1400 KILCREASE CIR PARADISE CA 95969" (full address with city, state, zip)
  - Parcel: "227 COHASSET LOOP" (street address only, no city/zip)
  - Even after normalization, these don't match because the fields contain different levels of address detail.

#### DINS <-> VIIRS Hotspots: INDIRECT (no building-level join)
- VIIRS is 375m resolution satellite thermal data. Not building-level.
- 4,658 hotspots from Nov 8-21, 2018.
- Used for fire timing and intensity estimation, not building matching.
- Join method: spatial + temporal correlation (which VIIRS pixel was active when fire reached a building's location).

#### DINS <-> NIST Fire Observations: INDIRECT (no building-level join)
- 1,675 timestamped narrative observations, Nov 8-9, 2018.
- No coordinates in NIST data (observations are narrative text).
- Used for fire progression timeline reconstruction, not building matching.

#### DINS <-> Rasters: EXCELLENT (coordinate query, no join needed)
- DEM, LANDFIRE, NDVI, NLCD, MTBS burn severity
- Method: Query raster value at each building's (lat, lon) coordinate
- Coverage: 97.9-100% depending on raster extent
- No entity matching needed -- purely coordinate-based extraction
- Code location: `src/tools/gis_tools.py` (terrain, vegetation tools)

### Data Linkage Diagram

```
                                DINS Clean (23,624 buildings)
                                   |  lat, lon, apn
                    _______________/|\________________
                   /                |                 \
                  /                 |                  \
    [APN 3-seg: 98.1%]    [Spatial: 96.8%]    [Nearest Neighbor]
          |                        |                  |        \
   Butte Parcels            Fire Perimeter      MS Footprints  NSI 2.0
   (100,616)                (1 polygon)         (22,635)      (81,108)
   APN, address,                                 <50m: 77.6%  <50m: 46.6%
   geometry                                      Many:1 55.6%  Many:1 heavy
          |
    [Could bridge to]
          |
   County Assessor DB ---- (not in our data yet)
   Owner, tax value,
   building details

   Rasters (DEM, NDVI, LANDFIRE, NLCD, MTBS)
   --> Queried by coordinate, no join needed, 97-100% coverage

   VIIRS Hotspots (4,658)  --[temporal+spatial zone]--> Fire timing/intensity
   NIST Observations (1,675) --[temporal correlation]--> Fire progression
```

---

## 3. Gaps and Recommendations

### Critical Gaps

#### GAP-1: Address Matching is Completely Broken (0% match)
- **Impact:** Cannot link DINS to external address-based databases (insurance records, utility records, building permits).
- **Root cause:** DINS `site_address` includes city/state/zip; Parcel `SITE_ADDR` is street-only. Different formatting, different source (field-collected vs assessor).
- **Fix:** Normalize both using `usaddress` parser to extract components, then match on (street_number + normalized_street_name + city).

#### GAP-2: NSI Match is Too Noisy (46.6%, heavy many-to-one)
- **Impact:** Construction material, foundation type, square footage, and replacement value are unavailable or unreliable for 53.4% of buildings. Where available, 2.1 DINS buildings share the same NSI attributes.
- **Root cause:** NSI uses census-block centroids, not actual building locations. One NSI point can be the "nearest" to multiple DINS buildings.
- **Fix:** Use parcel-mediated matching instead: DINS -> APN -> Parcel polygon -> NSI points within parcel. This would eliminate cross-parcel false matches and improve the many-to-one problem.

#### GAP-3: MS Footprint Matching Has 55.6% Many-to-One Collisions
- **Impact:** Cannot reliably determine which specific footprint corresponds to which DINS inspection record.
- **Root cause:** DINS inspects individual structures (house, shed, mobile home). MS footprints detect physical building outlines. One large footprint = multiple DINS records. Some small structures (under tree canopy) have no footprint.
- **Fix:** Use IoU-based matching when DINS records have parcel geometry. Within a parcel, match DINS points to the nearest footprint, constrained to that parcel's bounds. This would reduce cross-parcel false matches.

#### GAP-4: No Assessor Database Integrated
- **Impact:** Missing building details beyond what DINS collects (bedrooms, bathrooms, exact square footage, detailed construction features, insurance value).
- **Root cause:** We don't have Butte County assessor records. The parcels GeoJSON has geometry and APN but limited attribute data.
- **Fix:** Obtain Butte County assessor rolls (available from county or commercial vendors like ParcelQuest). Join via APN.

#### GAP-5: No Overture/GERS IDs Assigned
- **Impact:** Cannot bridge to the emerging universal building ID standard.
- **Fix:** Download Overture Maps buildings for the Camp Fire area, match to our MS footprints using IoU, and attach GERS IDs. This future-proofs our dataset.

### Warning-Level Issues

#### WARN-1: APN Format Mismatch Requires Normalization
- DINS uses 4-segment APN (XXX-XXX-XXX-XXX), Parcels use 3-segment (XXX-XXX-XXX).
- The `normalize_apn()` function in `parcel_matching.py` handles this, but it should be standardized across all pipeline code.

#### WARN-2: Spatial Join Boundary Duplicates
- Point-in-polygon creates 37,548 results for 23,624 buildings (59% inflation).
- Need de-duplication logic: prefer the parcel whose APN matches the DINS APN field.

#### WARN-3: DINS Field Address vs Assessor Address Discrepancy
- `street_name`/`street_number` (field-collected by inspector) often differs from `site_address` (from assessor via spatial join).
- Example: Inspector sees "Patrick Drive" but assessor records "1400 KILCREASE CIR".
- Both are "correct" -- inspectors may note a cross-street or use a different entrance.

---

## 4. Recommended Matching Pipeline

### Phase 1: Parcel-Mediated Matching (Deterministic)

This is the highest-value improvement. Use APN as the bridge key.

```
Step 1: Normalize APNs
  - DINS: strip trailing "-000" suffix -> "050-150-111"
  - Parcels: already in 3-segment format
  - Match rate: 98.1%

Step 2: Attribute Join on APN
  DINS.apn_normalized -> Parcels.PARCEL_APN
  - Each DINS building gets parcel geometry, site address, site city
  - Multiple DINS buildings per parcel is expected (house + shed)

Step 3: Constrained Spatial Enrichment
  For each parcel:
  a) Find all MS footprints whose centroid is within the parcel polygon
  b) Find all NSI points within the parcel polygon
  c) Match DINS points to footprints/NSI WITHIN the same parcel only
  - This eliminates cross-parcel contamination
  - Many-to-one within a parcel is legitimate (multiple structures)

Step 4: Address Normalization
  - Parse DINS site_address with usaddress: extract number, street, city
  - Parse Parcel SITE_ADDR with usaddress: extract number, street
  - Match on (number + normalized_street) within same APN
  - This disambiguates multiple structures at the same parcel
```

### Phase 2: Spatial Fallback (for records without APN match)

For the 1.9% of DINS records without an APN match:

```
Step 1: Spatial join DINS point to nearest parcel within 50m
Step 2: Nearest neighbor to MS footprint within 25m
Step 3: If still unmatched, flag for manual review
```

### Phase 3: Probabilistic Linkage (for cross-source matching)

When matching against external datasets (insurance claims, building permits):

```
Step 1: Block on zip code or city (reduce candidate pairs)
Step 2: Compare:
  - Address similarity (Jaro-Winkler or token-based)
  - Spatial distance (haversine)
  - Structure type agreement
  - Year built agreement
Step 3: Fellegi-Sunter scoring via splink
Step 4: Manual review threshold (score 0.7-0.9)
Step 5: Auto-match above 0.9, auto-reject below 0.3
```

### Pipeline Architecture

```python
# Recommended pipeline (pseudocode)

class BuildingMatcher:
    """Multi-strategy building entity matcher."""

    def match_by_apn(self, dins_df, parcels_gdf):
        """Tier 1: Deterministic APN match (98.1% coverage)."""
        dins_df['apn_norm'] = dins_df['apn'].apply(normalize_apn)
        return dins_df.merge(parcels_gdf, left_on='apn_norm', right_on='PARCEL_APN')

    def match_by_spatial_join(self, dins_gdf, parcels_gdf):
        """Tier 2: Point-in-polygon with de-duplication."""
        joined = gpd.sjoin(dins_gdf, parcels_gdf, predicate='within')
        # De-duplicate: prefer parcel where APN matches
        return deduplicate_by_apn_agreement(joined)

    def match_by_footprint(self, dins_gdf, footprints_gdf, parcels_gdf):
        """Tier 3: Parcel-constrained footprint matching."""
        # For each parcel, match DINS to footprints WITHIN that parcel
        for parcel_apn, group in dins_gdf.groupby('apn_norm'):
            parcel_geom = parcels_gdf[parcels_gdf.PARCEL_APN == parcel_apn].geometry
            local_fps = footprints_gdf[footprints_gdf.within(parcel_geom)]
            # Nearest neighbor within parcel bounds only
            ...

    def match_by_address(self, dins_df, target_df):
        """Tier 4: Normalized address matching."""
        dins_df['addr_parsed'] = dins_df['site_address'].apply(parse_usps)
        target_df['addr_parsed'] = target_df['address'].apply(parse_usps)
        return fuzzy_join(dins_df, target_df, on='addr_parsed', threshold=0.85)

    def match_probabilistic(self, dins_df, target_df):
        """Tier 5: Fellegi-Sunter via splink for cross-source matching."""
        settings = {
            "link_type": "link_only",
            "comparisons": [
                cl.jaro_winkler_at_thresholds("address", [0.9, 0.7]),
                cl.distance_in_km_at_thresholds("lat", "lon", [0.05, 0.5]),
                cl.exact_match("structure_type"),
                cl.distance_function_at_thresholds("year_built", [1, 5]),
            ],
            "blocking_rules": ["l.city = r.city"]
        }
        linker = Linker(dins_df, target_df, settings, db_api=DuckDBAPI())
        return linker.predict(threshold_match_probability=0.7)
```

---

## 5. Tools and Libraries

### Spatial Operations
| Tool | Use Case | Notes |
|------|----------|-------|
| **GeoPandas** `sjoin()` | Point-in-polygon, intersects, within | Our primary tool. Fast for <1M records. |
| **GeoPandas** `sjoin_nearest()` | Nearest neighbor with distance | Used for NSI and MS footprint matching. |
| **PostGIS** | Production-grade spatial joins | Better for repeated queries on large datasets. R-tree indexed. |
| **shapely** | Geometry operations (contains, distance, IoU) | Used in gis_tools.py for perimeter analysis. |
| **pyproj** | CRS transformations | Critical for our multi-CRS data. |
| **scipy.spatial** `cKDTree` | Fast nearest neighbor for large point sets | Good for batch nearest-neighbor when GeoPandas is slow. |

### Record Linkage
| Tool | Use Case | Notes |
|------|----------|-------|
| **splink** | Probabilistic record linkage at scale | Fellegi-Sunter model, DuckDB/Spark backends. Used by UK govt. Homes England matched 30M Land Registry records. Best for cross-source matching. |
| **dedupe** | Active learning record linkage | Interactive labeling loop. Good for small datasets where you can manually label examples. |
| **recordlinkage** | Python record linkage toolkit | Building blocks: indexing, comparing, classifying. Academic-friendly. |
| **Placekey** | Universal place identifier | API-based. Better for commercial POIs than residential. Free tier available. |

### Address Normalization
| Tool | Use Case | Notes |
|------|----------|-------|
| **usaddress** | Parse US addresses into components | Probabilistic parser. "1400 KILCREASE CIR PARADISE CA 95969" -> {AddressNumber: 1400, StreetName: KILCREASE, StreetType: CIR, ...} |
| **libpostal** | ML-based multinational address parser | More robust than usaddress for edge cases. C library with Python bindings. |
| **SmartyStreets** | CASS-certified address verification | Commercial. Returns standardized USPS format + lat/lon. |
| **USPS API** | Official address standardization | Free but rate-limited. |

### Building Footprint Matching
| Tool | Use Case | Notes |
|------|----------|-------|
| **Overture Maps GERS** | Universal building IDs (2.6B buildings) | IoU > 50% matching. Bridge files to OSM/MS/Esri. Launched June 2025. |
| **IoU calculation** | Footprint geometry overlap | `shapely.intersection().area / shapely.union().area`. Standard metric. |
| **OSM matching** | Match to OpenStreetMap buildings | Research by Yu (2025): street-block-based local optimal geometric similarity. |

---

## 6. Common Pitfalls

### Many-to-One Matches
- **Our experience:** 55.6% of MS footprints matched multiple DINS records. NSI has 2.1:1 ratio.
- **Cause:** Different datasets represent different things. DINS = damage inspection per structure. MS footprint = physical building outline. One building can have multiple inspections (main house + attached garage counted separately).
- **Mitigation:** Parcel-constrained matching. Accept many-to-one within a parcel. Flag cross-parcel many-to-one as errors.

### Geocoding Source Differences
- **Our experience:** DINS GPS points come from handheld devices in the field. NSI points come from census-block centroids. MS footprints come from satellite imagery ML. These three sources can place the "same" building 50m+ apart.
- **Mitigation:** Use generous distance thresholds (25-50m) for initial matching, then validate with attribute agreement (structure type, APN).

### CRS Mismatches
- **Our experience:** DINS raw data was in EPSG:3857, no-damage in EPSG:3310, both mislabeled as "latitude/longitude". Clean file is standardized to EPSG:4326.
- **Mitigation:** Always verify CRS before any spatial operation. Convert to a common projected CRS (UTM Zone 10N for Paradise) for distance calculations.

### Temporal Changes
- **Risk:** Buildings demolished after fire, new construction, lot splits changing APNs.
- **Our situation:** All our datasets are from 2018 (Camp Fire), so temporal mismatch is minimal. But if we expand to other fires, this becomes critical.
- **Mitigation:** Always record the temporal reference date of each dataset. Prefer datasets closest in time to the fire event.

### Address Format Inconsistencies
- **Our experience:** DINS site_address includes full address with city/state/zip. Parcel SITE_ADDR is street-only. Field-collected street names differ from assessor records. 0% direct match.
- **Mitigation:** Parse into components using usaddress/libpostal, match on (number + normalized_street_name) rather than full string.

---

## 7. References

### Academic Papers
- [Geospatial Entity Resolution](https://dl.acm.org/doi/10.1145/3485447.3512026) - ACM Web Conference 2022. Transformer + Distance Embedding + Neighbourhood Attention.
- [GER-LLM: Efficient and Effective Geospatial Entity Resolution](https://aclanthology.org/2025.emnlp-main.1186.pdf) - EMNLP 2025. LLM-based with AOI-aware Spatial Blocking.
- [Entity resolution in geospatial data integration](https://dl.acm.org/doi/10.1145/1183471.1183486) - ACM GIS 2006. Foundational paper.
- [Matching Buildings on OSM to Authoritative Data](https://onlinelibrary.wiley.com/doi/10.1111/tgis.70164) - Yu 2025. Street-block-based local optimal geometric similarity.
- [Building-Level Comparison of Microsoft and Google Open Building Footprints](https://drops.dagstuhl.de/storage/00lipics/lipics-vol277-giscience2023/LIPIcs.GIScience.2023.35/LIPIcs.GIScience.2023.35.pdf) - GIScience 2023.

### Tools & Platforms
- [Splink - Probabilistic Record Linkage](https://github.com/moj-analytical-services/splink) - UK Ministry of Justice. DuckDB/Spark backends.
- [Overture Maps GERS](https://docs.overturemaps.org/gers/) - Global Entity Reference System documentation.
- [Placekey](https://www.placekey.io/) - Universal location identifier.
- [usaddress](https://github.com/datamade/usaddress) - Python US address parser.
- [GeoPandas Spatial Joins](https://geopandas.org/en/stable/gallery/spatial_joins.html) - Official documentation.
- [PostGIS Nearest Neighbor](https://postgis.net/workshops/postgis-intro/knn.html) - KNN search documentation.

### Government Sources
- [CAL FIRE DINS Data](https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data) - Official dataset description and methodology.
- [FEMA Damage Assessment Operations Manual](https://www.fema.gov/sites/default/files/2020-07/Damage_Assessment_Manual_April62016.pdf) - Standard procedures.
- [NSI Technical Documentation](https://www.hec.usace.army.mil/confluence/nsi/technicalreferences/2022/technical-documentation) - USACE placement methodology.
- [NIST WUI Fire Case Study Approach](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=958136) - Post-fire data collection best practices.
- [Geocoding Best Practices](https://spatial.usc.edu/wp-content/uploads/2014/03/gislabtr8.pdf) - USC Spatial Sciences Institute.

---

## Appendix: Our Data Match Rate Summary

| Dataset Pair | Join Method | Match Rate | Quality | Status |
|---|---|---|---|---|
| DINS -> Fire Perimeter | Spatial contains | 96.8% | Excellent | In pipeline |
| DINS -> Parcels (APN) | Attribute (3-seg APN) | 98.1% | Excellent | In parcel_matching.py |
| DINS -> Parcels (spatial) | Point-in-polygon | ~100% (with dupes) | Good | In parcel_matching.py |
| DINS -> MS Footprints | Nearest neighbor <50m | 77.6% | Moderate | Validation only |
| DINS -> MS Footprints | Nearest neighbor <100m | 95.0% | Moderate | Validation only |
| DINS -> NSI 2.0 | Nearest neighbor <50m | 46.6% | Poor | In gis_tools.py |
| DINS -> Rasters | Coordinate query | 97-100% | Excellent | In gis_tools.py |
| DINS -> Address | String match | 0% | Broken | Not implemented |
| DINS -> VIIRS | Temporal+spatial zone | N/A (indirect) | N/A | Not needed |
| DINS -> NIST Obs | Temporal correlation | N/A (indirect) | N/A | Not needed |
