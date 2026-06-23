# GIS Disaster Response Techniques for Wildfire Building Damage Prediction

**Created:** 2026-04-09
**Source:** Deep research across Esri disaster response, USFS, FEMA, Google Earth Engine, academic literature, insurance industry, and fire behavior modeling communities
**Purpose:** Identify GIS techniques, data sources, and analysis methods that could improve our agent-per-building wildfire damage prediction system
**Focus:** Techniques that help differentiate (1) buildings that survived dense neighborhood destruction and (2) modern buildings destroyed despite good construction

---

## Table of Contents

1. [Techniques Ranked by Impact](#1-techniques-ranked-by-impact)
2. [Data Sources We Are Missing](#2-data-sources-we-are-missing)
3. [Quick Wins — Implementable with Existing Data](#3-quick-wins)
4. [Future Upgrades — Require New Data](#4-future-upgrades)
5. [Detailed Technique Analysis](#5-detailed-technique-analysis)
6. [References](#6-references)

---

## 1. Techniques Ranked by Impact

### TIER 1 — High Impact, Directly Addresses Our Hardest Cases

| Rank | Technique | Impact on Agent | Addresses Case | Implementation Effort |
|------|-----------|----------------|----------------|----------------------|
| 1 | **USFS Wildfire Exposure Type Classification** | Distinguishes direct flame vs. ember/structure-to-structure exposure at 30m | #6 survivors, #2 destroyed | LOW — free download |
| 2 | **Cost-Distance Fire Travel Time Surface** | Models realistic fire arrival time at each building accounting for terrain, fuel, wind | All cases | MEDIUM — requires raster processing |
| 3 | **Fuel Connectivity / Fire Path Analysis** | Identifies continuous fuel corridors connecting wildland to specific buildings | #6 survivors (broken fuel path = survival) | MEDIUM — circuit theory on LANDFIRE |
| 4 | **Topographic Position Index (TPI) / Slope Position** | Ridgetop vs. valley vs. mid-slope classification affects fire intensity exposure | #6 survivors, #9 survivors | LOW — derived from existing DEM |
| 5 | **Burn Probability (USFS FSim)** | Pre-computed annual burn probability at 30m for every US pixel | All cases | LOW — free download |
| 6 | **Wind Terrain Amplification Modeling** | Canyon channeling, ridgetop acceleration, lee-side sheltering effects | #2 destroyed (canyon-amplified wind) | MEDIUM — WindNinja or terrain factors |
| 7 | **Topographic Wetness Index (TWI)** | Moisture proxy — wetter microtopography = less flammable vegetation | #6 survivors (moist microsite) | LOW — derived from existing DEM |
| 8 | **Viewshed / Fire Line-of-Sight Analysis** | Whether fire can "see" the building — radiant heat requires line of sight | #6 survivors (shielded by terrain) | MEDIUM — ArcGIS viewshed tool |
| 9 | **Sentinel-1 SAR Coherence Change Detection** | Through-smoke building damage detection for real-time event assessment | Post-event validation | MEDIUM — GEE processing |
| 10 | **Community Fire Behavior Modeling (Berkeley/CSU)** | Neighborhood-as-fuel cascade simulation — "super-spreader" buildings | #6 survivors, #9 survivors | HIGH — physics simulation |

### TIER 2 — Moderate Impact, Adds Valuable Context

| Rank | Technique | Impact on Agent | Addresses Case | Implementation Effort |
|------|-----------|----------------|----------------|----------------------|
| 11 | **Terrain Ruggedness Index (TRI)** | Complex terrain creates fire refugia and wind turbulence zones | #6 survivors | LOW — DEM derivative |
| 12 | **Plan/Profile Curvature** | Concave terrain collects moisture and deflects fire; convex terrain amplifies | #6 survivors | LOW — DEM derivative |
| 13 | **Distance to Road / Suppression Access** | Buildings accessible to fire crews get defended; remote buildings do not | #6 survivors (crew defended) | LOW — OSM road network |
| 14 | **Distance to Water Source** | Proximity to water bodies affects suppression capability and local humidity | #6 survivors | LOW — NHD hydrography |
| 15 | **Kernel Density of Building Damage** | Spatial autocorrelation of destruction patterns identifies cascade zones | #6 survivors (outside cascade) | LOW — post-hoc analysis |
| 16 | **dNBR/RdNBR Burn Severity at Building** | Post-fire spectral change confirms actual fire intensity at each location | Validation for all | LOW — GEE Sentinel-2 |
| 17 | **Solar Radiation Index** | Aspect-adjusted insolation proxy for vegetation dryness around building | All cases | LOW — DEM derivative |
| 18 | **Evacuation Order Timing Correlation** | Buildings in zones evacuated early may have had fire crew presence | #6 survivors | MEDIUM — IPAWS data |

### TIER 3 — Future Capabilities

| Rank | Technique | Impact on Agent | Implementation Effort |
|------|-----------|----------------|----------------------|
| 19 | **LiDAR 3D Vegetation Structure** | Actual fuel loading in 3D around each building | HIGH — data processing |
| 20 | **Pre/Post LiDAR Topographic Differencing** | Measures actual material loss per building from elevation change | HIGH — requires pre-fire baseline |
| 21 | **Esri Pretrained Deep Learning Damage Models** | Automated building damage classification from aerial/satellite imagery | MEDIUM — requires imagery |
| 22 | **Facebook/Cell Phone Mobility Data** | Evacuation compliance patterns correlated with damage | HIGH — commercial data |
| 23 | **Social Media Geotagged Damage Reports** | Crowdsourced damage intelligence for rapid triage | MEDIUM — NLP pipeline |

---

## 2. Data Sources We Are Missing

### Critical Gaps (should add immediately)

| Data Source | What It Provides | Free? | URL |
|-------------|-----------------|-------|-----|
| **USFS Wildfire Risk to Communities** | Burn probability, exposure type (direct/indirect/ember), flame length, conditional risk — all at 30m nationwide | Yes | [wildfirerisk.org/download](https://wildfirerisk.org/download/) |
| **USFS Wildfire Hazard Potential (WHP)** | Index quantifying relative potential for high-intensity, difficult-to-suppress wildfire | Yes | [ArcGIS Living Atlas](https://livingatlas.arcgis.com/) |
| **NHD (National Hydrography Dataset)** | Water body locations for distance-to-water-source calculation | Yes | [usgs.gov/nhd](https://www.usgs.gov/national-hydrography/national-hydrography-dataset) |
| **OpenStreetMap Road Network** | Road access for suppression response time modeling | Yes | [openstreetmap.org](https://www.openstreetmap.org) |
| **OpenTopography Pre/Post Fire LiDAR** | 0.5-1m DEM/DSM for topographic differencing (LA fires already available) | Yes | [opentopography.org](https://opentopography.org) |

### Valuable Additions (add when capacity allows)

| Data Source | What It Provides | Free? | URL |
|-------------|-----------------|-------|-----|
| **USFS FSim Burn Probability** | Monte Carlo simulated annual burn probability at 270m (downsampled to 30m) | Yes | [fs.usda.gov/rds](https://www.fs.usda.gov/rds/archive/catalog/RDS-2020-0016) |
| **Wildfire EGP (Emergency Geospatial Platform)** | Consolidated wildfire data catalog from FEMA | Yes | [egp.wildfire.gov](https://egp.wildfire.gov/egp/data/) |
| **USGS Circuit-Based Fire Connectivity** | Pre-computed fire connectivity rasters using Omniscape algorithm in the Great Basin | Yes | [data.usgs.gov](https://data.usgs.gov/datacatalog/metadata/USGS.6384d850d34ed907bf77957c.xml) |
| **FEMA IPAWS Alert Archive** | Evacuation order boundaries with timestamps | Yes | [fema.gov](https://www.fema.gov) |
| **Synoptic/MesoWest Dense Weather** | 170K+ weather station observations for hyperlocal wind reconstruction | Free tier | [synopticdata.com](https://synopticdata.com) |

---

## 3. Quick Wins

These can be implemented with data we already have (DEM, LANDFIRE, building footprints) or freely downloadable datasets, using standard GIS libraries (rasterio, scipy, numpy, geopandas).

### 3.1 Topographic Position Index (TPI)

**What it does:** Classifies each building's terrain position as ridgetop, upper slope, mid-slope, lower slope, valley bottom, or flat. Fire behavior differs dramatically by position — ridgetops experience wind acceleration and intense updrafts; valley bottoms may be sheltered but can trap heat.

**Why it matters for our agent:** A building on a ridgetop in the path of an uphill fire faces extreme intensity. A building in a sheltered valley perpendicular to fire spread may survive. This could explain Case #6 (survivor in destroyed neighborhood — possibly in a micro-sheltered position).

**Data needed:** USGS 3DEP DEM (already have).

**Implementation:**
```python
# TPI = elevation - mean elevation within radius
from scipy.ndimage import uniform_filter
tpi = dem - uniform_filter(dem, size=neighborhood_radius)
# Classify: tpi > threshold = ridgetop, tpi < -threshold = valley
```

**Libraries:** rasterio, scipy.ndimage, numpy

---

### 3.2 Topographic Wetness Index (TWI)

**What it does:** Estimates where water accumulates on the landscape. TWI = ln(contributing_area / tan(slope)). Higher TWI = wetter conditions = less flammable vegetation = potential fire refugia.

**Why it matters for our agent:** Buildings in locations with high TWI have naturally moister surrounding vegetation that is harder to ignite. This is a micro-scale moisture proxy that our current canopy/NDVI features do not capture.

**Data needed:** USGS 3DEP DEM (already have).

**Implementation:**
```python
# TWI requires flow accumulation + slope
import richdem as rd
dem_rd = rd.LoadGDAL("dem.tif")
slope = rd.TerrainAttribute(dem_rd, attrib='slope_radians')
flow_acc = rd.FlowAccumulation(dem_rd, method='D8')
twi = np.log((flow_acc + 1) / np.tan(slope + 0.001))
```

**Libraries:** richdem, rasterio, numpy

---

### 3.3 Terrain Ruggedness Index (TRI) and Plan/Profile Curvature

**What it does:** TRI measures elevation variability in a neighborhood (rugged terrain creates wind sheltering and fire breaks). Plan curvature measures terrain convergence/divergence (concave = moisture collecting; convex = exposed). Profile curvature affects fire acceleration upslope.

**Why it matters for our agent:** Rugged terrain creates micro-refugia. Concave terrain positions are more likely to be fire refugia (confirmed by multiple studies). Buildings on convex hilltops are exposed.

**Data needed:** USGS 3DEP DEM (already have).

**Implementation:**
```python
# TRI = mean absolute difference between center cell and neighbors
from scipy.ndimage import generic_filter
tri = generic_filter(dem, lambda x: np.mean(np.abs(x - x[4])), size=3)
# Curvature via second derivatives of DEM
```

**Libraries:** rasterio, scipy.ndimage, richdem (for curvature)

---

### 3.4 Solar Radiation Index (Aspect-Adjusted)

**What it does:** Converts aspect into an index of solar radiation exposure. South/southwest-facing slopes (Northern Hemisphere) receive more sun = drier fuels = more fire-susceptible. Formula: SRI = cos(aspect - 225) to maximize at SW exposure.

**Why it matters for our agent:** We already have aspect, but SRI encodes the physical mechanism (fuel drying) rather than raw compass direction. Buildings on SW-facing slopes surrounded by sun-dried vegetation face higher fire intensity.

**Data needed:** Aspect raster (already derived from DEM).

**Implementation:**
```python
sri = 0.5 * (1 + np.cos(np.radians(aspect - 225)))
# Values 0 (NE-facing, moist) to 1 (SW-facing, dry)
```

**Libraries:** numpy

---

### 3.5 USFS Wildfire Exposure Type Integration

**What it does:** Classifies each building as receiving DIRECT wildfire exposure (flame front from adjacent wildland), INDIRECT exposure (embers and structure-to-structure ignition), or MINIMAL exposure. Available as 30m raster, free.

**Why it matters for our agent:** This is exactly the distinction our agent struggles with. Direct-exposure buildings face different physics (radiant heat + flame contact) than indirect-exposure buildings (ember rain + cascade). Different survival strategies apply:
- Direct exposure: defensible space and hardening matter most
- Indirect exposure: structure separation distance and neighbor vulnerability matter most

**Data needed:** Download from [wildfirerisk.org](https://wildfirerisk.org/download/) — state GeoTIFFs.

**Implementation:**
```python
# Point-sample the exposure type raster at each building location
import rasterio
with rasterio.open('exposure_type_CA.tif') as src:
    exposure = [val[0] for val in src.sample(building_coords)]
# 1 = direct, 0-1 = indirect (higher = closer to direct), 0 = minimal
```

**Libraries:** rasterio, geopandas

---

### 3.6 Distance to Road (Suppression Access)

**What it does:** Calculates distance from each building to the nearest road, weighted by road class. Buildings close to maintained roads are more likely to receive firefighter protection during a wildfire event.

**Why it matters for our agent:** In the Camp Fire, firefighters could only defend buildings they could reach. Buildings at the end of long driveways or on inaccessible ridges received no suppression. This could explain Case #6 survivors — buildings on main roads that fire crews actively defended.

**Data needed:** OpenStreetMap road network (free) or TIGER/Line roads (Census).

**Implementation:**
```python
import osmnx as ox
# Download road network for fire area
G = ox.graph_from_bbox(north, south, east, west, network_type='drive')
# For each building, find nearest road edge and distance
nearest_edge = ox.nearest_edges(G, building_lons, building_lats)
```

**Libraries:** osmnx, networkx, geopandas

---

### 3.7 Distance to Water Source

**What it does:** Calculates distance from each building to nearest water body (river, lake, pond, reservoir). Proximity to water affects: (1) suppression water availability, (2) local humidity/microclimate, (3) natural firebreak.

**Why it matters for our agent:** Water bodies serve as natural fire breaks and suppression water sources. A building adjacent to a creek or pond has a natural barrier on at least one side.

**Data needed:** NHD (National Hydrography Dataset) — free from USGS.

**Implementation:**
```python
import geopandas as gpd
nhd = gpd.read_file('NHD_waterbody.shp')
# Calculate distance from each building to nearest water feature
distances = buildings.geometry.apply(lambda pt: nhd.distance(pt).min())
```

**Libraries:** geopandas, shapely

---

### 3.8 Burn Probability and Hazard Potential Integration

**What it does:** Integrates pre-computed USFS burn probability (annual probability of wildfire at each pixel, 30m) and Wildfire Hazard Potential (index of potential for high-intensity fire). These are Monte Carlo simulation outputs from thousands of fire years.

**Why it matters for our agent:** Our current distance-to-fire-perimeter feature is binary (inside/outside). Burn probability gives a continuous gradient that accounts for terrain, fuel, and historical weather patterns. A building in a high-burn-probability zone that is also inside the perimeter faced a near-certain fire arrival.

**Data needed:** Download from [wildfirerisk.org](https://wildfirerisk.org/download/) and USFS Research Data Archive.

**Implementation:**
```python
# Sample burn probability and WHP at each building
with rasterio.open('burn_probability_CA.tif') as src:
    bp = [val[0] for val in src.sample(building_coords)]
with rasterio.open('whp_CA.tif') as src:
    whp = [val[0] for val in src.sample(building_coords)]
```

**Libraries:** rasterio

---

## 4. Future Upgrades

These require new data acquisition, complex processing pipelines, or commercial data access.

### 4.1 Cost-Distance Fire Travel Time Surface

**What it does:** Creates a friction surface where each cell's "cost" represents how difficult it is for fire to travel through (based on fuel type, moisture, slope, wind). Then computes least-cost travel time from fire ignition point to every building. Unlike Euclidean distance, this accounts for the fact that fire travels faster downwind, uphill, and through dry continuous fuel.

**Why it matters for our agent:** Euclidean distance is a poor proxy for fire exposure. Two buildings at the same distance from the fire perimeter may face very different fire arrival times — one is upwind through wet fuel, the other is downwind through dry grass. This is the single most impactful upgrade for exposure modeling.

**Data needed:** LANDFIRE fuel models (have), DEM (have), HRRR wind (have), gridMET fuel moisture (have). Need to create fire spread rate raster.

**Implementation approach:**
1. Use Rothermel spread model to compute rate-of-spread (ROS) at each 30m cell
2. Convert to cost surface: cost = 1/ROS (slower spread = higher cost)
3. Apply ArcGIS Cost Distance or scipy-based Dijkstra from fire origin
4. Result: estimated minutes-to-arrival at each building

**Libraries:** FlamMap (standalone), or custom Python with Rothermel equations + scipy.sparse.csgraph.shortest_path

**Estimated effort:** 2-3 days for MVP

---

### 4.2 Fuel Connectivity Analysis (Circuit Theory)

**What it does:** Uses electrical circuit theory (Omniscape algorithm) to model fire as "current" flowing through a landscape of varying conductance (fuel-based). Identifies corridors where fire flow concentrates and barriers where it is blocked. Buildings in high-connectivity corridors face higher exposure; buildings behind barriers survive.

**Why it matters for our agent:** This directly explains Case #6 (survivor in destroyed neighborhood). If a road, parking lot, irrigated lawn, or rock outcrop breaks the fuel path between the fire front and a specific building, that building may survive even as its neighbors (connected to fire via fuel) are destroyed.

**Data needed:** Fire spread rate raster (from LANDFIRE + Rothermel), building locations.

**Implementation approach:**
1. Create conductance surface from fire rate of spread
2. Run Omniscape algorithm (Julia package, or Python port)
3. Extract current density at each building location
4. High current density = high fire flow connectivity = high exposure

**Tools:** Omniscape.jl (Julia), or Circuitscape Python wrapper

**Estimated effort:** 3-5 days

**Reference:** USGS has pre-computed circuit-based fire connectivity for the Great Basin at 270m resolution.

---

### 4.3 Wind Terrain Amplification (WindNinja Integration)

**What it does:** Models how terrain modifies wind speed and direction at fine resolution. Canyons channel wind (increasing speed 2-3x), ridgetops accelerate wind, lee sides create turbulence and sheltering. Standard HRRR wind at 3km misses these effects.

**Why it matters for our agent:** The Camp Fire was driven by northeast Jarboa winds channeled through the Feather River Canyon. Buildings in the canyon experienced wind speeds far exceeding the regional average. This could explain Case #2 (modern building destroyed despite good construction — located in a wind amplification zone).

**Data needed:** DEM (have), HRRR wind (have).

**Implementation approach:**
1. WindNinja (USFS tool) — downscales coarse wind to DEM resolution
2. Input: DEM + regional wind speed/direction
3. Output: fine-resolution wind speed and direction grids
4. Alternative: terrain-based wind speed factors (simpler)

**Tools:** WindNinja (open-source CLI), or simplified terrain factor equations:
```python
# Terrain wind speed factor based on TPI and aspect relative to wind
wind_factor = base_wind * (1 + 0.5 * tpi_normalized) * alignment_factor
```

**Estimated effort:** 2 days for simplified version, 1 week for WindNinja integration

---

### 4.4 Viewshed / Fire Line-of-Sight Analysis

**What it does:** Determines whether there is a direct line of sight between the fire front and each building. Buildings "visible" to the fire receive radiant heat; buildings blocked by terrain ridges, berms, or other obstacles are shielded.

**Why it matters for our agent:** Radiant heat transfer requires line of sight. A building just behind a small ridge may be completely shielded from the radiant heat of an approaching fire, even though it is close in Euclidean distance. This is another potential explanation for Case #6 survivors.

**Data needed:** DEM (have), fire front locations (from perimeter data).

**Implementation approach:**
1. Use fire perimeter edge as "observer" points
2. Run viewshed analysis from fire front to each building
3. Score: fraction of fire perimeter that has line of sight to building
4. Zero visibility = radiant heat shielded

**Libraries:** GRASS GIS r.viewshed, or Python with custom ray-tracing on DEM

**Estimated effort:** 2-3 days

---

### 4.5 LiDAR-Based 3D Vegetation Structure

**What it does:** Uses airborne LiDAR point clouds to measure actual 3D vegetation structure around each building: canopy height, canopy base height, ladder fuels, crown bulk density, understory density. Far more accurate than 30m LANDFIRE rasters.

**Why it matters for our agent:** LANDFIRE at 30m averages vegetation across a large area. LiDAR reveals that Building A has a dense shrub layer under its deck while Building B has bare ground — a distinction invisible at 30m. This is the highest-fidelity vegetation data possible.

**Data needed:** USGS 3DEP LiDAR point clouds (free but large, available for many areas). Pre-fire LiDAR for Camp Fire area collected in 2016 at 1m resolution available from OpenTopography.

**Implementation approach:**
1. Download LiDAR tiles for fire area from USGS/OpenTopography
2. Process point cloud: ground classification, height normalization
3. Extract vegetation metrics in zones around each building (0-5m, 5-15m, 15-30m, 30-100m)
4. Metrics: mean canopy height, canopy cover %, understory density, ladder fuel presence

**Libraries:** laspy, pdal, whitebox (Python), or lidR (R)

**Estimated effort:** 1-2 weeks (data download + processing pipeline)

---

### 4.6 Pre/Post Fire LiDAR Topographic Differencing

**What it does:** Subtracts pre-fire elevation from post-fire elevation to detect building destruction (negative elevation change where structures stood) and vegetation loss. Used by OpenTopography for the 2025 LA fires with 0.5m resolution.

**Why it matters for our agent:** This provides ground-truth building damage at sub-meter resolution — far better than satellite-based dNBR or even DINS inspections. Can detect partial damage (roof collapse vs. total loss).

**Data needed:** Pre and post-fire LiDAR. Available for 2025 LA fires from OpenTopography (free).

**Reference:** [OpenTopography LA Fires Data](https://opentopography.org/blog/using-lidar-understand-impacts-2025-palisades-and-eaton-fires-los-angeles-ca)

- Pre-fire DTM/DSM: 1m resolution (2016 USGS 3DEP)
- Post-fire DEM: 0.5m resolution (NV5/ALERTCalifornia, Jan 21-22, 2025)
- Analysis uses Nuth and Kaab (2011) horizontal alignment via xDEM Python package

---

### 4.7 Sentinel-1 SAR Coherence Change Detection

**What it does:** Computes SAR interferometric coherence between pre-fire and post-fire image pairs. Coherence drops where buildings are destroyed (surface structure changes). Works through smoke, clouds, at night — unlike optical sensors.

**Why it matters for our agent:** During active fires, optical satellites are blinded by smoke. SAR can detect building destruction in near-real-time (6-day Sentinel-1 repeat cycle). This enables rapid claims triage before smoke clears.

**Implementation approach:**
1. Download pre/post Sentinel-1 SLC pairs from Copernicus
2. Co-register and compute interferometric coherence
3. Calculate coherence change per building footprint
4. Threshold: coherence drop > 0.3 = likely destruction

**Tools:** SNAP (ESA), Google Earth Engine, or openEO on Copernicus Data Space

**Reference:** Coherence Change-Detection with Sentinel-1 for Natural and Anthropogenic Disaster Monitoring in Urban Areas (Remote Sensing, 2018)

---

### 4.8 Esri Pretrained Deep Learning Models

**What it does:** Esri provides 75+ pretrained GeoAI models for ArcGIS, including:
- **Building damage assessment:** ResNet34-based classifier (damaged vs. undamaged) — 95% accuracy on Lahaina fire
- **Wildfire delineation:** Segments wildfire-affected areas from Sentinel-2
- **Building footprint extraction:** For areas without existing footprint data

**Why it matters for our agent:** Could automate post-fire damage classification from freely available aerial imagery (NAIP, Sentinel-2). Alternative to ICEYE for damage ground truth.

**Tools:** ArcGIS Pro (commercial) or arcgis.learn Python library

---

### 4.9 Community Fire Behavior Modeling

**What it does:** UC Berkeley (Gollner 2024) and CSU models simulate fire spread THROUGH communities by treating buildings as fuel sources. Three mechanisms: direct flame contact, radiation, and firebrand ignition. Identifies "super-spreader" buildings that amplify cascade. 85% accuracy on fire perimeters, 70% on damaged houses for Berkeley model. 86% for CSU on Camp Fire.

**Why it matters for our agent:** Our current cascade model uses density and separation distance only. These physics-based community models show that building materials, wind direction, firebrand generation potential, and the exact spatial arrangement all determine which buildings cascade and which act as firebreaks.

**Reference:** [Berkeley Engineering (2024)](https://engineering.berkeley.edu/news/2024/09/new-model-sheds-light-on-how-wildfires-spread-through-communities/)

---

## 5. Detailed Technique Analysis

### 5.1 Esri Disaster Response Ecosystem

Esri's wildfire disaster response includes:

1. **Wildfire Aware App** — real-time monitoring using VIIRS thermal hotspots from Living Atlas
2. **Damage Assessment Deep Learning** — ResNet34 trained on post-disaster aerial imagery
3. **Wildfire Delineation Model** — segments active fire areas from Sentinel-2
4. **ArcGIS Hub** — FEMA's Geospatial Resource Center hosts wildfire data catalog
5. **3D Damage Visualization** — 2D/3D dashboards integrating ICEYE SAR with building data

**Key workflow:** Pre-fire baseline (building footprints, property data) + post-fire imagery (satellite, aerial, drone) + deep learning classification = automated damage inventory.

**What we can learn:** Their workflow confirms that building footprint data + overhead imagery + ML classification is the established approach. Our physics-based agent adds the "why" that these systems lack.

### 5.2 Google Earth Engine (GEE) Techniques

**For our agent, the most relevant GEE techniques are:**

1. **dNBR / RdNBR / RBR Burn Severity Composites**
   - Pre/post fire NBR differencing using Sentinel-2 (10m) or Landsat (30m)
   - UN-SPIDER recommends mean compositing approach (stack all valid pixels over date range)
   - Three metrics: dNBR (absolute change), RdNBR (relativized), RBR (relativized burn ratio)
   - Can be computed per-building by extracting pixel values at building centroids
   - **Quick win:** Use as post-event validation layer for our predictions

2. **Sentinel-1 SAR Burned Area Detection**
   - Backscatter change (VV and VH polarization) between pre/post fire
   - Statistical analysis + unsupervised classification without fixed thresholds
   - Works through smoke — critical for active-fire assessment
   - Pre/post averaging reduces speckle noise

3. **Object-Based Rapid Damage Classification**
   - Combines Sentinel-2 spectral features with building footprint objects
   - Auto-generates training samples from extreme spectral changes
   - Published accuracy: 92-96% on multiple wildfires

### 5.3 Insurance Industry GIS Practices

**How Verisk, RMS, and AIR use GIS:**

1. **Stochastic Event Catalogs**
   - Monte Carlo simulation of thousands of hypothetical "fire years"
   - Each simulation varies ignition location, weather, and wind
   - Output: probabilistic loss exceedance curves per portfolio

2. **Industry Exposure Databases (IEDs)**
   - Multi-disciplinary teams (engineers, GIS specialists, economists, construction cost estimators)
   - Building-level attributes: construction class (100+ types), occupancy, height, age, replacement cost
   - **Key insight:** Insurers classify buildings into 100+ construction classes for fire vulnerability

3. **Wildfire Spread Modeling**
   - Semi-empirical models capturing all major fire spread methods
   - Explicit WUI modeling for structure-to-structure spread
   - Suppression effects modeled (unique — most academic models ignore suppression)
   - Terrain, fuel, and wind interactions

4. **California Regulatory Context**
   - Verisk was first to complete CA PRID (Prior Rate and Indication Determination) process for wildfire cat models (2025)
   - California now allows catastrophe models for insurance ratemaking
   - This validates the market need for building-level wildfire damage prediction

### 5.4 Fire Refugia Science

**Key findings applicable to building survival:**

Fire refugia research identifies locations that remain unburned or experience low-severity fire. The same principles apply to building survival:

- **Aspect is 2x more important** than any other topographic variable for refugia prediction
- **Concave topographic positions** (valley bottoms, gullies, swales) are most likely refugia
- **Northern aspects** (in Northern Hemisphere) retain more moisture
- **Steep catchment slopes** (paradoxically) create refugia in adjacent valleys
- **Topographic convergence** (TWI) identifies moisture accumulation zones
- **Predictability varies by fire weather:** ROC-AUC 0.77 under moderate conditions, 0.63-0.68 under extreme conditions

**Implication:** Under extreme fire weather (like Camp Fire), topographic refugia effects are reduced but not eliminated. Buildings in favorable topographic positions still have measurably higher survival rates.

### 5.5 FEMA / CAL FIRE Official GIS Workflows

**FEMA's approach:**
- Pre-disaster "static GIS" baseline: population density, demographics, property parcels, DEMs, flood plains, critical infrastructure
- Hazus-MH now integrated with ArcGIS Pro — provides hazard analysis for flood, earthquake, hurricane, and tsunami (wildfire module is limited)
- FEMA Wildfire Data Catalog on ArcGIS Hub consolidates available data
- FEMA Geospatial Resource Center hosts wildfire hazard overview dashboards

**CAL FIRE's approach:**
- DINS data collected by field inspectors using mobile devices
- Fire and Resource Assessment Program (FRAP) provides GIS data:
  - Fire Hazard Severity Zones (FHSZ)
  - FRAP vegetation mapping (more detailed than LANDFIRE for CA)
  - Burn severity viewer (RdNBR/CBI for fires 1000+ acres)
- GIS Mapping and Data Analytics team maintains statewide datasets

**Key insight:** FEMA's Hazus wildfire module is underdeveloped compared to flood/earthquake. This is a market gap — there is no standard FEMA tool for building-level wildfire damage estimation.

---

## 6. References

### Esri Disaster Response
- [Esri Wildfire Disaster Response Program](https://www.esri.com/en-us/disaster-response/disasters/wildfires)
- [Satellite Imagery and GIS During Wildfires — ArcNews Spring 2025](https://www.esri.com/about/newsroom/arcnews/as-wildfires-raged-satellite-imagery-and-gis-helped-fill-in-information-gaps)
- [Pretrained Geospatial AI Models for Disaster Response](https://www.esri.com/arcgis-blog/products/arcgis-pro/public-safety/new-pretrained-geospatial-ai-models-for-disaster-response)
- [GIS and Deep Learning for Damage Assessments (Lahaina)](https://www.esri.com/about/newsroom/arcuser/lahaina)
- [GIS and AI for Precise Damage Assessments](https://www.esri.com/en-us/industries/blog/articles/gis-and-artificial-intelligence-for-precise-damage-assessments)
- [Backbone of Wildfire Intelligence: Foundational Layers](https://www.esri.com/en-us/industries/blog/articles/the-backbone-of-wildfire-intelligence-foundational-layers-for-analysis-and-action)
- [Wildfire Hazard Potential with Demographics in Living Atlas](https://www.esri.com/arcgis-blog/products/arcgis-online/analytics/wildfire-hazard-potential-demographics)
- [AI Revolution in Wildfire Recovery — StoryMap](https://storymaps.arcgis.com/stories/fb2b758eb64c4938820fea3ba93d451e)
- [Camp Fire (2018) Case Study StoryMap](https://storymaps.arcgis.com/stories/009c461b833d4de4a512719f239d5fb3)

### USFS & Government Data
- [Wildfire Risk to Communities — Downloads](https://wildfirerisk.org/download/)
- [USFS Wildfire Risk Data Archive](https://www.fs.usda.gov/rds/archive/catalog/RDS-2020-0016)
- [FlamMap — USFS Fire Modeling](https://research.fs.usda.gov/firelab/projects/flammap)
- [USGS Circuit-Based Fire Connectivity — Great Basin](https://data.usgs.gov/datacatalog/metadata/USGS.6384d850d34ed907bf77957c.xml)
- [CAL FIRE DINS Data](https://gis.data.cnra.ca.gov/datasets/CALFIRE-Forestry::cal-fire-damage-inspection-dins-data)
- [CAL FIRE GIS Mapping and Data Analytics](https://www.fire.ca.gov/what-we-do/fire-resource-assessment-program/gis-mapping-and-data-analytics)
- [CAL FIRE FRAP GIS Data](https://frap.fire.ca.gov/mapping/gis-data/)
- [FEMA Wildfire Data Catalog](https://gis-fema.hub.arcgis.com/datasets/FEMA::wildfire-data-catalog)
- [Wildfire EGP Data Portal](https://egp.wildfire.gov/egp/data/)

### Satellite & Remote Sensing
- [UN-SPIDER: Burn Severity Mapping in GEE](https://un-spider.org/advisory-support/recommended-practices/recommended-practice-burn-severity/burn-severity-earth-engine)
- [Near Real-Time Wildfire Monitoring with Sentinel-1 SAR — Nature Scientific Reports](https://www.nature.com/articles/s41598-019-56967-x)
- [Coherence Change-Detection with Sentinel-1 — Remote Sensing (2018)](https://www.mdpi.com/2072-4292/10/7/1026)
- [Rapid Wildfire Damage Estimation Using Sentinel-2 on GEE](https://www.sciencedirect.com/science/article/pii/S1569843223004521)
- [Sentinel-2 Burn Severity in Mizoram](https://www.sciencedirect.com/science/article/abs/pii/S2352938524001435)
- [GEE SAR Change Detection Tutorial — Google Developers](https://developers.google.com/earth-engine/tutorials/community/detecting-changes-in-sentinel-1-imagery-pt-1)

### LiDAR & 3D Analysis
- [OpenTopography: 2025 LA Fires LiDAR Analysis](https://opentopography.org/blog/using-lidar-understand-impacts-2025-palisades-and-eaton-fires-los-angeles-ca)
- [LiDAR for Fuel Bulk Density Estimation](https://www.sciencedirect.com/science/article/pii/S0168192324004544)
- [LiDAR + Deep Learning for Building Damage Classification](https://www.tandfonline.com/doi/full/10.1080/17538947.2024.2441934)
- [LiDAR Mapping in Disaster Management](https://www.mavdrones.com/lidar-mapping-in-disaster-management-response/)

### Fire Behavior Modeling
- [Technosylva — Real-Time Community Wildfire Exposure](https://technosylva.com/measuring-wildfire-exposure-to-communities-is-possible-in-real-time/)
- [FlamMap Landscape Burn Probability Technical Docs](https://iftdss.firenet.gov/firenetHelp/help/pageHelp/content/20-models/lbp/techdoclbp.htm)
- [Wind-Terrain Effects on Wildfire Propagation (Fire Channelling)](https://www.researchgate.net/publication/262993730_Wind-terrain_effects_on_the_propagation_of_wildfires_in_rugged_terrain_fire_channelling)
- [Canyon Fire Behavior — Physics-Based Modeling](https://www.sciencedirect.com/science/article/abs/pii/S1540748925000161)
- [Fuel Connectivity Analysis — USFS PSW](https://www.fs.usda.gov/psw/publications/drury/psw_2019_drury003.pdf)
- [Wildfire Spread Coupling with Connectivity Analysis](https://nhess.copernicus.org/articles/22/3917/2022/)

### Building Damage Prediction Models
- [UC Berkeley Community Fire Spread Model (2024)](https://engineering.berkeley.edu/news/2024/09/new-model-sheds-light-on-how-wildfires-spread-through-communities/)
- [CSU Building Survival Prediction Model](https://engr.source.colostate.edu/csu-researchers-design-model-that-predicts-which-buildings-will-survive-wildfire/)
- [Modeling Neighborhoods as Fuel — Fire Technology (2025)](https://link.springer.com/article/10.1007/s10694-025-01773-3)
- [California Communities Can Reduce Wildfire Damage by Half — Berkeley News](https://news.berkeley.edu/2025/08/28/california-communities-can-reduce-wildfire-damage-by-half-heres-how/)

### Machine Learning & Feature Engineering
- [Wildfire Risk Prediction Survey — Deep Learning](https://arxiv.org/html/2405.01607v5)
- [Geospatial ML for Wildfire Risk — IEEE](https://ieeexplore.ieee.org/document/10612760/)
- [Spatial Autocorrelation in Wildfire Prediction Models — Scientific Reports](https://www.nature.com/articles/s41598-025-06814-z)
- [ML Pipeline for Wildfire Risk — Comprehensive Survey](https://www.sciencedirect.com/science/article/pii/S1574954125003346)

### Topographic Analysis
- [TWI in ArcGIS Pro — Mapscaping](https://mapscaping.com/topographic-wetness-index-in-arcgis-pro/)
- [TWI for Wildfire Management (Colorado Forest Restoration)](https://cfri.colostate.edu/wp-content/uploads/sites/22/2019/02/TWI-explanation-for-MMG.pdf)
- [Fire Refugia Prediction with Topographic Variables](https://www.mdpi.com/2220-9964/14/12/480)
- [Topographic Controls of Fire Refugia — Ecosphere](https://esajournals.onlinelibrary.wiley.com/doi/10.1002/ecs2.1632)
- [Fire Refugia Drivers — Expert Elicitation](https://www.sciencedirect.com/science/article/pii/S0006320725002940)

### Catastrophe Modeling (Insurance)
- [Verisk Wildfire Solutions](https://www.verisk.com/solutions/catastrophe-risk-solutions/natural-hazard-risk-response/wildfire-mitigation/)
- [Verisk First to Complete CA Wildfire Model Review](https://www.verisk.com/resources/campaigns/verisk-first-to-complete-california-prid-process-for-wildfire-catastrophe-models/)
- [California CAT Model Approval — Actuarial Review](https://ar.casact.org/california-cat-model-approval-underway/)
- [Moody's Catastrophe Risk for Modelers](https://www.moodys.com/web/en/us/who-we-serve/insurance/catastrophe-modelers.html)

### Social Media & Mobility Data
- [Wildfire Evacuation Analysis Using Facebook Data — Palisades/Eaton Fires](https://arxiv.org/html/2601.01052v1)
- [Social Media for Evacuation Patterns — NASA Earth Observatory](https://science.nasa.gov/earth/earth-observatory/understanding-evacuation-patterns-with-social-media-144750/)
- [Social Media for Wildfire Detection and Location](https://www.semanticscholar.org/paper/Using-Social-Media-to-Detect-and-Locate-Wildfires-Boulton-Shotton/b4efb2a2bd38d91bb07e0f067e4965f7283a3420)
- [Digital Strategies in Wildfire Management — Social Media Analytics](https://link.springer.com/article/10.1007/s43621-024-00274-7)

### Evacuation & Network Analysis
- [Wildfire Evacuation Trigger Points Using Fire Spread and GIS](https://www.researchgate.net/publication/220605706_Setting_Wildfire_Evacuation_Trigger_Points_Using_Fire_Spread_Modeling_and_GIS)
- [Evacuation Route Analytics — EPRI](https://distribution.epri.com/wildfire/public/wildfire-tech-database/modeling-simulation/evacuation-route-analysis/)
- [Evacuation Planning on Time-Expanded Networks](https://arxiv.org/html/2410.14500v2)

---

## Related Documents

- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — Structure-level damage predictors (features from DINS, IBHS, Nature Communications study)
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Complete inventory of data sources for agent tools
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent architecture and physics tool design
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — NIST Camp Fire forensic investigation data
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Fire physics fundamentals
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — Competitive landscape (Verisk, ICEYE, Zesty.ai)
- [[FOUNDATION_MODELS_EO_RESEARCH]] — Foundation models for earth observation
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE SAR damage detection competitor
- [[SWISS_RE_BELLWETHER_ANALYSIS]] — Swiss Re Bellwether's 600 geospatial layers

---

## Implementation Priority Matrix

### Sprint 1 (This Week) — Quick Wins with Existing DEM

| Feature | Tool | Lines of Code | Impact |
|---------|------|---------------|--------|
| Topographic Position Index (TPI) | `get_terrain` upgrade | ~20 | Ridgetop vs. valley classification |
| Topographic Wetness Index (TWI) | `get_terrain` upgrade | ~30 | Moisture proxy for vegetation |
| Terrain Ruggedness Index (TRI) | `get_terrain` upgrade | ~15 | Micro-refugia identification |
| Solar Radiation Index (SRI) | `get_terrain` upgrade | ~5 | Aspect-adjusted dryness proxy |
| Plan/Profile Curvature | `get_terrain` upgrade | ~20 | Concave (sheltered) vs. convex (exposed) |

### Sprint 2 (Next Week) — New Data Integration

| Feature | Tool | New Data Needed | Impact |
|---------|------|----------------|--------|
| USFS Exposure Type | New `get_exposure_type` | Download state GeoTIFF | Direct vs. indirect fire exposure |
| Burn Probability | New `get_burn_probability` | Download state GeoTIFF | Pre-event fire likelihood |
| Distance to Road | New `get_suppression_access` | Download OSM roads | Crew access proxy |
| Distance to Water | New `get_suppression_access` | Download NHD | Water source proximity |

### Sprint 3 (2 Weeks Out) — Advanced Analysis

| Feature | Tool | Complexity | Impact |
|---------|------|-----------|--------|
| Cost-Distance Fire Travel Time | New `get_fire_travel_time` | High | Realistic fire arrival modeling |
| Fuel Connectivity Analysis | New `get_fuel_connectivity` | High | Fire pathway identification |
| Wind Terrain Amplification | `get_wind` upgrade | Medium | Canyon channeling effects |
| Viewshed Analysis | New `get_fire_visibility` | Medium | Radiant heat line-of-sight |
