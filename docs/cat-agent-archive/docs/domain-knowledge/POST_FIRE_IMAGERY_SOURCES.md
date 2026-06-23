# Post-Fire Imagery Sources: Camp Fire 2018 (Paradise, CA)

> **Fire Details:** Camp Fire, November 8, 2018 | Butte County, California | 153,336 acres | 85 fatalities | ~18,804 structures damaged/destroyed
> **Geographic Bounds:** Lat 39.62–39.86, Lon -121.78 to -121.44

---

## 1. Maxar (formerly DigitalGlobe) Open Data Program

| Attribute | Detail |
|-----------|--------|
| **Satellite** | WorldView-3 |
| **Resolution** | ~31cm panchromatic, ~1.24m multispectral |
| **Date** | November 9, 2018 (during-fire, shortwave IR penetrates smoke) |
| **Coverage** | Camp Fire burn area, Paradise, CA |
| **License** | Creative Commons Attribution 4.0 (CC BY 4.0) |
| **Format** | Cloud-Optimized GeoTIFF (ARD pipeline) |

### How to Download
- **STAC Browser:** https://radiantearth.github.io/stac-browser/#/external/maxar-opendata.s3.dualstack.us-west-2.amazonaws.com/events/catalog.json
- **AWS S3 (no account needed):**
  ```bash
  aws s3 ls --no-sign-request s3://maxar-opendata/events/
  # Look for california-wildfires or camp-fire collection
  ```
- **STAC Index:** https://stacindex.org/catalogs/maxar-open-data-catalog-ard-format#/
- **GitHub metadata:** https://github.com/opengeos/maxar-open-data/

### Notes
- Pre-event imagery also available (before Nov 8)
- WorldView-3 SWIR bands can see through smoke to reveal active fire lines
- Maxar rebranded to Vantor in 2025; URLs may redirect to vantor.com

---

## 2. USDA NAIP (National Agriculture Imagery Program)

| Attribute | Detail |
|-----------|--------|
| **Platform** | Aerial (fixed-wing aircraft) |
| **Resolution** | 0.6m (60cm) — 4-band (R, G, B, NIR) |
| **Pre-fire date** | July 18, 2018 (35 scenes covering burn area) |
| **Post-fire date** | July 9, 2020 (48 scenes covering burn area) |
| **Coverage** | Full Camp Fire burn footprint, Butte County |
| **License** | Public domain (US Government) |
| **Format** | GeoTIFF / JPEG2000 |

### How to Download
- **Google Earth Engine:** `ee.ImageCollection('USDA/NAIP/DOQQ')` — filter by date and region
- **USGS EarthExplorer:** https://earthexplorer.usgs.gov/ → Aerial Photography → NAIP
- **USDA Geospatial Data Gateway:** https://datagateway.nrcs.usda.gov/GDGHome_DirectDownLoad.aspx (search by Butte County FIPS)
- **NAIP Hub:** https://naip-usdaonline.hub.arcgis.com/

### Notes
- Best free high-resolution source for building-level damage assessment
- Used in DamageMap (Stanford) research — 96% building damage detection accuracy
- Pre-fire (2018) + post-fire (2020) pair ideal for change detection
- NIR band enables vegetation health (NDVI) analysis
- No winter 2018 post-fire NAIP — next flyover was summer 2020

---

## 3. Sentinel-2 (ESA/Copernicus)

| Attribute | Detail |
|-----------|--------|
| **Satellite** | Sentinel-2A / Sentinel-2B |
| **Resolution** | 10m (visible + NIR), 20m (red edge + SWIR), 60m (atmosphere) |
| **Revisit** | 5-day (combined A+B) |
| **Post-fire dates** | Late November–December 2018 (once smoke cleared; ~Nov 20+ for first usable scenes) |
| **Pre-fire dates** | October 2018 (pre-fire baseline) |
| **Tile** | T10TFK covers Paradise area |
| **License** | Free and open (Copernicus data policy) |
| **Format** | JP2 (JPEG2000) / GeoTIFF via processing |

### How to Download
- **Copernicus Data Space (replaces old SciHub):** https://dataspace.copernicus.eu/ → Browser or API
- **Copernicus Browser (visual):** https://browser.dataspace.copernicus.eu/
- **Sentinel Hub EO Browser:** https://apps.sentinel-hub.com/eo-browser/
- **Google Earth Engine:**
  ```javascript
  var s2 = ee.ImageCollection('COPERNICUS/S2_SR')
    .filterBounds(ee.Geometry.Point(-121.6, 39.76))
    .filterDate('2018-11-15', '2019-01-01')
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20));
  ```
- **AWS Registry:** https://registry.opendata.aws/sentinel-2/

### Key Products for Burn Assessment
- **dNBR (differenced Normalized Burn Ratio):** Pre-fire NBR minus post-fire NBR → burn severity map
- **dNDVI:** Vegetation loss mapping
- **Burn severity thresholds:** dNBR > 0.1 = burned; dNBR > 0.3 = moderate-high severity
- **UN-SPIDER GEE tutorial:** https://un-spider.org/advisory-support/recommended-practices/recommended-practice-burn-severity/burn-severity-earth-engine

### Notes
- 10m resolution insufficient for individual building detection but excellent for neighborhood-level burn severity
- 5-day revisit means multiple post-fire captures available
- Smoke may obscure early November imagery; best cloud-free scenes likely late Nov / Dec 2018
- Freely accessible via multiple platforms

---

## 4. Landsat 8 (USGS/NASA)

| Attribute | Detail |
|-----------|--------|
| **Satellite** | Landsat 8 OLI/TIRS |
| **Resolution** | 30m multispectral, 15m panchromatic |
| **Pre-fire date** | October 7, 2018 |
| **During-fire date** | November 8, 2018 (captured 4 hours after fire start, 10:45 AM local) |
| **Post-fire date** | December 26, 2018 (cloud-free) |
| **Path/Row** | 44/33 |
| **License** | Public domain (US Government) |
| **Format** | GeoTIFF |

### How to Download
- **USGS EarthExplorer:** https://earthexplorer.usgs.gov/ → Landsat → Landsat 8 OLI/TIRS C2 L2
- **Google Earth Engine:** `ee.ImageCollection('LANDSAT/LC08/C02/T1_L2')`
- **DOE Data Explorer (processed set):** https://www.osti.gov/dataexplorer/biblio/dataset/1512511 (pre/during/post-fire processed images)
- **AWS Landsat:** https://registry.opendata.aws/landsat-8/

### Notes
- Open Landsat archive = free, no restrictions
- 30m too coarse for individual buildings but useful for fire perimeter and burn severity at landscape scale
- During-fire image from Nov 8 is historically significant — captured the fire in real-time
- Illumination correction needed for steep topography in Paradise area

---

## 5. NASA JPL ARIA Damage Proxy Map (Sentinel-1 SAR)

| Attribute | Detail |
|-----------|--------|
| **Source** | Sentinel-1 SAR (Synthetic Aperture Radar) |
| **Resolution** | ~30m (33 yards x 33 yards per pixel) |
| **Pre-event images** | Before November 4, 2018 |
| **Post-event image** | November 16, 2018 |
| **Coverage** | 54 mi x 36 mi (87 km x 58 km) |
| **License** | Public domain |

### How to Access
- **NASA Disasters page:** https://disasters.nasa.gov/ (search "Camp Fire")
- **JPL ARIA media:** https://aria.jpl.nasa.gov/media/index.html
- **ArcGIS MapServer:** Camp Fire ARIA DPM vector service was hosted at `maps.disasters.nasa.gov`
- **Raw Sentinel-1 data:** https://dataspace.copernicus.eu/ (Copernicus Open Access)

### Key Features
- **SAR = weather/cloud independent** — works through smoke
- Color scale: yellow → red = increasing surface change (damage)
- Detects structural damage at neighborhood scale
- Can be used to validate/cross-reference optical damage assessments

### Notes
- This is a *derived product* (damage proxy map), not raw imagery
- Sentinel-1 raw SAR data also freely available for custom InSAR analysis
- 30m resolution limits building-level detection but excellent for block-level triage

---

## 6. Civil Air Patrol (CAP) Aerial Imagery

| Attribute | Detail |
|-----------|--------|
| **Platform** | CAP fixed-wing aircraft (oblique + nadir) |
| **Resolution** | Very high (sub-meter, varies by altitude) |
| **Date** | Days after Nov 8, 2018 (deployed by FEMA) |
| **License** | Public (through FEMA GeoPortal) |

### How to Access
- **CAP Browser:** https://disasters-geoplatform.hub.arcgis.com/pages/civil-air-patrol-cap-browser
- **FEMA GeoPortal:** https://gis-fema.hub.arcgis.com/pages/wildfires
- **CAP GIS Portal:** https://gis.cap.gov/

### Notes
- Oblique (angled) photos show building-level damage from multiple angles
- Not systematic coverage — focused on priority assessment areas
- Georeferenced but not orthorectified
- May require manual search through the CAP browser for Camp Fire event

---

## 7. NOAA Emergency Response Imagery

| Attribute | Detail |
|-----------|--------|
| **Platform** | NOAA NGS aircraft |
| **Resolution** | 0.3–0.5m |
| **Date** | Typically 1–3 days post-disaster |
| **Viewer** | https://storms.ngs.noaa.gov/ |

### Camp Fire Availability: NOT CONFIRMED
- The NOAA storms.ngs.noaa.gov archive lists 2018 events for Hurricane Michael, Hurricane Florence, and Tropical Storm Gordon
- **No Camp Fire 2018 entry found** in the NOAA ERI archive
- NOAA ERI primarily covers hurricane/coastal events; inland wildfire coverage is less common
- NOAA's 2025 California Fire (LA fires) IS listed, but 2018 Camp Fire is absent

### Alternative NOAA Data
- **NOAA Digital Coast High-Res Ortho:** https://coast.noaa.gov/digitalcoast/data/highresortho.html (may have general Butte County ortho)

---

## 8. Additional Research Datasets

### DamageMap (Stanford / Cal Poly)
- **Paper:** "DamageMap: A post-wildfire damaged buildings classifier" (ScienceDirect, 2021)
- **GitHub:** https://github.com/kkraoj/damaged_structures_detector
- **What:** Binary classifier using post-fire aerial imagery — achieves 92% accuracy on Camp Fire test set
- **Training data:** 47,543 images from 5 wildfire events, fine-tuned on Camp Fire DINS labels
- **Input:** Sub-30cm resolution GeoTIFF imagery
- **Key insight:** Works with post-fire imagery ONLY (no pre-fire needed)

### Copernicus EMS (Emergency Management Service)
- Rapid Mapping products may exist for Camp Fire
- Products: FEP (First Estimation), DEL (Delineation), GRA (Grading/severity)
- Check: https://emergency.copernicus.eu/mapping/list-of-activations-rapid

### MTBS (Monitoring Trends in Burn Severity)
- Already in our data pipeline at `/Users/jarvis-ops/geoai-triage/data/external/mtbs/`
- Provides burn severity from Landsat-derived dNBR

---

## Source Priority Matrix for CAT Ops

| Source | Resolution | Best For | Free? | Building-Level? |
|--------|-----------|----------|-------|----------------|
| **NAIP** | 0.6m | Building damage detection, change detection | Yes | Yes (with ML) |
| **Maxar Open Data** | 0.31m | Highest-res building damage, pre/post comparison | Yes (CC BY 4.0) | Yes |
| **CAP Aerial** | Sub-meter | Oblique damage views, insurance-grade evidence | Yes | Yes |
| **Sentinel-2** | 10m | Burn severity mapping (dNBR), neighborhood triage | Yes | No (block-level) |
| **ARIA DPM (SAR)** | 30m | Cloud-penetrating damage detection, rapid response | Yes | No (block-level) |
| **Landsat 8** | 30m | Landscape burn severity, fire progression | Yes | No |

### Recommended Pipeline for Evidence Packs
1. **Sentinel-2 dNBR** → Neighborhood-level burn severity triage (available within days)
2. **ARIA SAR DPM** → Cloud-independent damage confirmation (available within days)
3. **Maxar Open Data** → High-res building-level damage visual evidence
4. **NAIP pre/post** → Change detection for reconstruction status
5. **CAP oblique** → Insurance-grade damage documentation photos

---

## DINS vs Microsoft Building Footprint Coverage Analysis

Analysis run on Mac Mini (`jarvis-ops@100.126.9.91`) comparing 23,624 DINS inspection records against 22,635 Microsoft Building Footprints.

### Coverage Results

| Threshold | Matched | Percentage |
|-----------|---------|------------|
| Within 10m | 6,696 | 28.3% |
| Within 20m | 9,025 | 38.2% |
| Within 30m | 11,799 | 49.9% |
| **Within 50m** | **16,631** | **70.4%** |
| Within 100m | 22,141 | 93.7% |
| Within 200m | 23,410 | 99.1% |

### Distance Distribution

| Metric | Distance |
|--------|----------|
| Min | 0.0m |
| Median | 30.0m |
| Mean | 39.8m |
| P75 | 55.4m |
| P90 | 83.9m |
| P95 | 108.5m |
| P99 | 188.1m |
| Max | 1,136.3m |

### Coverage by Damage Category (50m threshold)

| Damage Level | Matched | Total | Match Rate |
|-------------|---------|-------|------------|
| **Destroyed (>50%)** | 12,035 | 18,804 | **64.0%** |
| Major (25-50%) | 22 | 27 | 81.5% |
| Minor (10-25%) | 92 | 101 | 91.1% |
| Affected (>0-10%) | 597 | 626 | 95.4% |
| No Damage | 3,885 | 4,066 | 95.5% |

### Geographic Bounds Comparison

| Dataset | Lat Range | Lon Range |
|---------|-----------|-----------|
| DINS | 39.6217 – 39.8625 | -121.7782 – -121.4384 |
| MS Buildings | 39.5999 – 39.8999 | -121.8005 – -121.4500 |

### Key Findings

1. **70.4% of DINS buildings have an MS footprint within 50m** — this is the practical matching threshold
2. **The destroyed category has the WORST match rate (64.0%)** — this is the most critical finding. Buildings that were completely destroyed are the hardest to match because:
   - MS Building Footprints are derived from aerial/satellite imagery and may not detect destroyed structures
   - Mobile homes, temporary structures, and small outbuildings (common in rural Paradise) may not appear in MS data
   - DINS geocoding for destroyed structures may be less accurate (no remaining structure to reference)
3. **Undamaged/minor damage buildings match at 91-96%** — MS footprints are reliable for intact structures
4. **6.3% of DINS points (1,483) have no MS building within 100m** — these are likely:
   - Mobile homes / manufactured housing
   - Small outbuildings and accessory structures
   - Structures in very rural areas outside MS coverage
   - Geocoding errors in DINS data
5. **MS footprints (22,635) vs DINS records (23,624)** — roughly balanced, suggesting good overall coverage but positional offset issues

### Implications for CAT Ops Pipeline
- Cannot rely solely on MS Building Footprints for destroyed structure identification
- Need a secondary building footprint source or pre-fire imagery for complete coverage
- Pre-fire NAIP (July 2018) could fill the gap — detect structures before destruction
- Consider using Butte County parcel data (already in external data) as supplementary location reference
- The 30m median offset suggests DINS coordinates are parcel centroids, not building centroids — spatial join should use a generous buffer (50-100m)
