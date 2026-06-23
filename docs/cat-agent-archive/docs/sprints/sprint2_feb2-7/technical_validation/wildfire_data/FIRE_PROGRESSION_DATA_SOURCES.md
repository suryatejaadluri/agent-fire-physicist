# Camp Fire 2018 - Fire Progression Data Sources

**Last Updated:** 2026-02-10
**Purpose:** Data sources for creating an animated fire progression map of the Camp Fire (Paradise, CA)

---

## SUMMARY OF DOWNLOADED DATA

| File | Size | Description | Status |
|------|------|-------------|--------|
| `NIST_TN_2135_Camp_Fire_Progression.pdf` | 72 MB | NIST Technical Note 2135 - Full fire progression timeline report | DOWNLOADED |
| `NIST_TN_2135sup_Camp_Fire_Appendix.pdf` | 453 KB | NIST TN 2135 Supplement - Appendix C (WUI Hazard Framework) | DOWNLOADED |
| `NIST_Camp_Fire_Presentation_IAFC.pdf` | 6.8 MB | NIST presentation to IAFC with progression timeline summary | DOWNLOADED |
| `nist_camp_fire_animation.gif` | 2.6 MB | NIST animated fire progression map (GIF) | DOWNLOADED |
| `nist_fire_observations_timeline.csv` | 177 KB | **1,675 timestamped fire observations** extracted from NIST report | DOWNLOADED |
| `camp_fire_daily_perimeters.geojson` | 25 MB | 28 daily fire perimeters from GeoMAC (Nov 8-25, 2018) | DOWNLOADED |
| `camp_fire_paradise_weather.csv` | 3.7 KB | Hourly weather at Paradise (Nov 7-10) from Open-Meteo ERA5 | DOWNLOADED |
| `camp_fire_jarbo_gap_weather.csv` | 3.7 KB | Hourly weather at Jarbo Gap (Nov 7-10) from Open-Meteo ERA5 | DOWNLOADED |
| `camp_fire_chico_weather.csv` | 4.1 KB | ASOS weather at Chico Airport (KCIC) Nov 7-9 from IEM | DOWNLOADED |
| `camp_fire_redbluff_weather.csv` | 11 KB | ASOS weather at Red Bluff (KRBL) Nov 7-9 from IEM | DOWNLOADED |
| `paradise_dem_3dep.tif` | 9.0 MB | USGS 3DEP DEM (~10m resolution) for Paradise area | DOWNLOADED |
| `camp_fire_perimeter.geojson` | 967 KB | Final fire perimeter (from earlier sprint) | PREVIOUSLY DOWNLOADED |
| `camp_fire_dins.csv` | 4.8 MB | CAL FIRE DINS damage inspections | PREVIOUSLY DOWNLOADED |

---

## 1. FIRE PROGRESSION TIMELINE DATA (HIGHEST PRIORITY)

### 1A. NIST Technical Note 2135 - Fire Progression Timeline (THE GOLD STANDARD)

**This is the single most important data source for fire progression.**

- **Report:** NIST Technical Note 2135 "A Case Study of the Camp Fire - Fire Progression Timeline"
- **Authors:** Alexander Maranghides, et al., NIST
- **Published:** February 2021
- **PDF (72 MB):** https://doi.org/10.6028/NIST.TN.2135
- **Direct PDF:** https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135.pdf
- **Local file:** `data/NIST_TN_2135_Camp_Fire_Progression.pdf`

#### What It Contains
- **2,200+ fire observation data points** with timestamps and locations
- 14 large-format maps showing fire progression at sub-hourly intervals
- Tables 11-32 with minute-by-minute fire spread data for 15 geographic focus regions
- Fire behavior descriptions (flame length, spread rate, spotfire distance)
- Wind observations at specific times and locations

#### Fire Progression Map Time Intervals
| Map | Time Period (PST, Nov 8-9 2018) | Duration |
|-----|----------------------------------|----------|
| Map 1 | Points of Interest / Reference | -- |
| Map 2 | 06:25 - 07:45, Nov 8 | 80 min |
| Map 3 | 07:45 - 08:30, Nov 8 | 45 min |
| Map 4 | 08:30 - 09:00, Nov 8 | 30 min |
| Map 5 | 09:00 - 10:00, Nov 8 | 60 min |
| Map 6 | 10:00 - 11:00, Nov 8 | 60 min |
| Map 7 | 11:00 - 12:00, Nov 8 | 60 min |
| Map 8 | 12:00 - 13:00, Nov 8 | 60 min |
| Map 9 | 13:00 - 14:00, Nov 8 | 60 min |
| Map 10 | 14:00 - 16:00, Nov 8 | 120 min |
| Map 11 | 16:00 - 19:00, Nov 8 | 180 min |
| Map 12 | 19:00 - 23:00, Nov 8 | 240 min |
| Map 13 | 23:00 Nov 8 - 02:00 Nov 9 | 180 min |
| Map 14 | 02:00 - 09:00, Nov 9 | 420 min |

**Total Coverage:** ~27 hours from 06:25 Nov 8 to 09:00 Nov 9

#### Maps ZIP (365 MB)
The maps can be downloaded separately as a ZIP (365 MB) from the NIST Fire Progression Timeline page:
- **URL:** https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305/nist-investigation-california-3
- The page links to individual map PDFs (~25-31 MB each) and a full maps ZIP on Google Drive
- **NOTE:** The Google Drive link was not accessible during this research session. Try downloading directly from the NIST page.

#### Extracted Timeline Data
We extracted **1,675 timestamped fire observations** from the NIST report text and saved them as CSV.
- **Local file:** `data/nist_fire_observations_timeline.csv`
- **Columns:** date, time_start, time_end, description
- **Time range:** Nov 8 06:25 to Nov 9 16:55 (PST)
- **Temporal resolution:** 5-minute windows (times rounded to 5 min by NIST)

#### Key Timeline Events (Summary)
| Time (PST) | Event |
|-------------|-------|
| 06:25 | First 911 call - fire reported near Poe Dam in Feather River Canyon |
| 06:31 | Initial dispatch |
| 06:44 | First engine reports 35 mph sustained winds, declares "potential for major incident" |
| 06:45 | Second ignition confirmed on Rim Road |
| 07:04 | IC notified of second ignition |
| 07:15 | Fire 200-300 acres, rapid rate of spread toward Concow |
| 07:25 | Spot fires igniting in Concow, homes catching fire |
| 07:40-07:45 | Spot fires near Sawmill Peak (6.3 km / 3.9 mi spotting distance) |
| 07:50-08:10 | Widespread spot fires on east side of Paradise (Pentz Rd area) |
| 08:30 | Most structures in Camelot (Concow) already burning |
| 08:30-09:00 | Fire crossing Pentz Rd, impacting evacuating traffic |
| 09:00-10:00 | Fire burning through central Paradise |
| 09:50 | Vehicles in traffic jam on Bille Rd catch fire |
| 10:00-11:00 | Fire continues through Paradise neighborhoods |
| 11:00-12:00 | Main fire activity moves through southern Paradise |
| 12:00-13:00 | Fire reaches Skyway/Clark Rd intersections |
| 14:00-16:00 | Fire spreading into Magalia and south toward foothills |

#### Geographic Focus Regions (Tables 11-32 in report)
1. Concow (Table 11)
2. Pentz Rd: Apple View Way to Dean Rd (Table 12)
3. Pentz Rd: Merrill Rd to Wagstaff Rd (Table 13)
4. Pentz Rd: Bille Rd to FRH (Table 14)
5. Pentz Rd: FRH to Skyway (Table 15)
6. Feather River Hospital (Table 16)
7. Wagstaff Rd (Table 17)
8. Bille Rd (Table 18)
9. Elliott Rd / Nunneley Rd (Tables 19-20)
10. Pearson Rd (Tables 21-22)
11. Clark Rd (Tables 23-25)
12. Skyway (Tables 26-28)
13. Neal Rd (Table 29)
14. Butte Creek Canyon / South Skyway (Table 30)
15. Valley View Dr (Table 31)
16. Foothills (Table 32)

#### Supplement
- **NIST TN 2135 Supplement:** Appendix C - Community WUI Fire Hazard Evaluation Framework
- **PDF:** https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135sup.pdf
- **Local file:** `data/NIST_TN_2135sup_Camp_Fire_Appendix.pdf`

---

### 1B. NIST Animated Fire Progression Map

- **URL:** https://www.nist.gov/image/animated-map-camp-fires-rampage
- **Local file:** `data/nist_camp_fire_animation.gif` (2.6 MB)
- Shows individual fires appearing at the time they were observed until 10:45 AM
- Based on the same dataset as TN 2135

---

### 1C. NIST Camp Fire Presentation (IAFC)

- **URL:** https://www.nist.gov/system/files/documents/2021/05/11/Camp%20Fire%20Progression%20Timeline%20IAFC%2020210429%20pdf.pdf
- **Local file:** `data/NIST_Camp_Fire_Presentation_IAFC.pdf` (6.8 MB)
- Summary presentation with key timeline graphics

---

### 1D. GeoMAC Daily Fire Perimeters

Daily fire perimeters from the GeoMAC/NIFC archive showing fire growth day-by-day.

- **Source:** NIFC ArcGIS REST API - Historic GeoMAC Perimeters 2018
- **API URL:** `https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_GeoMAC_Perimeters_2018/FeatureServer/0/query?where=incidentname+LIKE+%27%25CAMP%25%27&outFields=*&f=geojson`
- **Local file:** `data/camp_fire_daily_perimeters.geojson` (25 MB)
- **Format:** GeoJSON with polygon geometries
- **Temporal resolution:** ~1-2 perimeters per day

#### Available Perimeters (28 total, Nov 8-25):
| Date (UTC) | Acres |
|------------|-------|
| 2018-11-08 23:24 | 54,586 |
| 2018-11-09 05:30 | 70,454 |
| 2018-11-10 00:32 | 109,503 |
| 2018-11-10 04:43 | 108,838 |
| 2018-11-10 06:34 | 111,552 |
| 2018-11-11 02:40 | 114,866 |
| 2018-11-12 00:18 | 128,799 |
| 2018-11-12 06:01 | 130,394 |
| 2018-11-13 03:35 | 138,127 |
| 2018-11-13 08:23 | 128,816 |
| 2018-11-13 23:20 | 145,254 |
| 2018-11-14 08:28 | 136,636 |
| 2018-11-15 03:09 | 149,512 |
| ... | ... |
| 2018-11-25 23:52 | 153,336 (final) |

**NOTE:** The first perimeter is from 23:24 UTC on Nov 8 (already 54,586 acres), so the critical first 17 hours of rapid fire spread are NOT captured by GeoMAC daily perimeters. The NIST data fills this gap.

---

### 1E. NASA FIRMS Active Fire Data (MODIS / VIIRS)

Satellite hotspot detections that could show fire location at satellite overpass times.

- **Source:** NASA Fire Information for Resource Management System (FIRMS)
- **Portal:** https://firms.modaps.eosdis.nasa.gov/
- **Archive Download:** https://firms.modaps.eosdis.nasa.gov/download/
- **API:** https://firms.modaps.eosdis.nasa.gov/api/area/

#### Status: NOT YET DOWNLOADED - REQUIRES API KEY
To download, you need a free MAP_KEY:
1. Go to https://firms.modaps.eosdis.nasa.gov/api/map_key/
2. Enter your email to receive a free API key
3. Use the Area API:
```
https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/VIIRS_SNPP_SP/-122.5,39.5,-121.0,40.0/5/2018-11-08
https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/MODIS_SP/-122.5,39.5,-121.0,40.0/5/2018-11-08
```

#### Available Data Types
| Sensor | Resolution | Revisit | Coverage Start |
|--------|-----------|---------|----------------|
| MODIS C6.1 (Terra/Aqua) | 1 km | ~2 passes/day | Nov 2000 |
| VIIRS SNPP | 375 m | ~2 passes/day | Jan 2012 |
| VIIRS NOAA-20 | 375 m | ~2 passes/day | Jan 2018 |

**Temporal Resolution:** Each satellite passes over the area ~2 times per day (day and night), so expect 4-8 hotspot detections per day from combined sensors. Not sub-hourly, but useful for validation.

**CSV columns:** latitude, longitude, brightness, scan, track, acq_date, acq_time, satellite, confidence, version, bright_t31, frp, daynight

---

### 1F. GOES-17 Geostationary Satellite Fire Detection

GOES-17 provides ~10-minute temporal resolution for fire detection -- the highest cadence satellite data available.

- **Source:** NOAA GOES-17 ABI Level 2 Fire/Hot Spot Characterization
- **Available from:** August 27, 2018 (just 2 months before Camp Fire)
- **Temporal cadence:** 10 minutes (CONUS) or 5 minutes (mesoscale)
- **Spatial resolution:** ~2 km at nadir

#### Access Methods
1. **Google Earth Engine:** `NOAA/GOES/17/FDCC` (CONUS) or `NOAA/GOES/17/FDCF` (Full Disk)
   - Free access, requires Google Earth Engine account
   - Can filter by date, extract fire radiative power, fire mask
   - https://developers.google.com/earth-engine/datasets/catalog/NOAA_GOES_17_FDCC

2. **NOAA CLASS Archive:** https://www.avl.class.noaa.gov/
   - Raw Level 2 data in NetCDF format
   - Requires account registration

3. **AWS Open Data:** GOES data available on Amazon S3
   - `s3://noaa-goes17/ABI-L2-FDCC/` (CONUS fire detection)
   - No authentication needed for public buckets

#### Status: NOT YET DOWNLOADED
- Best accessed via Google Earth Engine for analysis
- The 10-minute cadence makes this valuable for sub-hourly fire progression

---

### 1G. GOFER Dataset (Hourly GOES-based Perimeters)

The GOES-Observed Fire Event Representation (GOFER) algorithm derives hourly fire perimeters from GOES satellite data.

- **Paper:** https://essd.copernicus.org/articles/16/1395/2024/
- **Data:** https://doi.org/10.5281/zenodo.8327264
- **Coverage:** 28 large wildfires in California, **2019-2021 ONLY**
- **NOTE:** Does NOT include the 2018 Camp Fire, but the methodology could be applied to Camp Fire GOES data

---

## 2. WIND DATA DURING THE FIRE

### 2A. Open-Meteo ERA5 Reanalysis - Paradise (DOWNLOADED)

Hourly ERA5 reanalysis weather data at the Paradise location.

- **Source:** Open-Meteo Historical Weather API (ERA5 reanalysis)
- **API URL:** `https://archive-api.open-meteo.com/v1/archive?latitude=39.7596&longitude=-121.6219&start_date=2018-11-07&end_date=2018-11-10&hourly=temperature_2m,relative_humidity_2m,wind_speed_10m,wind_direction_10m,wind_gusts_10m&timezone=America/Los_Angeles`
- **Local file:** `data/camp_fire_paradise_weather.csv`
- **Format:** CSV
- **Resolution:** Hourly, ~10 km grid
- **Variables:** temperature, relative humidity, wind speed, wind direction, wind gusts
- **Free, no API key needed**

#### Key Wind Observations at Paradise:
| Time (PST) | Wind Speed (km/h) | Direction (deg) | Gusts (km/h) | Notes |
|------------|-------------------|-----------------|---------------|-------|
| Nov 7 20:00 | 20.9 | 46 (NE) | 43.6 | Winds building |
| Nov 7 21:00 | 24.7 | 43 (NE) | 54.4 | Strong Diablo winds |
| Nov 7 23:00 | 28.2 | 51 (NE) | 61.9 | Extreme winds |
| **Nov 8 00:00** | **29.9** | **50 (NE)** | **65.9** | **Pre-ignition peak** |
| **Nov 8 01:00** | **31.4** | **49 (NE)** | **70.2** | **Near ignition time** |
| **Nov 8 02:00** | **32.2** | **50 (NE)** | **72.4** | **Extreme winds** |
| **Nov 8 03:00** | **32.0** | **52 (NE)** | **73.4** | **Peak winds** |
| Nov 8 04:00 | 28.2 | 52 (NE) | 73.1 | Still extreme |
| Nov 8 05:00 | 18.1 | 46 (NE) | 65.5 | Winds decreasing |
| Nov 8 06:00 | 11.2 | 21 (NNE) | 44.6 | **Ignition ~06:25** |
| Nov 8 07:00 | 8.6 | 22 (NNE) | 25.9 | Still gusty |
| Nov 8 08:00 | 5.8 | 270 (W) | 19.4 | Wind shift |
| Nov 8 18:00 | 21.5 | 52 (NE) | 46.4 | Evening wind return |
| Nov 8 20:00 | 30.3 | 46 (NE) | 66.2 | Second wind event |

### 2B. Open-Meteo ERA5 Reanalysis - Jarbo Gap (DOWNLOADED)

Weather at the fire origin point (higher elevation, more exposed to Diablo winds).

- **Local file:** `data/camp_fire_jarbo_gap_weather.csv`
- **Coordinates:** 39.87N, -121.63W (near Jarbo Gap)
- Winds were even stronger at Jarbo Gap, consistent with NIST first responder report of 35 mph sustained at 06:44

#### Peak winds at Jarbo Gap:
| Time (PST) | Wind Speed (km/h) | Gusts (km/h) |
|------------|-------------------|---------------|
| Nov 8 03:00 | 35.8 | 85.0 |
| Nov 8 04:00 | 34.1 | 88.2 |
| Nov 8 05:00 | 24.6 | 82.8 |

### 2C. IEM ASOS Data - Chico Airport (DOWNLOADED)

Actual surface observations from Chico Airport (KCIC), 24 km west of Paradise.

- **Source:** Iowa Environmental Mesonet (IEM)
- **API URL:** `https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=KCIC&data=all&year1=2018&month1=11&day1=7&year2=2018&month2=11&day2=9&tz=America%2FLos_Angeles&format=onlycomma&latlon=yes&elev=yes`
- **Local file:** `data/camp_fire_chico_weather.csv`
- **Format:** CSV with METAR data
- **Resolution:** Hourly METAR observations
- **Note:** Chico is in the valley -- winds were much lighter there than at Paradise/Jarbo Gap ridge

### 2D. IEM ASOS Data - Red Bluff (DOWNLOADED)

- **Local file:** `data/camp_fire_redbluff_weather.csv`
- **Station:** KRBL (Red Bluff Municipal Airport)
- Additional reference weather station, 48 records

### 2E. RAWS Station Data - Jarbo Gap (NOT DOWNLOADED)

The Jarbo Gap RAWS station (JBGC1) would have had the most relevant on-site wind data, but:
- **Station was likely burned over** -- NIST notes data became questionable after 06:00 PST Nov 9
- WRCC historical data access requires a password/access code for data >30 days old
- Synoptic Data API requires registration for historical access
- **The Jarbo Gap station data IS referenced in the NIST report and in research papers**

**How to access (manual steps):**
1. Register at https://synopticdata.com/pricing/free-trial/ for free API access
2. Use SynopticPy Python library: `pip install SynopticPy`
3. Query station JBGC1 for Nov 7-9, 2018

**Alternative:** The meteorological analysis paper includes key Jarbo Gap data:
- **Paper:** "The 2018 Camp Fire: Meteorological Analysis Using In Situ Observations and Numerical Simulations" (Atmosphere, 2020)
- **URL:** https://www.mdpi.com/2073-4433/11/1/47
- Reports: Jarbo Gap had sustained winds >12 m/s and gusts >23 m/s overnight Nov 7-8

### 2F. Research Papers with Meteorological Data

1. **"The 2018 Camp Fire: Meteorological Analysis Using In Situ Observations and Numerical Simulations"**
   - Journal: Atmosphere, 2020
   - URL: https://www.mdpi.com/2073-4433/11/1/47
   - Contains detailed wind data from multiple RAWS stations

2. **"The Synoptic and Mesoscale Evolution Accompanying the 2018 Camp Fire"**
   - Journal: Bulletin of the American Meteorological Society, 2021
   - URL: https://journals.ametsoc.org/view/journals/bams/102/1/BAMS-D-20-0124.1.xml
   - Detailed synoptic analysis of the Diablo wind event

---

## 3. TERRAIN / ELEVATION DATA

### 3A. USGS 3DEP DEM (DOWNLOADED)

Digital Elevation Model from the USGS 3D Elevation Program.

- **Source:** USGS National Map - 3DEP Elevation ImageServer
- **API URL:** `https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?bbox=-121.80,39.55,-121.40,39.95&bboxSR=4326&size=1440,1440&imageSR=4326&format=tiff&f=image`
- **Local file:** `data/paradise_dem_3dep.tif` (9 MB)
- **Format:** GeoTIFF
- **Resolution:** ~10m (1/3 arc-second) effective
- **Coverage:** Bounding box: -121.80W to -121.40E, 39.55S to 39.95N
- **Size:** 1440 x 1440 pixels

#### Getting Higher Resolution DEM
For 1-meter LiDAR-derived DEM:
1. Go to https://apps.nationalmap.gov/downloader/
2. Search for "Paradise, CA"
3. Select "Elevation Products (3DEP)" > "1 meter DEM"
4. Download individual tiles covering the area

### 3B. OpenTopography (API Rate Limited)

- **URL:** https://portal.opentopography.org/
- **Status:** API rate limited (50 calls/24hr). Register for a personal API key.
- **Available:** SRTM 30m global, USGS 3DEP 1/3 arc-second
- **API Docs:** https://portal.opentopography.org/apidocs/

---

## 4. LANDFIRE VEGETATION / FUEL DATA

### 4A. LANDFIRE FBFM40 (NOT YET DOWNLOADED)

Scott and Burgan Fire Behavior Fuel Models (40 fuel types) at 30m resolution.

- **Source:** LANDFIRE (LF 2016 Remap -- closest version to 2018 Camp Fire)
- **Portal:** https://landfire.gov/fbfm40.php
- **Data Catalog:** https://data.usgs.gov/datacatalog/data/USGS:1c685476-194e-4af6-b795-d1c366c31473

#### How to Download (Manual Steps)
1. Go to https://landfire.gov/fuel/landscape
2. Select download method: "Rectangle"
3. Draw bounding box around Paradise area
4. Select product: FBFM40 (version LF 2016 Remap / LF2.0.0)
5. Download as GeoTIFF
6. File will be ~100-400 MB depending on extent

#### ArcGIS ImageServer Access
- Available as an image service through USFS ArcGIS Hub
- https://data-usfs.hub.arcgis.com/datasets/usfs::landfire-40-scott-and-burgon-fire-behavior-fuel-models-version-200-conus-image-service

---

## 5. ADDITIONAL REFERENCE DATA

### 5A. IBHS Camp Fire Investigation Report

- **URL:** https://ibhs.org/wp-content/uploads/member_docs/camp-fire-report_ibhs-1.pdf
- Insurance Institute for Business & Home Safety post-event investigation
- Contains wind data, damage patterns, structure survival analysis

### 5B. CAL FIRE After Action Report

- **URL:** https://www.caloes.ca.gov/wp-content/uploads/Preparedness/Documents/FINAL-AAR-2018-Camp-Fire-508-Clean-Copy-11.17.25.pdf
- Official after-action review from CAL FIRE

### 5C. NIST TN 2128 - Preliminary Reconnaissance

- **URL:** https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2128.pdf
- Earlier preliminary report with field sketches and damage forms
- 132 residential structure assessments

---

## 6. FIRE SPREAD CHARACTERISTICS (from literature)

| Metric | Value | Source |
|--------|-------|--------|
| Peak fire spread rate | ~33 km/h (20.5 mph) | Various sources |
| Distance in first 12 hours | ~24 km (15 miles) | NIST |
| Acres in first 17 hours | 54,586 | GeoMAC (first perimeter) |
| Maximum spotting distance | 6.3 km (3.9 miles) | NIST TN 2135 |
| Peak sustained winds (Jarbo Gap) | >12 m/s (27 mph) | RAWS station data |
| Peak gusts (Jarbo Gap) | >23 m/s (51 mph) | RAWS station data |
| Relative humidity | <15% | Multiple sources |
| Structures destroyed | 18,804+ | CAL FIRE |
| Total area burned | 153,336 acres | CAL FIRE |

---

## 7. RECOMMENDED WORKFLOW FOR ANIMATED MAP

### Step 1: NIST Fire Progression (Sub-hourly, 06:25-09:00+)
Use the extracted `nist_fire_observations_timeline.csv` (1,675 points) to create sub-hourly fire spread contours. The NIST maps provide the visual reference for drawing isochrones.

### Step 2: GeoMAC Daily Perimeters (Day-by-day, Nov 8-25)
Use `camp_fire_daily_perimeters.geojson` (28 perimeters) for the multi-day animation after the first 24 hours.

### Step 3: GOES-17 Satellite (10-min cadence, requires GEE)
Access GOES-17 FDCC data via Google Earth Engine for 10-minute fire detection grids. This provides the highest temporal resolution for the full fire duration.

### Step 4: Wind Overlay
Use `camp_fire_paradise_weather.csv` and `camp_fire_jarbo_gap_weather.csv` for hourly wind vectors as an overlay on the animation.

### Step 5: Terrain Overlay
Use `paradise_dem_3dep.tif` as a hillshade base layer to show terrain influence on fire spread.

### Step 6: FIRMS Hotspots (Validation)
Register for FIRMS API key and download VIIRS/MODIS hotspot detections to validate the progression timeline.

---

## 8. DATA NOT YET AVAILABLE / REQUIRES MANUAL STEPS

| Data | Issue | Action Needed |
|------|-------|---------------|
| FIRMS VIIRS/MODIS CSV | Requires free API key | Register at https://firms.modaps.eosdis.nasa.gov/api/map_key/ |
| GOES-17 fire detection | Best via Google Earth Engine | Sign up at https://earthengine.google.com/ |
| Jarbo Gap RAWS wind data | WRCC requires access code for historical | Register at https://synopticdata.com/ or contact wrcc@dri.edu |
| LANDFIRE FBFM40 fuel model | Interactive download tool | Use LFPS at https://landfire.gov/fuel/landscape |
| NIST Maps ZIP (365 MB) | Google Drive link 404 | Try individual map downloads from NIST page |
| Higher-res DEM (1m) | Large tile files | Download via https://apps.nationalmap.gov/downloader/ |

---

## SOURCES CONSULTED

- [NIST Fire Progression Timeline](https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305/nist-investigation-california-3)
- [NIST TN 2135 Publication](https://www.nist.gov/publications/case-study-camp-fire-fire-progression-timeline)
- [NIST Animated Map](https://www.nist.gov/image/animated-map-camp-fires-rampage)
- [NASA FIRMS](https://firms.modaps.eosdis.nasa.gov/)
- [GOES-17 Fire Data on GEE](https://developers.google.com/earth-engine/datasets/catalog/NOAA_GOES_17_FDCC)
- [NIFC Open Data](https://data-nifc.opendata.arcgis.com/)
- [Open-Meteo Historical API](https://open-meteo.com/en/docs/historical-weather-api)
- [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/)
- [USGS 3DEP](https://apps.nationalmap.gov/3depdem/)
- [LANDFIRE](https://landfire.gov/fbfm40.php)
- [OpenTopography](https://portal.opentopography.org/)
- [Camp Fire Meteorological Analysis (Atmosphere, 2020)](https://www.mdpi.com/2073-4433/11/1/47)
- [Camp Fire Synoptic Analysis (BAMS, 2021)](https://journals.ametsoc.org/view/journals/bams/102/1/BAMS-D-20-0124.1.xml)
- [GOFER Hourly Fire Progression Dataset](https://essd.copernicus.org/articles/16/1395/2024/)
