# Earth Observation Data Sources for Wildfire Claims
## Comprehensive Inventory

**Created:** 2026-01-23
**Total Sources:** 24 (18 free, 6 commercial)

---

# CATEGORY 1: FIRE PERIMETER DATA

**What it is:** GIS polygons showing the boundaries of wildfires. Updated during active fires to show fire progression.

**Why it matters for claims:** The most critical data - tells us which properties are INSIDE the fire perimeter.

| Source | Free? | Resolution | Speed | How to Get |
|--------|-------|------------|-------|------------|
| **NIFC** | Yes | 10-30m | Daily updates | data-nifc.opendata.arcgis.com - REST API, no account |
| **NASA FIRMS** | Yes | 375m-1km | Every 3 hours | firms.modaps.eosdis.nasa.gov - Free NASA account |
| **CAL FIRE FRAP** | Yes | High | Real-time | frap.fire.ca.gov - Direct download |
| **InciWeb** | Yes | Varies | Real-time | inciweb.nwcg.gov - KML/GeoJSON |

**Best for us:** NIFC (official perimeters) + NASA FIRMS (real-time hotspots)

---

# CATEGORY 2: BUILDING FOOTPRINT DATA

**What it is:** Vector polygons showing building outlines. Tells us WHERE structures are located.

**Why it matters for claims:** Essential for identifying which STRUCTURES are within fire perimeter.

| Source | Free? | Coverage | How to Get |
|--------|-------|----------|------------|
| **Microsoft Building Footprints** | Yes | 129M+ US buildings | github.com/microsoft/USBuildingFootprints |
| **OpenStreetMap** | Yes | Varies (good in cities) | overpass-api.de or geofabrik.de |
| **Overture Maps** | Yes | Comprehensive | overturemaps.org (AWS/Azure) |
| **Google Open Buildings** | Yes | Limited US coverage | sites.research.google/open-buildings |

**Best for us:** Microsoft (most complete) + Overture (emerging standard)

---

# CATEGORY 3: SATELLITE IMAGERY (OPTICAL)

**What it is:** Pictures from space. Shows what the ground looks like. Used for burn scar mapping.

**Critical limitation:** BLOCKED BY SMOKE AND CLOUDS - cannot see through during active fires.

| Source | Free? | Resolution | Revisit | Limitation |
|--------|-------|------------|---------|------------|
| **Sentinel-2** | Yes | 10m | 5 days | Blocked by smoke |
| **Landsat 8/9** | Yes | 30m | 16 days | Blocked by smoke |
| **MODIS** | Yes | 250m-1km | Daily | Too coarse for buildings |
| **Planet** | No ($$) | 3m | Daily | Blocked by smoke, expensive |
| **Maxar** | No ($$$) | 30cm | Tasked | Blocked by smoke, very expensive |

**Best for us:** Sentinel-2 (free, good quality) - but only AFTER smoke clears

---

# CATEGORY 4: SAR IMAGERY (Radar)

**What it is:** Radar imaging that can see through clouds, smoke, and at night. Game-changer for fire assessment.

**Why it matters:** This is how ICEYE provides "before smoke clears" damage assessment.

| Source | Free? | Resolution | Can see through smoke? |
|--------|-------|------------|------------------------|
| **Sentinel-1** | Yes | 5x20m | Yes, but fire damage detection is hard |
| **ICEYE** | No ($$$) | 1-3m | Yes - direct competitor |

**Key insight:** Free Sentinel-1 SAR exists but interpreting fire damage from SAR is technically challenging. ICEYE has built proprietary AI for this.

---

# CATEGORY 5: PROPERTY/PARCEL DATA

**What it is:** Official property boundaries, addresses, owner information, assessed values.

**Why it matters:** Needed to match structures to insurance policies.

| Source | Free? | Coverage | How to Get |
|--------|-------|----------|------------|
| **County Assessor Data** | Varies | By county | County GIS websites (fragmented) |
| **Regrid** | No ($$) | Nationwide | regrid.com API |
| **Zillow/CoreLogic/ATTOM** | No ($$$) | Nationwide | Enterprise sales |

**Challenge:** No single free nationwide source. Would need to aggregate county by county or pay for Regrid.

---

# CATEGORY 6: TERRAIN DATA

**What it is:** Elevation/topography data. Shows hills, slopes, valleys.

**Why it matters:** Fire spreads faster uphill. Terrain affects fire behavior.

| Source | Free? | Resolution | How to Get |
|--------|-------|------------|------------|
| **USGS 3DEP** | Yes | 1-10m | nationalmap.gov |
| **SRTM** | Yes | 30m | earthexplorer.usgs.gov |

**Best for us:** USGS 3DEP for US applications

---

# CATEGORY 7: WEATHER DATA

**What it is:** Wind, humidity, temperature - factors that affect fire behavior.

**Why it matters:** Understanding fire intensity and spread patterns.

| Source | Free? | How to Get |
|--------|-------|------------|
| **NOAA Weather** | Yes | weather.gov, ncdc.noaa.gov APIs |
| **Fire Weather Warnings** | Yes | weather.gov/fire |

**For claims triage:** Less critical than fire perimeter + building data

---

# CATEGORY 8: VEGETATION DATA

**What it is:** Maps of vegetation type, density, fuel load.

**Why it matters:** Vegetation = fuel. Affects fire intensity and damage.

| Source | Free? | Resolution | How to Get |
|--------|-------|------------|------------|
| **LANDFIRE** | Yes | 30m | landfire.gov |
| **NDVI** | Yes | 10-30m | Derived from Sentinel-2 |

---

# SUMMARY: WHAT WE NEED FOR RULE-BASED TRIAGE

## Minimum Viable Data Stack (All Free)

| Data | Source | Purpose |
|------|--------|---------|
| Fire perimeter | NIFC + NASA FIRMS | Which area burned |
| Building footprints | Microsoft | Which structures exist |
| Property boundaries | County or Overture | Match to policies |
| Terrain | USGS 3DEP | Fire spread modeling |

## Nice to Have (Free)

| Data | Source | Purpose |
|------|--------|---------|
| Sentinel-2 imagery | Copernicus | Post-fire burn severity |
| Vegetation | LANDFIRE | Fuel load context |
| Weather | NOAA | Fire behavior context |

## Competitive Advantage (Commercial)

| Data | Source | Why |
|------|--------|-----|
| SAR imagery | ICEYE | See through smoke - but this is what ICEYE does |
| Parcel data | Regrid | Nationwide standardized parcels |

---

# KEY INSIGHT

**For rule-based triage WITHOUT satellite imagery, we have:**
- Fire perimeters (FREE) - where fire burned
- Building footprints (FREE) - where structures are
- Basic logic: structure inside perimeter = likely damaged

**What we're missing that ICEYE has:**
- Actual damage detection from SAR imagery
- AI models trained on thousands of claims

**Our potential advantage:**
- We can run IMMEDIATELY (no satellite tasking delay)
- Free data = lower cost
- But LOWER ACCURACY than ICEYE

---

*Full data in docs/EO_Data_Sources.csv*
