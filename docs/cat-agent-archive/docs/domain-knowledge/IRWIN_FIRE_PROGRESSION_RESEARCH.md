# IRWIN & Fire Progression Data Research: Camp Fire 2018

**Created:** 2026-04-09
**Source:** Deep research on IRWIN, NIFC, NIST, NASA FIRMS, GeoMAC, ICS-209, RAWS, and GOES-16 data sources
**Purpose:** Understand what ground truth fire progression data exists for the Camp Fire 2018 and how to access it for the April 21 demo

---

## Table of Contents

1. [IRWIN Data Structure & Fields](#1-irwin-data-structure--fields)
2. [How to Access IRWIN Data](#2-how-to-access-irwin-data)
3. [Camp Fire Specific Data & Identifiers](#3-camp-fire-specific-data--identifiers)
4. [Camp Fire Hour-by-Hour Timeline](#4-camp-fire-hour-by-hour-timeline)
5. [VIIRS/FIRMS Hotspot Data](#5-viirsfirms-hotspot-data)
6. [GOES-16 Geostationary Fire Detection](#6-goes-16-geostationary-fire-detection)
7. [GeoMAC/NIFC Historical Fire Perimeters](#7-geomacnifc-historical-fire-perimeters)
8. [ICS-209/ICS-209-PLUS Dataset](#8-ics-209ics-209-plus-dataset)
9. [NIST Fire Progression Data (TN 2135)](#9-nist-fire-progression-data-tn-2135)
10. [RAWS/MesoWest Weather Observations](#10-rawsmesowest-weather-observations)
11. [Recommendations for Tool Design](#11-recommendations-for-tool-design)
12. [Download Commands & Scripts](#12-download-commands--scripts)

---

## 1. IRWIN Data Structure & Fields

### What is IRWIN?

IRWIN (Integrated Reporting of Wildland-Fire Information) is the national fire incident tracking system operated by DOI/USDA Forest Service/NIFC. It aggregates data from:
- **CAD** (Computer-Aided Dispatch) -- initial fire reports
- **ROSS** (Resource Ordering and Status System) -- resource assignments
- **WFDSS** (Wildland Fire Decision Support System) -- strategic decisions
- **SIT-209** (Incident Status Summary) -- daily situation reports
- **NIFS** (National Incident Feature Service) -- GIS perimeters

### Replication & Temporal Resolution

- IRWIN Production data replicates to ArcGIS GeoPlatform **every 60 seconds**
- However, the underlying data changes on an **ICS-209 reporting cycle** (~12 hours for major fires)
- All incidents since **May 20, 2014** are available through the service
- For a major fire like the Camp Fire, expect **2 updates per day** (morning/evening ICS-209 reports)

### IRWIN Data Fields (Complete from WFIGS Interagency Perimeters FeatureServer)

The WFIGS feature layer exposes **154 fields** per incident. The most relevant for fire progression are organized by category:

#### Fire Identity & Classification
| Field | Type | Description |
|---|---|---|
| `attr_IrwinID` | GUID | Unique IRWIN identifier |
| `attr_IncidentName` | String | Fire name (e.g., "Camp") |
| `attr_UniqueFireIdentifier` | String | Standard ID (e.g., "2018-CA-BTU-016737") |
| `attr_LocalIncidentIdentifier` | String | Local ID (e.g., "016737") |
| `attr_IncidentTypeCategory` | String | WF (Wildfire), RX (Prescribed), etc. |
| `attr_IncidentTypeKind` | String | Further classification |
| `attr_FireCode` | String | 4-char fire code |
| `attr_FireCause` | String | Cause category |
| `attr_FireCauseGeneral` | String | General cause (Human, Natural, etc.) |
| `attr_FireCauseSpecific` | String | Specific cause detail |
| `attr_IsFireCauseInvestigated` | Integer | 0/1 flag |

#### Fire Size & Progression
| Field | Type | Description |
|---|---|---|
| `attr_IncidentSize` | Double | Current reported acreage |
| `attr_CalculatedAcres` | Double | GIS-calculated acres from perimeter |
| `attr_DiscoveryAcres` | Double | Acres at time of discovery |
| `attr_FinalAcres` | Double | Final total acres |
| `attr_InitialResponseAcres` | Double | Acres at initial response |
| `poly_GISAcres` | Double | Perimeter polygon GIS-calculated acres |

#### Containment & Control
| Field | Type | Description |
|---|---|---|
| `attr_PercentContained` | Double | Current containment percentage |
| `attr_PercentPerimToBeContained` | Double | Perimeter percentage to be contained |
| `attr_ContainmentDateTime` | Date | When fire was declared contained |
| `attr_ControlDateTime` | Date | When fire was declared controlled |
| `attr_FireOutDateTime` | Date | When fire was declared out |

#### Fire Behavior
| Field | Type | Description |
|---|---|---|
| `attr_FireBehaviorGeneral` | String | Current fire behavior (e.g., "Extreme") |
| `attr_FireBehaviorGeneral1` | String | Additional behavior descriptor |
| `attr_FireBehaviorGeneral2` | String | Additional behavior descriptor |
| `attr_FireBehaviorGeneral3` | String | Additional behavior descriptor |
| `attr_PredominantFuelGroup` | String | Fuel group category |
| `attr_PredominantFuelModel` | String | Scott & Burgan fuel model |
| `attr_PrimaryFuelModel` | String | Primary fuel model code |
| `attr_SecondaryFuelModel` | String | Secondary fuel model code |

#### Fire Strategy
| Field | Type | Description |
|---|---|---|
| `attr_FireStrategyFullSuppPrcnt` | Integer | % of perimeter under full suppression |
| `attr_FireStrategyConfinePercent` | Integer | % under confinement strategy |
| `attr_FireStrategyMonitorPercent` | Integer | % under monitor strategy |
| `attr_FireStrategyPointZonePrcnt` | Integer | % under point/zone protection |

#### Temporal Fields
| Field | Type | Description |
|---|---|---|
| `attr_FireDiscoveryDateTime` | Date | When fire was first reported |
| `attr_InitialResponseDateTime` | Date | When first resources arrived |
| `attr_ICS209ReportDateTime` | Date | When ICS-209 was filed |
| `attr_ICS209RptForTimePeriodFrom` | Date | ICS-209 reporting period start |
| `attr_ICS209RptForTimePeriodTo` | Date | ICS-209 reporting period end |
| `attr_CreatedOnDateTime_dt` | Date | Record creation timestamp |
| `attr_ModifiedOnDateTime_dt` | Date | Last modification timestamp |
| `poly_PolygonDateTime` | Date | When perimeter was captured |
| `poly_DateCurrent` | Date | Current date of perimeter |
| `poly_CreateDate` | Date | Perimeter record creation |

#### Location
| Field | Type | Description |
|---|---|---|
| `attr_InitialLatitude` | Double | Point of origin latitude |
| `attr_InitialLongitude` | Double | Point of origin longitude |
| `attr_POOState` | String | State (e.g., "US-CA") |
| `attr_POOCounty` | String | County (e.g., "Butte") |
| `attr_POOCity` | String | Nearest city |
| `attr_POOFips` | String | FIPS code |
| `attr_GACC` | String | Geographic Area Coordination Center |

#### Management & Cost
| Field | Type | Description |
|---|---|---|
| `attr_FireMgmtComplexity` | String | Incident complexity level |
| `attr_IncidentComplexityLevel` | String | Type 1-5 classification |
| `attr_IncidentManagementOrg` | String | Managing organization |
| `attr_TotalIncidentPersonnel` | Integer | Total personnel assigned |
| `attr_EstimatedCostToDate` | Double | Cost estimate |
| `attr_EstimatedFinalCost` | Double | Final cost estimate |
| `attr_IncidentShortDescription` | String | **Narrative text description** |
| `attr_WFDSSDecisionStatus` | String | WFDSS decision status |

#### Perimeter Metadata
| Field | Type | Description |
|---|---|---|
| `poly_MapMethod` | String | How perimeter was mapped (GPS, IR, etc.) |
| `poly_FeatureCategory` | String | "Wildfire Daily Fire Perimeter" |
| `poly_FeatureAccess` | String | Public/Restricted |
| `poly_FeatureStatus` | String | Approved/Pending |
| `poly_Source` | String | Data source system |
| `poly_IRWINID` | String | Links perimeter to IRWIN incident |

### Key Fields NOT in WFIGS (but in full IRWIN/ICS-209)

The full IRWIN system and ICS-209 forms contain additional fields not exposed in the public WFIGS service:

| Field | Description | Source |
|---|---|---|
| `StructuresThreatened` | Number of structures threatened within 72 hours | ICS-209 |
| `StructuresDestroyed` | Number of structures destroyed beyond repair | ICS-209 |
| `StructuresDamaged` | Number of structures damaged | ICS-209 |
| `ProjectedIncidentActivity12` | Projected fire activity next 12 hours | ICS-209 |
| `ProjectedIncidentActivity24` | Projected fire activity next 24 hours | ICS-209 |
| `ProjectedIncidentActivity48` | Projected fire activity next 48 hours | ICS-209 |
| `ProjectedIncidentActivity72` | Projected fire activity next 72 hours | ICS-209 |
| `WeatherConcerns` | Free-text weather narrative | ICS-209 |
| `PlannedActions` | Planned suppression actions | ICS-209 |
| `CriticalResourceNeeds` | Critical resource gaps | ICS-209 |
| `CurrentThreatSummary` | Narrative threat description | ICS-209 |
| `SignificantEvents` | Key events during reporting period | ICS-209 |
| `DailyAcres` | Acres burned in current reporting period | ICS-209 |

**These projected activity and narrative fields are available through the ICS-209-PLUS dataset (see Section 8).**

---

## 2. How to Access IRWIN Data

### Option A: Public NIFC ArcGIS REST API (No Auth Required)

The simplest path. Query directly via ArcGIS REST endpoints.

**Endpoint for Perimeters with IRWIN attributes:**
```
https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters_YearToDate/FeatureServer/0
```

**Endpoint for Historical GeoMAC Perimeters (2000-2018):**
```
https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0
```

**Query format:**
```
{endpoint}/query?where=incidentname='CAMP'&outFields=*&f=geojson
```

**Supported output formats:** JSON, GeoJSON, PBF, CSV, KML, Shapefile

**Max records per query:** 2,000 (use pagination for larger results)

### Option B: Full IRWIN Data Service (GeoPlatform Account Required)

For the complete IRWIN dataset with all 100+ fields:

1. **Create a Login.gov account** at https://login.gov/
2. **Navigate to GeoPlatform** at https://geoplatform.maps.arcgis.com/
3. **Request IRWIN Data group membership**: Enter "IRWIN Data" in the Group(s)/Permission(s) Requested field
4. **Wait 24-48 hours** for access approval
5. **Access IRWIN Observer** for full incident data with all fields

### Option C: NIFC Open Data Portal (Download)

**URL:** https://data-nifc.opendata.arcgis.com/

Available datasets:
- Wildland Fire Incident Locations (point data)
- WFIGS Interagency Fire Perimeters (polygon data)
- Historic GeoMAC Perimeters Combined 2000-2018

**Download formats:** Shapefile, GeoJSON, CSV, KML, File Geodatabase

### Option D: NIFC FTP Server (Incident-Specific Data)

**Camp Fire FTP directory:**
```
https://ftp.wildfire.gov/public/incident_specific_data/calif_n/!CALFIRE/2018_Incidents/CA-BTU-016737_Camp/
```

Contains:
- `/GIS/` -- GIS products including daily perimeters
- `/IAP/` -- Incident Action Plans with operational data
- `/Delegation_of_Authority/` -- Management documents

**Note:** SSL certificate issues may require `--insecure` flag with curl.

---

## 3. Camp Fire Specific Data & Identifiers

### Incident Identifiers

| Identifier Type | Value |
|---|---|
| **Unique Fire Identifier** | `2018-CA-BTU-016737` |
| **Short ID** | `CA-BTU-016737` |
| **Local Incident ID** | `016737` |
| **POO Responsible Unit** | CA-BTU (CAL FIRE Butte Unit) |
| **GACC** | Northern California (ONCC) |
| **FEMA Disaster Number** | DR-4407-CA |
| **CAL FIRE Incident #** | 2277 |

### Key Dates

| Event | Date/Time (PST) |
|---|---|
| Fire Discovery | November 8, 2018, 06:25 |
| Initial Response | November 8, 2018, 06:31 |
| Containment (100%) | November 25, 2018 |
| Fire Out | Weeks later |
| FEMA Declaration | November 12, 2018 |

### Fire Statistics

| Metric | Value |
|---|---|
| Final Acreage | 153,336 acres (62,053 ha) |
| Structures Destroyed | 18,804 |
| Structures Damaged | ~700 |
| Fatalities | 85 civilian |
| Firefighter Injuries | 3 (burn injuries) |
| Burnovers | 17+ events involving 300-500 civilians |
| Evacuees | 40,000+ |
| Estimated Cost | $16.5 billion |
| Cause | Equipment failure (PG&E transmission line) |

### Available Perimeters

The WFIGS dataset contains **28 perimeters** for the Camp Fire spanning November 8-25, 2018. These represent daily (sometimes sub-daily) snapshots of the fire boundary as mapped by GIS specialists using GPS ground tracks, infrared (IR) aerial surveys, and satellite data.

---

## 4. Camp Fire Hour-by-Hour Timeline

### November 8, 2018 (Day 1 -- Catastrophic Spread)

#### Pre-Fire Conditions
- **Red Flag Warning** issued by NWS Sacramento
- **Diablo winds** (dry, northeasterly downslope winds) peaked 0300-0500 PST
- **Jarbo Gap RAWS**: NE winds (30-45 degrees), sustained 12+ m/s, gusts to 23 m/s (52 mph)
- **Relative humidity**: Below 20%
- **Fuel moisture**: Critically low (extended drought conditions)

#### Fire Timeline

| Time (PST) | Event | Acres | Details |
|---|---|---|---|
| **06:15** | PG&E transmission line failure | 0 | Metal hook snapped on Caribou-Palermo tower. Arc 5,000-10,000 F ignited brush. |
| **06:20** | Fire spotted | <1 | PG&E employee spotted fire on Highway 70, Feather River Canyon. |
| **06:25** | First report to CAL FIRE | <1 | Call transferred to Emergency Communications Center. |
| **06:31** | First dispatch | <1 | CAL FIRE notified Station 36 firefighters. |
| **06:35** | Engines dispatched | <5 | Two fire engines via Highway 70. |
| **06:44** | Major incident declared | ~5 | Captain reported "very difficult access," 35 mph sustained wind, requested 15 engines, 4 dozers, 2 water tenders, 4 strike teams. |
| **06:51** | Rapid spread begins | ~10 | Fire growing fast in Feather River Canyon under extreme winds. |
| **~07:00** | Fire crests ridge | ~100 | Fire crossed ridge above Feather River Canyon, heading SW toward Concow. |
| **~07:10** | Ember storm begins | 200-300 | Long-range spotting up to 6.3 km (3.9 mi) ahead of main fire front. |
| **07:22** | Concow evacuation warning | 500+ | Evacuation warning requested for Concow community. |
| **07:25** | Concow structures burning | 1,000+ | Buildings began burning in Concow. |
| **07:30** | Concow engulfed | 1,500+ | Concow residents calling 911 reporting yard fires. |
| **07:37** | Concow evacuation order | 2,000+ | Mandatory evacuation ordered for Concow. |
| **07:44** | Spot fires in Paradise | 3,000+ | Spot fires ignited 7.5 miles from origin on eastern Paradise. First air tanker launched but winds too high (50+ mph) -- returned fully loaded after 45 min. |
| **07:48** | Widespread spotting in Paradise | 4,000+ | 30+ spot fires ignited over following 40 minutes on eastern Paradise. |
| **07:50** | 911 overwhelmed | 5,000+ | Paradise dispatchers still unaware of evacuation orders. |
| **~07:54** | Paradise evacuation order | 6,000+ | Mandatory evacuation for Paradise via CodeRed (but <30% of residents signed up). |
| **08:00** | Intense fire in Concow | 8,000+ | "Intense fire was widespread" throughout Concow per federal report. |
| **08:20** | 911 overloaded | 10,000+ | Paradise dispatch received 132 calls; forwarding to Chico. |
| **08:30** | Main front reaches Paradise | 12,000+ | Fire front between Apple View Way and Merrill Road, 0.6 mi wide, growing to 2 mi wide. |
| **10:45** | Paradise heavily impacted | ~20,000 | Fire throughout Paradise. Evacuations still ongoing while structures burn. |
| **~13:00** | Winds slacken | 30,000+ | Fixed-wing aircraft operations begin. 9 air tankers operate 1:00-5:30 PM. |
| **17:30** | Air ops cease | 50,000+ | Fixed-wing aircraft cease operations at dusk. |
| **18:00** | 95% of Paradise burned | ~55,000 | Majority of structural destruction complete. |
| **Evening** | Winds re-intensify | 60,000+ | Nocturnal drainage flow combined with pressure gradient. Fire continues NE advance into Magalia. |

#### Wind Conditions Summarized
- **00:00-06:00**: Strong NE winds, sustained 12+ m/s, gusts 23 m/s
- **06:00-10:00**: Peak fire spread period, winds 15-22 m/s
- **10:00-13:00**: Winds moderate to 3-8 m/s, gusts to 15 m/s
- **13:00-17:00**: Moderate winds, air ops possible
- **17:00-24:00**: Winds re-intensify, nocturnal drainage flow

### November 9-25, 2018 (Progression to Containment)

| Date | Acreage | Containment | Key Events |
|---|---|---|---|
| **Nov 9** | 70,000 | 5% | Fire continues spreading. Major search and rescue operations. |
| **Nov 10** | 100,000 | 20% | Structure count estimated at 6,713 (later revised to 18,804). |
| **Nov 11** | ~110,000 | 25% | Containment lines established on southern flanks. |
| **Nov 13** | 125,000 | 30% | Fire advancing along uncontained eastern perimeter. |
| **Nov 15** | 140,000 | 40% | Steady containment progress. |
| **Nov 16** | 146,000 | 50% | Half the perimeter contained. |
| **Nov 17** | 149,000 | 55% | Slowing growth on remaining flanks. |
| **Nov 21** | 151,000 | 85% | Heavy rainfall begins; fire activity minimal. |
| **Nov 22** | 152,000 | 90% | Rain continues. |
| **Nov 25** | 153,336 | **100%** | Fire declared fully contained (5 days ahead of Nov 30 projection). |

### Community Impact Timeline

| Community | Population | Fire Arrival | Evacuation Order | Outcome |
|---|---|---|---|---|
| **Pulga** | ~500 | 06:15 | 06:30 (informal) | Origin area; heavily damaged |
| **Concow** | ~700 | ~07:25 | 07:37 | Widespread destruction |
| **Paradise** | 26,682 | 07:44 (spot fires) / 08:30 (main front) | 07:54 | ~85% of structures destroyed |
| **Magalia** | 11,310 | Evening Nov 8 | Multiple waves | Partial destruction |

---

## 5. VIIRS/FIRMS Hotspot Data

### What Is It?

NASA FIRMS (Fire Information for Resource Management System) provides near-real-time and archived active fire/hotspot data from satellite sensors.

### Relevant Sensors

| Sensor | Satellite | Resolution | Overpass Frequency | Coverage Start |
|---|---|---|---|---|
| **VIIRS** | Suomi NPP (S-NPP) | 375m | ~2 passes/day (polar orbit) | Jan 20, 2012 |
| **MODIS** | Terra/Aqua | 1km | ~4 passes/day combined | Nov 2000 / Jul 2002 |

### Camp Fire VIIRS/MODIS Data

- **Date range needed:** November 8-25, 2018
- **Bounding box (Camp Fire area):** approximately -121.9, 39.5, -121.3, 40.0
- **Expected detections:** Dozens to hundreds of hotspot points per satellite pass
- **Key fields per detection:**
  - `latitude`, `longitude` -- hotspot center
  - `acq_date`, `acq_time` -- acquisition timestamp (UTC)
  - `brightness` -- brightness temperature (Kelvin)
  - `frp` -- fire radiative power (MW)
  - `confidence` -- detection confidence (low/nominal/high)
  - `daynight` -- day or night pass

### Temporal Resolution for Camp Fire

VIIRS S-NPP orbits are **sun-synchronous** with local overpass times of approximately:
- ~01:30 AM local (ascending/nighttime)
- ~01:30 PM local (descending/daytime)

For November 8, 2018 in California, expect ~2-4 VIIRS detections per day covering the Camp Fire area. MODIS on Terra/Aqua adds ~2-4 more passes.

**Total: approximately 4-8 satellite passes per day with hotspot data.**

### How to Download

#### Option A: FIRMS Archive Download (Recommended for Camp Fire)

1. Go to https://firms.modaps.eosdis.nasa.gov/download/
2. Select source: **VIIRS S-NPP** (and optionally MODIS)
3. Select area: Draw bounding box around Butte County, CA
4. Select dates: November 8-25, 2018
5. Select format: **CSV** (or Shapefile)
6. Submit request -- receive email with download link

**Note:** Requires free NASA Earthdata Login account.

#### Option B: FIRMS REST API (Programmatic)

```
GET https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/VIIRS_SNPP_SP/-121.9,39.5,-121.3,40.0/5/2018-11-08
```

Parameters:
- `{MAP_KEY}` -- 32-character API key (free, get from https://firms.modaps.eosdis.nasa.gov/api/)
- `VIIRS_SNPP_SP` -- VIIRS S-NPP Standard Processing (for archive data)
- `-121.9,39.5,-121.3,40.0` -- west,south,east,north bounding box
- `5` -- number of days (max 5 per request)
- `2018-11-08` -- start date

**Rate limit:** 5,000 transactions per 10-minute interval.

**Note:** Maximum 5 days per request. For the full Camp Fire period (18 days), make 4 API calls:
1. 2018-11-08 (5 days)
2. 2018-11-13 (5 days)
3. 2018-11-18 (5 days)
4. 2018-11-23 (3 days)

#### Option C: Google Earth Engine

```javascript
var viirs = ee.ImageCollection('NOAA/VIIRS/001/VNP14IMGTDL_NRT')
  .filterDate('2018-11-08', '2018-11-25')
  .filterBounds(ee.Geometry.Rectangle(-121.9, 39.5, -121.3, 40.0));
```

### Can We Reconstruct Fire Progression from Hotspots?

**Partially, yes.** By sorting hotspot detections chronologically, we can see the fire's spatial progression:
- Earliest detections cluster near ignition point (Pulga/Feather River Canyon)
- Later detections spread SW toward Concow, then W toward Paradise
- Multi-day detections show expansion along the fire perimeter

**Limitations:**
- Only 2-4 snapshots per day (not hourly)
- 375m resolution means each detection covers ~14 hectares
- Cloud/smoke can obscure detections
- Hottest parts of fire front preferentially detected

---

## 6. GOES-16 Geostationary Fire Detection

### What Is It?

GOES-16 (GOES-East) is a **geostationary** satellite providing continuous monitoring of fire activity with much higher temporal resolution than polar-orbiting satellites.

### Specifications

| Parameter | Value |
|---|---|
| **Dataset ID (GEE)** | `NOAA/GOES/16/FDCC` (CONUS) |
| **Spatial Resolution** | 2,000m (2 km) |
| **Temporal Resolution** | Every **10 minutes** (CONUS scan) |
| **Available Bands** | Area (m2), Temp (K), Mask (fire categories), Power (MW), DQF |
| **Date Coverage** | May 24, 2017 -- present |
| **Camp Fire Coverage** | YES (November 2018 fully covered) |

### Fire Detection Categories (Mask Band)

| Value | Category |
|---|---|
| 10 | Processed fire |
| 11 | Saturated fire |
| 12 | Cloud contaminated fire |
| 13 | High probability fire |
| 14 | Medium probability fire |
| 15 | Low probability fire |

### Why This Matters for Camp Fire

GOES-16 provides **144 fire observations per day** (every 10 minutes) for the Camp Fire area. This is 30-70x more temporal resolution than VIIRS/MODIS. While the spatial resolution is much coarser (2km vs 375m), the temporal density means we can:

- Track the fire's first appearance (before ground detection)
- Monitor spread direction changes every 10 minutes
- Detect wind shift effects on fire behavior
- Correlate with RAWS weather observations at matching temporal resolution
- Build a continuous fire progression animation

### How to Access

#### Google Earth Engine (Recommended)

```javascript
// GOES-16 CONUS fire detection for Camp Fire
var goes_fire = ee.ImageCollection('NOAA/GOES/16/FDCC')
  .filterDate('2018-11-08', '2018-11-25')
  .filterBounds(ee.Geometry.Point(-121.6, 39.75));

// Get fire mask for specific time
var image = goes_fire.first();
var mask = image.select('Mask');
var power = image.select('Power');
```

#### NOAA CLASS (Bulk Download)

For raw data files: https://www.class.noaa.gov/
Product: ABI-L2-FDCC (Fire/Hot Spot Characterization CONUS)

---

## 7. GeoMAC/NIFC Historical Fire Perimeters

### What Is It?

GeoMAC (Geospatial Multi-Agency Coordination) was the USGS system that captured fire perimeters from 2000-2020. The data transferred to NIFC when GeoMAC shut down April 30, 2020.

### Camp Fire Perimeter Data

**28 perimeter snapshots** are available for the Camp Fire, captured between November 8-25, 2018.

### ArcGIS REST API Endpoint

```
https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0
```

### Available Fields

| Field | Type | Description |
|---|---|---|
| `incidentname` | String | Fire name ("CAMP") |
| `uniquefireidentifier` | String | "2018-CA-BTU-016737" |
| `perimeterdatetime` | Date | **When the perimeter was captured** |
| `gisacres` | Double | GIS-calculated acres for this perimeter |
| `mapmethod` | String | GPS, IR flight, satellite, etc. |
| `agency` | String | Mapping agency |
| `fireyear` | Integer | 2018 |
| `state` | String | "CA" |
| `irwinid` | GUID | Links to IRWIN incident |
| `comments` | String | Free-text notes |

### Query Examples

**Get all Camp Fire perimeters (GeoJSON):**
```
https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0/query?where=incidentname%3D%27CAMP%27+AND+fireyear%3D2018&outFields=*&f=geojson
```

**Get Camp Fire perimeters for a specific date:**
```
https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0/query?where=incidentname%3D%27CAMP%27+AND+fireyear%3D2018+AND+perimeterdatetime+%3E+timestamp+%272018-11-09+00%3A00%3A00%27+AND+perimeterdatetime+%3C+timestamp+%272018-11-10+00%3A00%3A00%27&outFields=*&f=geojson
```

### Perimeter Update Frequency

For a Type 1 incident like Camp Fire:
- **First 48 hours:** 1-2 perimeters per day (IR flights, often at night)
- **Days 3-10:** 1 perimeter per day (morning IR flight)
- **Days 10+:** Every 1-2 days

The `mapmethod` field reveals how each perimeter was captured:
- **IR** (infrared): Most accurate; from aerial IR flights, usually at night
- **GPS**: Ground-truthed by GIS specialists walking/driving the perimeter
- **Satellite**: Derived from VIIRS/MODIS hotspots (less accurate)
- **Other Coverage**: From other spatial data sources

---

## 8. ICS-209/ICS-209-PLUS Dataset

### What Is ICS-209?

The ICS-209 (Incident Status Summary) is the authoritative source for in-the-moment observations about an incident. For major fires, it is filed **every 12 hours** (morning and evening reporting periods).

### ICS-209 Form Fields (Relevant to Fire Progression)

#### Fire Status
- Date/time of report
- Acres burned (current total)
- Percent contained
- Fire behavior observed during reporting period (free-text narrative)
- Projected activity for next 12/24/48/72 hours (free-text narrative)

#### Structures
- Structures threatened (within 72 hours)
- Structures destroyed (cumulative)
- Structures damaged (cumulative)
- Residences destroyed/damaged
- Commercial structures destroyed/damaged
- Other structures destroyed/damaged

#### Resources
- Total personnel assigned
- Engines, dozers, helicopters, crews, water tenders
- Cost to date

#### Weather & Fire Behavior
- Weather concerns (free-text)
- Significant events during reporting period (free-text)
- Planned actions (free-text)
- Critical resource needs (free-text)

### ICS-209-PLUS Dataset (Research-Ready)

**What:** A science-grade dataset mined from the ICS-209 public archive covering 1999-2020. Contains 187,160 reports for 35,170 incidents (34,478 wildland fires).

**Camp Fire Coverage:** YES -- all ICS-209 reports filed for the Camp Fire November 8-25, 2018 are included.

**Download URL:**
```
https://figshare.com/articles/dataset/All-hazards_dataset_mined_from_the_US_National_Incident_Management_System_1999-2020/19858927/3
```

**Files Available:**
- `ics209-plus-wildfire.zip` -- All wildfire output files:
  - Daily situation reports (the progression data we need)
  - Wildfire incident summary table
  - ICS-209-PLUS complex associations table
  - Wildfire spatiotemporal linkage files (county, tract, census block group)
- `ics209-plus-reference.zip` -- Field definitions and fill rates

**Scientific Paper:** St. Denis et al. (2023). "All-hazards dataset mined from the US National Incident Management System 1999-2020." Scientific Data, 10, 112. DOI: 10.1038/s41597-023-01955-0

### What Camp Fire Data to Expect from ICS-209-PLUS

Approximately **30-36 situation reports** for the Camp Fire (2 per day for 18 days), each containing:
- Timestamp of report
- Current acreage
- Containment percentage
- Structures threatened/destroyed/damaged
- Free-text narratives on fire behavior, weather, projected activity
- Resource assignments
- Cost estimates

**This is the single best source for daily fire progression data including narrative context.**

---

## 9. NIST Fire Progression Data (TN 2135)

### Overview

NIST Technical Note 2135 ("A Case Study of the Camp Fire -- Fire Progression Timeline") is the **most detailed fire progression analysis ever produced** for any wildfire. It was created through years of post-fire investigation by the NIST WUI Fire Group.

### Data Available

| Data Product | Description | Format |
|---|---|---|
| **2,200+ fire observation data points** | Individual observations with geographic locations, timestamps, fire type classification, and source | Excel (.xlsx) |
| **14 large-format maps** | Fire progression at 30-120 minute intervals for the first 26 hours | PDF (27+ MB each) |
| **Report text** | 100+ pages of analysis with sub-hourly timeline | PDF (74 MB total) |

### Map Time Intervals

| Map # | Time Period (Nov 8-9) | Duration |
|---|---|---|
| Map 1 | Points of Interest and Reference Roads | (reference) |
| Map 2 | 06:25 -- 07:45 | 80 min |
| Map 3 | 07:45 -- 08:30 | 45 min |
| Map 4 | 08:30 -- 09:00 | 30 min |
| Map 5-12 | 09:00 -- 23:00 (varying intervals) | 30-120 min |
| Map 13 | 23:00 Nov 8 -- 02:00 Nov 9 | 3 hours |
| Map 14 | 02:00 -- 09:00 Nov 9 | 7 hours |

### Download Instructions

**Full Report (74 MB PDF):**
```
https://doi.org/10.6028/NIST.TN.2135
```

**Fire Spread Data Excel (438 KB):**
```
https://data.nist.gov/od/ds/mds2-2954/NIST%20TN%202135%20Appendix%20F%20Fire%20Spread%20Data.xlsx
```

**DOI:** `doi:10.18434/mds2-2954`

**Contact:** Eric Link (eric.link@nist.gov)

### Fire Observation Data Fields

Each of the 2,200+ data points contains:
- **Observation description** -- what was observed (structure fire, spot fire, vegetation fire, etc.)
- **Time** -- timestamp of observation
- **Location** -- geographic coordinates
- **Fire type classification** -- spot fire, vegetative fire, structural fire, or other
- **Information source** -- 911 call, radio log, video, photo, interview, etc.

### Supplement (TN 2135sup)

The supplement provides the **Community WUI Fire Hazard Evaluation Framework** with:
- Fire spread pathway classifications
- Community hazard assessment methodology
- Parcel-level vulnerability analysis framework

**URL:** https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135sup.pdf

### Why This Is Critical for Our Tool

The NIST data provides **sub-hourly ground truth** for the Camp Fire that no satellite or IRWIN data can match. The 2,200+ observations with locations and timestamps are the highest-resolution fire progression dataset available for any wildfire. We can:

1. **Validate our satellite-based fire progression** against NIST ground truth
2. **Calibrate fire spread models** using actual observed rates of spread
3. **Demonstrate reasoning quality** by showing our tool's predictions match NIST observations
4. **Build credible demo narratives** rooted in forensic-quality data

---

## 10. RAWS/MesoWest Weather Observations

### Relevant RAWS Stations for Camp Fire

| Station | ID | Location | Key Data |
|---|---|---|---|
| **Jarbo Gap** | JBGC1 | Near fire origin | **Primary wind data** -- NE winds peaked 23 m/s |
| **Openshaw** | OPWC1 | Feather River Canyon | Canyon wind channeling effects |
| **Colby Mountain** | CLBC1 | Higher elevation | Upper-level wind patterns |
| **Saddleback** | SDBC1 | Ridge station | Wind direction shifts |
| **Humbug Mountain** | HMBC1 | SW of fire | Approaching fire front detection |

### How to Access

#### Synoptic Data API (Free Tier Available)

**Registration:** https://synopticdata.com/ (free account gets API token)

**Python Library:**
```bash
pip install SynopticPy
```

**API Call Example:**
```python
from synoptic.services import stations_timeseries

data = stations_timeseries(
    stid='JBGC1',
    start='201811070000',
    end='201811100000',
    vars='wind_speed,wind_direction,relative_humidity,air_temp',
    token='YOUR_TOKEN'
)
```

#### Western Regional Climate Center (WRCC)

**URL:** https://www.wrcc.dri.edu/
Historical RAWS data available for download. Good for bulk archive access.

### Key Weather Observations from Research Literature

From Brewer & Clements (2020) "The 2018 Camp Fire: Meteorological Analysis Using In Situ Observations and Numerical Simulations" (Atmosphere, 11(1), 47):

**Jarbo Gap RAWS (primary station):**
- Nov 7, 2100-Nov 8, 0500: NE winds 30-45 degrees, accelerating to 23 m/s
- Nov 8, 0600-1000: Sustained winds 12+ m/s, driving fire toward Paradise
- Nov 8, 1000-1700: Moderate winds 3-8 m/s, gusts to 15 m/s
- Nov 8, 1700-2400: Winds re-intensify (nocturnal drainage + pressure gradient)
- Relative humidity: Generally below 20% throughout event

**100-hr Fuel Moisture:** Critically low values at all surrounding RAWS stations, indicating extreme fire susceptibility.

---

## 11. Recommendations for Tool Design

### Fire Progression Data Strategy (Tiered)

For the April 21 demo and production tool, use data in this priority order:

#### Tier 1: NIST TN 2135 Data (Camp Fire Validation)
- **Use:** The 2,200+ fire observation data points for Camp Fire demo
- **Why:** Sub-hourly ground truth with precise locations, unmatched by any other source
- **Action:** Download the Excel spreadsheet immediately
- **Limitation:** Only available for the Camp Fire (and a handful of other NIST-investigated fires)

#### Tier 2: GeoMAC/NIFC Daily Perimeters
- **Use:** Historical fire perimeter polygons showing daily fire boundary
- **Why:** Available for all fires 2000-present, directly queryable via ArcGIS REST API
- **Action:** Query the ArcGIS REST endpoint for Camp Fire perimeters
- **Temporal resolution:** 1-2 perimeters per day
- **For demo:** Show fire boundary expanding day by day over buildings

#### Tier 3: ICS-209-PLUS Situation Reports
- **Use:** Daily acreage, containment %, structures destroyed/threatened, narratives
- **Why:** The narrative fields (projected activity, weather concerns) feed our agent's reasoning
- **Action:** Download from Figshare, extract Camp Fire records
- **For demo:** Power the "Incident Commander says..." reasoning in our agent

#### Tier 4: GOES-16 Fire Detection (10-minute resolution)
- **Use:** Continuous fire tracking for animated progression
- **Why:** 10-minute temporal resolution fills the gaps between VIIRS passes
- **Action:** Query via Google Earth Engine
- **For demo:** Animate fire spread in near-real-time for the demo replay

#### Tier 5: VIIRS/FIRMS Hotspots
- **Use:** 375m active fire detections with fire radiative power
- **Why:** Better spatial resolution than GOES-16, with quantified fire intensity
- **Action:** Download via FIRMS Archive or API
- **For demo:** Show fire intensity (FRP) at each detection point, color-coded

#### Tier 6: RAWS Weather Observations
- **Use:** Actual wind speed/direction at 1-hour intervals from nearby stations
- **Why:** Grounds our wind-based reasoning in observed data
- **Action:** Query Synoptic API for Jarbo Gap and surrounding stations
- **For demo:** Show wind arrows on the map, correlated with fire spread direction

### Achievable Temporal Resolutions

| Data Source | Resolution | Camp Fire Coverage |
|---|---|---|
| NIST TN 2135 | Sub-hourly (irregular) | Nov 8-9, 2018 only |
| GOES-16 | 10 minutes | Full duration |
| RAWS/MesoWest | Hourly | Full duration |
| VIIRS/MODIS | ~6-12 hours | Full duration |
| GeoMAC Perimeters | ~12-24 hours | Full duration |
| ICS-209 Reports | ~12 hours | Full duration |

### What This Means for the Demo

We can build a **credible fire progression replay** with the following layers:
1. **NIST ground truth** as the authoritative baseline (first 26 hours)
2. **GOES-16** for continuous 10-minute fire tracking animation
3. **GeoMAC perimeters** for official fire boundary at each day
4. **VIIRS hotspots** for fire intensity at 375m resolution
5. **RAWS wind data** for wind arrows showing what drove the fire
6. **ICS-209 narratives** for the human context ("fire behavior extreme, structures threatened")

**Combined, this gives us a fire progression replay with 10-minute resolution for the most destructive wildfire in California history, grounded in forensic-quality NIST data.**

---

## 12. Download Commands & Scripts

### 1. NIST Fire Spread Data (Highest Priority)

```bash
# Download NIST TN 2135 Appendix F - 2,200+ fire observation data points
curl -L -o camp_fire_nist_fire_spread_data.xlsx \
  "https://data.nist.gov/od/ds/mds2-2954/NIST%20TN%202135%20Appendix%20F%20Fire%20Spread%20Data.xlsx"

# Download full NIST TN 2135 report (74 MB)
curl -L -o camp_fire_nist_tn2135.pdf \
  "https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135.pdf"

# Download NIST TN 2135 Supplement
curl -L -o camp_fire_nist_tn2135_supplement.pdf \
  "https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135sup.pdf"
```

### 2. GeoMAC Camp Fire Perimeters

```bash
# Query all Camp Fire 2018 perimeters as GeoJSON
curl -o camp_fire_perimeters.geojson \
  "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0/query?where=incidentname%3D%27CAMP%27+AND+fireyear%3D2018&outFields=*&f=geojson"
```

### 3. WFIGS Perimeters with IRWIN Attributes

```bash
# Query Camp Fire perimeters from WFIGS (includes IRWIN fields like FireBehavior, ContainmentDateTime)
curl -o camp_fire_wfigs_perimeters.geojson \
  "https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters_YearToDate/FeatureServer/0/query?where=attr_IncidentName%3D%27CAMP%27+AND+attr_FireDiscoveryDateTime+%3E+timestamp+%272018-11-01%27&outFields=*&f=geojson"
```

### 4. NASA FIRMS VIIRS Hotspot Data

```bash
# Step 1: Get a free API key from https://firms.modaps.eosdis.nasa.gov/api/
# Step 2: Download Camp Fire VIIRS data (5-day chunks)

MAP_KEY="YOUR_32_CHAR_API_KEY"

# Nov 8-12
curl -o camp_fire_viirs_nov08_12.csv \
  "https://firms.modaps.eosdis.nasa.gov/api/area/csv/${MAP_KEY}/VIIRS_SNPP_SP/-121.9,39.5,-121.3,40.0/5/2018-11-08"

# Nov 13-17
curl -o camp_fire_viirs_nov13_17.csv \
  "https://firms.modaps.eosdis.nasa.gov/api/area/csv/${MAP_KEY}/VIIRS_SNPP_SP/-121.9,39.5,-121.3,40.0/5/2018-11-13"

# Nov 18-22
curl -o camp_fire_viirs_nov18_22.csv \
  "https://firms.modaps.eosdis.nasa.gov/api/area/csv/${MAP_KEY}/VIIRS_SNPP_SP/-121.9,39.5,-121.3,40.0/5/2018-11-18"

# Nov 23-25
curl -o camp_fire_viirs_nov23_25.csv \
  "https://firms.modaps.eosdis.nasa.gov/api/area/csv/${MAP_KEY}/VIIRS_SNPP_SP/-121.9,39.5,-121.3,40.0/3/2018-11-23"

# Also get MODIS data for comparison
curl -o camp_fire_modis_nov08_12.csv \
  "https://firms.modaps.eosdis.nasa.gov/api/area/csv/${MAP_KEY}/MODIS_SP/-121.9,39.5,-121.3,40.0/5/2018-11-08"
```

### 5. ICS-209-PLUS Dataset

```bash
# Download from Figshare (large file ~200MB)
curl -L -o ics209plus_wildfire.zip \
  "https://figshare.com/ndownloader/articles/19858927/versions/3"

# After download, extract and filter for Camp Fire
# The wildfire sitreps CSV will contain Camp Fire records
# Filter by: INCIDENT_NAME = 'CAMP' AND START_YEAR = 2018
```

### 6. GOES-16 Fire Detection (Google Earth Engine)

```python
# Python script for Google Earth Engine
import ee
ee.Initialize()

# Define Camp Fire area
camp_fire_bbox = ee.Geometry.Rectangle([-121.9, 39.5, -121.3, 40.0])

# GOES-16 CONUS fire detection
goes_fire = (ee.ImageCollection('NOAA/GOES/16/FDCC')
    .filterDate('2018-11-08', '2018-11-25')
    .filterBounds(camp_fire_bbox)
    .select(['Mask', 'Power', 'Temp', 'Area']))

# Export to Google Drive
task = ee.batch.Export.image.toDrive(
    image=goes_fire.first(),
    description='camp_fire_goes16_fire',
    region=camp_fire_bbox,
    scale=2000,
    maxPixels=1e9
)
task.start()

# For time series analysis
info = goes_fire.getInfo()
print(f"Total GOES-16 images available: {len(info['features'])}")
```

### 7. Synoptic Weather Data (RAWS Stations)

```python
# pip install SynopticPy
from synoptic.services import stations_timeseries

# Jarbo Gap RAWS - primary wind station for Camp Fire
data = stations_timeseries(
    stid='JBGC1',
    start='201811070000',   # Start Nov 7 midnight
    end='201811100000',     # End Nov 10 midnight
    vars='wind_speed,wind_direction,wind_gust,relative_humidity,air_temp',
    token='YOUR_SYNOPTIC_TOKEN'
)

# Additional stations near Camp Fire
stations = ['JBGC1', 'OPWC1', 'CLBC1', 'SDBC1', 'HMBC1']
for stid in stations:
    data = stations_timeseries(
        stid=stid,
        start='201811070000',
        end='201811100000',
        vars='wind_speed,wind_direction,wind_gust,relative_humidity,air_temp',
        token='YOUR_SYNOPTIC_TOKEN'
    )
    print(f"Station {stid}: {len(data)} observations")
```

---

## Related Documents

- [[WILDFIRE_DATA_SOURCES_INVENTORY]] -- Comprehensive 43-source data inventory (IRWIN is source #12)
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] -- NIST Camp Fire investigation details (TN 2105, 2128, 2135, 2252)
- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] -- Structure-level damage predictors that consume fire progression data
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] -- Agent architecture that uses fire progression tools
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] -- Fire behavior physics that explain progression patterns
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] -- How competitors handle fire progression data

---

## Sources

- [IRWIN Data Services Guide (PDF, Feb 2024)](https://wildfireweb-prod-media-bucket.s3.us-gov-west-1.amazonaws.com/s3fs-public/2024-02/IRWINDataServiceUsersGuide_20240201.pdf)
- [NIFC Open Data Portal](https://data-nifc.opendata.arcgis.com/)
- [WFIGS Interagency Perimeters FeatureServer](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Interagency_Perimeters_YearToDate/FeatureServer/0)
- [Historic GeoMAC Perimeters 2000-2018 FeatureServer](https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/Historic_Geomac_Perimeters_Combined_2000_2018/FeatureServer/0)
- [NIST TN 2135 Fire Progression Timeline](https://doi.org/10.6028/NIST.TN.2135)
- [NIST Fire Spread Data (Appendix F)](https://data.nist.gov/od/id/mds2-2954)
- [NASA FIRMS Archive Download](https://firms.modaps.eosdis.nasa.gov/download/)
- [NASA FIRMS API Documentation](https://firms.modaps.eosdis.nasa.gov/api/area/)
- [GOES-16 FDCC in Google Earth Engine](https://developers.google.com/earth-engine/datasets/catalog/NOAA_GOES_16_FDCC)
- [ICS-209-PLUS Dataset (Figshare)](https://figshare.com/articles/dataset/All-hazards_dataset_mined_from_the_US_National_Incident_Management_System_1999-2020/19858927/3)
- [ICS-209-PLUS Scientific Paper (St. Denis et al., 2023)](https://www.nature.com/articles/s41597-023-01955-0)
- [Brewer & Clements (2020) Camp Fire Meteorological Analysis](https://www.mdpi.com/2073-4433/11/1/47)
- [IRWIN on Wildland Fire Application Portal](https://www.wildfire.gov/application/irwin-integrated-reporting-wildfire-information)
- [Camp Fire FTP Data](https://ftp.wildfire.gov/public/incident_specific_data/calif_n/!CALFIRE/2018_Incidents/CA-BTU-016737_Camp/)
- [Camp Fire Wikipedia](https://en.wikipedia.org/wiki/Camp_Fire_(2018))
- [SynopticPy (Python)](https://github.com/blaylockbk/SynopticPy)
- [CalOES Camp Fire After Action Report](https://www.caloes.ca.gov/wp-content/uploads/Preparedness/Documents/FINAL-AAR-2018-Camp-Fire-508-Clean-Copy-11.17.25.pdf)
- [IBHS Camp Fire Investigation](https://ibhs.org/wp-content/uploads/member_docs/camp-fire-report_ibhs-1.pdf)
