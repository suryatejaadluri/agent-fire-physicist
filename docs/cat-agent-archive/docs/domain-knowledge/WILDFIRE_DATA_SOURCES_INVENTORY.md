# Wildfire Data Sources Inventory — Building-Level Damage Assessment

**Created:** 2026-04-03
**Source:** Atlas deep research mission (6 parallel teams) + Jarvis-Prime IRWIN/ICEYE analysis
**Purpose:** Comprehensive inventory of all data sources relevant to per-building wildfire damage assessment and claims triage

---

## TIER 1 — Must-Use, Building-Level, Free/Public

### 1. CAL FIRE DINS (Damage Inspection)
- **Provider:** CAL FIRE
- **Data:** 90,000+ structures across CA fires. Per-building: damage level (destroyed/major/minor/affected/no damage), structure type, roof material, exterior walls, eave geometry, vent screens, deck material, defensible space
- **Resolution:** Building-level
- **Temporal:** Post-fire (weeks-months after containment)
- **Access:** Free CSV/GeoJSON
- **Camp Fire:** ✅ 23,624 buildings
- **Agent Tool:** Primary ground truth for validation

### 2. NIST WUI Investigation Data (TN 2135 for Camp Fire)
- **Provider:** NIST
- **Data:** 132 Camp Fire structures with forensic-level detail: ignition mechanism, ember pathways, materials, photos. 2,200+ fire observation data points with sub-hourly timestamps and spatial locations. 14 large-format maps at 30-120 min intervals
- **Resolution:** Building + neighborhood level
- **Temporal:** Post-investigation (months-years after fire)
- **Access:** Free PDF + supplemental data
- **Camp Fire:** ✅ The definitive source
- **Agent Tool:** Validation of reasoning quality (narrative comparison)

### 3. USA Structures (FEMA/ORNL)
- **Provider:** FEMA / Oak Ridge National Lab
- **Data:** 125M+ building footprints with occupancy type
- **Resolution:** Building-level
- **Temporal:** Static (updated periodically)
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** Building inventory + occupancy classification

### 4. USACE National Structure Inventory (NSI 2.0)
- **Provider:** US Army Corps of Engineers
- **URL:** nsi.sec.usace.army.mil
- **Data:** Per-building: construction materials, number of stories, foundation type, replacement cost, occupancy type
- **Resolution:** Building-level, nationwide
- **Temporal:** Static (updated periodically)
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** `get_structural_vulnerability` — REPLACES footprint-area proxy with actual construction data
- **KEY DISCOVERY:** This is the structural vulnerability data we were missing

### 5. WFIGS Fire Perimeters (NIFC)
- **Provider:** NIFC / GeoMAC successor
- **Data:** Current + historical fire perimeters back to 1984
- **Resolution:** Polygon boundaries
- **Temporal:** 5-min sync for active fires; underlying data updates 1-2x/day
- **Access:** Public, no auth. ArcGIS REST API
- **URL:** data-nifc.opendata.arcgis.com
- **Camp Fire:** ✅ 28 perimeters Nov 8-25
- **Agent Tool:** `get_distance` — core distance-to-fire input

### 6. MTBS / BAER / RAVG Burn Severity
- **Provider:** USGS (MTBS), USFS (BAER/RAVG)
- **Data:** 20-30m burn severity maps derived from Landsat/Sentinel differencing (dNBR)
- **Resolution:** 20-30m
- **Temporal:** Post-fire (weeks-months)
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** NEW `get_burn_severity` — best proxy for fire intensity at near-building resolution

### 7. LANDFIRE
- **Provider:** USGS / USFS
- **Data:** 25+ layers at 30m: fuel models (Scott & Burgan 40), canopy cover, canopy height, canopy base height, canopy bulk density, existing vegetation type/cover/height
- **Resolution:** 30m
- **Temporal:** Updated ~every 2 years
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** `get_canopy`, `get_ember_exposure` (fuel models)

### 8. USGS 3DEP LiDAR DEM
- **Provider:** USGS
- **Data:** 1m DEM + extractable building heights from point cloud
- **Resolution:** 1m
- **Temporal:** Static (updated as new LiDAR collected)
- **Access:** Free on AWS Open Data
- **Camp Fire:** ✅
- **Agent Tool:** `get_terrain` (slope, aspect) + building height extraction

### 9. NASA FIRMS (VIIRS Active Fire)
- **Provider:** NASA
- **Data:** 375m active fire detections with fire radiative power (FRP), confidence levels
- **Resolution:** 375m
- **Temporal:** ~3-hour latency standard; 25-50 second for Ultra Real-Time (URT)
- **Access:** Free API (firms.modaps.eosdis.nasa.gov)
- **Camp Fire:** ✅
- **Agent Tool:** `get_fire_progression` — hotspot timeline showing fire movement

### 10. HRRR Weather Model (on AWS)
- **Provider:** NOAA / AWS Open Data
- **Data:** 3km hourly wind fields (speed + direction at 10m height), temperature, humidity, precipitation. Full atmospheric model output
- **Resolution:** 3km, hourly
- **Temporal:** Archives back to 2014. Hourly updates for current events
- **Access:** Free on AWS (s3://noaa-hrrr-bdp-pds)
- **Camp Fire:** ✅ (Nov 2018 fully covered)
- **Agent Tool:** NEW `get_wind` — actual wind speed + direction at any building, any hour. Replaces guessing from IRWIN narrative text
- **KEY DISCOVERY:** Best available wind reconstruction data for any fire event

---

## TIER 2 — High Value, Building-Level or Near-Building

### 11. Berkeley Fire Lab DINS Analysis
- **Provider:** UC Berkeley / Dr. Rao et al.
- **URL:** github.com/berkeley-firelab/DINS_data_analysis
- **Data:** ML-ready cleaned DINS for 5 WUI fires (82K structures, 16 features). Published Nature Communications paper confirms structure separation = #1 predictor
- **Resolution:** Building-level
- **Access:** Public GitHub
- **Camp Fire:** ✅
- **Agent Tool:** Validation dataset + published evidence for pitch

### 12. IRWIN (Integrated Reporting of Wildland-Fire Information)
- **Provider:** DOI / USDA Forest Service / NIFC
- **Data:** 100+ fields per fire incident: fire behavior (extreme/crowning/spotting), projected spread direction (12/24/48/72h), weather concerns, fuel models, containment %, structure counts, cost, management complexity
- **Resolution:** Incident-level (not building or zone)
- **Temporal:** 60-second replication; underlying data changes ~12h (ICS-209 cycle)
- **Access:** Free. Public NIFC portal (simplified) or full API via Login.gov registration
- **Camp Fire:** ✅ All ICS-209 reports Nov 8-25, 2018
- **Agent Tool:** NEW `get_fire_context` — dynamic fire behavior, projected spread, weather narrative
- **KEY DISCOVERY:** ProjectedIncidentActivity 12/24/48/72h fields give fire's DIRECTION

### 13. ICS-209-PLUS
- **Provider:** USFS Research
- **Data:** 187K incident reports (1999-2020): structures threatened/destroyed, weather, tactics, resources, cost
- **Resolution:** Incident-level
- **Access:** Free USFS archive
- **Agent Tool:** Historical validation across multiple fires

### 14. Overture / Microsoft Building Footprints
- **Provider:** Microsoft / Overture Maps Foundation
- **Data:** 130M+ US building footprints derived from satellite imagery
- **Resolution:** Building-level
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** `get_cascade_potential` — compute precise structure separation distances

### 15. Silvis Lab WUI Maps
- **Provider:** University of Wisconsin-Madison
- **Data:** WUI classification per census block: intermix (structures within wildland vegetation) vs interface (structures adjacent to wildland vegetation)
- **Resolution:** Census block level
- **Access:** Free
- **Agent Tool:** WUI zone classification context for agent reasoning

### 16. Sentinel-2 (ESA)
- **Provider:** European Space Agency
- **Data:** 10m multispectral imagery, 5-day revisit. Proven for Camp Fire building damage research (pre/post differencing)
- **Resolution:** 10m
- **Access:** Free (Copernicus Open Access Hub)
- **Camp Fire:** ✅
- **Agent Tool:** Post-event damage proxy via spectral change

### 17. Sentinel-1 SAR (ESA)
- **Provider:** European Space Agency
- **Data:** 5m SAR, through-smoke/cloud. Published research validated for Camp Fire building damage via coherence change detection
- **Resolution:** 5-10m
- **Temporal:** 6-day repeat cycle
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** Smoke-penetrating damage assessment (free alternative to ICEYE at coarser resolution)

### 18. gridMET
- **Provider:** University of Idaho / USGS
- **Data:** Daily 4km drought indices, fuel moisture (100-hr, 1000-hr), energy release component (ERC) back to 1979
- **Resolution:** 4km, daily
- **Access:** Free
- **Camp Fire:** ✅
- **Agent Tool:** `get_ember_exposure` — fuel dryness affects ember ignition probability

### 19. Synoptic / MesoWest
- **Provider:** Synoptic Data / University of Utah
- **Data:** 170,000+ weather stations, real-time observations: wind, temp, humidity, pressure
- **Resolution:** Point stations (dense in wildfire-prone areas)
- **Access:** Free for research; commercial tiers available
- **Camp Fire:** ✅ (multiple RAWS stations near Paradise)
- **Agent Tool:** NEW `get_fire_weather` — hyperlocal actual weather observations

### 20. FEMA OpenFEMA
- **Provider:** FEMA
- **Data:** 70+ fields per disaster registration: damage level, displacement, insurance status, individual assistance grants
- **Resolution:** Varies (some address-level, some ZIP-level)
- **Access:** Free API (api.fema.gov)
- **Camp Fire:** ✅
- **Agent Tool:** Additional validation data

### 21. xBD Dataset
- **Provider:** Defense Innovation Unit / Carnegie Mellon
- **Data:** 850K building damage annotations across 19 disasters including wildfire. Pre/post satellite imagery pairs with 4-class damage labels
- **Resolution:** Building-level
- **Access:** Free (registration required)
- **Agent Tool:** ML training benchmark

### 22. BRIGHT Dataset (2025)
- **Provider:** Academic research / Zenodo
- **Data:** 380K buildings, paired optical+SAR, first multimodal damage benchmark. Includes 2023 Lahaina fire
- **Resolution:** Building-level
- **Access:** Free (Zenodo)
- **Agent Tool:** Multimodal damage assessment benchmark

### 23. 2025 LA Fires Data
- **Provider:** CAL FIRE / RAPID / various
- **Data:** DINS + AI satellite damage + RAPID lidar/drone surveys. Most recent major WUI event
- **Resolution:** Building-level
- **Access:** Free (emerging)
- **Agent Tool:** Second validation fire event (beyond Camp Fire)

---

## TIER 3 — California State-Specific

### 24. FHSZ Maps (Fire Hazard Severity Zones)
- **Provider:** CAL FIRE
- **Data:** Moderate/High/Very High fire hazard zones. Parcel-level. Determines Chapter 7A building code applicability
- **Access:** Free GIS layers
- **Agent Tool:** `get_code_compliance` — zone determines building code requirements

### 25. CAL FIRE FRAP Vegetation (FVEG)
- **Provider:** CAL FIRE Fire and Resource Assessment Program
- **Data:** California-specific land cover, more detailed than national LANDFIRE for WUI areas
- **Access:** Free
- **Agent Tool:** Enhanced vegetation context for CA fires

### 26. FRAP Burn Severity Viewer
- **Provider:** CAL FIRE
- **Data:** RdNBR/CBI burn severity for fires ≥1000 acres, 2015-2023
- **Access:** Free web viewer
- **Agent Tool:** CA-specific burn severity data

### 27. Butte County Assessor Data
- **Provider:** Butte County
- **Data:** Year built, use code, assessed value per parcel
- **Access:** Free online lookup; bulk may need FOIA request
- **Camp Fire:** ✅ (directly relevant)
- **Agent Tool:** `get_code_compliance` — year built determines code era

### 28. Regrid
- **Provider:** Regrid (commercial)
- **Data:** 13M CA parcels with year built, building area, bedrooms, land use
- **Access:** Free tier: 25 lookups/day. Bulk access is commercial
- **Agent Tool:** NEW `get_code_compliance_era` — year built + FHSZ zone determines pre/post Chapter 7A (2008)
- **KEY DISCOVERY:** Year-built determines WUI building code compliance era

### 29. CEC Electric Infrastructure
- **Provider:** California Energy Commission
- **Data:** Transmission line locations and voltages
- **Access:** Free GIS files
- **Agent Tool:** Context (Camp Fire was PG&E-caused; proximity to power lines as ignition risk)

### 30. PG&E PSPS Zone Data
- **Provider:** PG&E
- **Data:** De-energized area polygons, wildfire risk tiers
- **Access:** Free GIS files
- **Agent Tool:** Utility fire risk zones

### 31. Cal OES Public Data Hub
- **Provider:** California Office of Emergency Services
- **Data:** Hazard layers, ATC-20 safety assessment forms
- **Access:** Free ArcGIS Hub

### 32. CA DOI Insurance Data
- **Provider:** California Department of Insurance
- **Data:** Non-renewal counts, losses by risk score, FAIR Plan policies
- **Resolution:** ZIP-level
- **Access:** Free
- **Agent Tool:** Insurance market context for pitch

### 33. Butte County CWPP
- **Provider:** Butte County
- **Data:** Community Wildfire Protection Plan — risk assessments, fuel treatment gaps. Rewritten 2025
- **Access:** Free

---

## TIER 4 — Real-Time Intelligence

### 34. GOES-16/17 Fire Detection
- **Provider:** NOAA
- **Data:** Geostationary thermal hotspots, fire radiative power
- **Resolution:** ~2km
- **Temporal:** 5-15 min revisit
- **Access:** Free (AWS, Google Earth Engine)
- **Agent Tool:** `get_fire_progression` — earliest fire detection (coarse but continuous)

### 35. RAWS Stations
- **Provider:** NIFC / BLM
- **Data:** Hourly fire weather from 1,900+ wildland stations: wind, temp, humidity, fuel moisture
- **Access:** Free
- **Agent Tool:** `get_fire_weather` — ground truth weather observations

### 36. PurpleAir
- **Provider:** PurpleAir
- **Data:** PM2.5 sensors, 2-min updates. Dense network in CA residential areas
- **Access:** Free API
- **Agent Tool:** Can infer fire proximity/smoke exposure from PM2.5 spikes

### 37. ALERTWildfire Cameras
- **Provider:** University of Nevada / CAL FIRE
- **Data:** 1,000+ PTZ cameras with AI smoke detection
- **Access:** Public viewing (alertwildfire.org)
- **Agent Tool:** Earliest visual fire detection in some areas

### 38. NEXRAD Radar
- **Provider:** NOAA
- **Data:** Detects pyroconvective plumes, ember lofting altitude
- **Access:** Free on AWS
- **Agent Tool:** Ember transport altitude estimation

### 39. HRRR-Smoke
- **Provider:** NOAA
- **Data:** 3km smoke forecasts — predicts smoke transport corridors
- **Access:** Free
- **Agent Tool:** Could predict ember transport corridors (smoke and embers follow similar wind patterns)

### 40. FEMA IPAWS Alert Archive
- **Provider:** FEMA
- **Data:** Evacuation order boundaries with timestamps
- **Access:** Free archive API
- **Agent Tool:** Correlate building damage with evacuation timing
- **KEY DISCOVERY:** Can determine if evacuation occurred before fire arrival

### 41. Watch Duty / PulsePoint
- **Provider:** Crowdsource platforms
- **Data:** Fastest human-verified fire reports, community intel
- **Access:** Public apps

### 42. Vaisala Lightning
- **Provider:** Vaisala
- **Data:** Lightning strike locations at 100-200m accuracy
- **Access:** Commercial
- **Agent Tool:** Lightning-caused ignition detection

### 43. SafeGraph Mobility
- **Provider:** SafeGraph (Dewey)
- **Data:** Anonymized cell phone mobility data — evacuation compliance patterns
- **Access:** Commercial / academic agreements

---

## TIER 5 — Commercial / Competitors (Know-Your-Market)

### 44. ICEYE SAR
- **What:** Per-building SAR damage classification within 24 hours. 62 satellites
- **Model:** Enterprise subscription $100K+/yr
- **Positioning:** POST-event only. Binary (destroyed/not). Complementary to us, not competitive

### 45. ZestyAI Z-FIRE
- **What:** Property-level wildfire vulnerability score via aerial computer vision. 40% CA market
- **Model:** Per-lookup pricing
- **Positioning:** CLOSEST COMPETITOR. Pre-event risk scoring. We differentiate with post-event triage + reasoning

### 46. Cape Analytics (acquired by Moody's)
- **What:** 120+ property attributes from aerial imagery (roof condition, vegetation, solar panels)
- **Model:** API pricing per property
- **Positioning:** Data supplier. Carriers already buy from Cape. Our agent could USE Cape data

### 47. Verisk FireLine
- **What:** Industry-standard 0-30 wildfire risk score
- **Model:** Per-lookup ~$0.10-1.00
- **Positioning:** THE BENCHMARK carriers already pay for. We must demonstrably beat it

### 48. CoreLogic Wildfire Risk + Mitigation Score
- **What:** 30m wildfire risk + unique mitigation scoring
- **Model:** Commercial subscription
- **Positioning:** Mitigation scoring is unique differentiator

### 49-51. Big 4 Cat Models (Verisk/AIR, Moody's/RMS, KCC)
- **What:** Stochastic fire spread simulation, 100+ construction classes, portfolio-level loss estimation
- **Model:** Enterprise $200K+/yr
- **Positioning:** We can undercut on price while matching on per-building granularity

### 52. Swiss Re Bellwether
- **What:** 600 data layers from Google/Alphabet for wildfire modeling
- **Positioning:** Data moat. But no per-building reasoning

### 53-57. Other Commercial
- **EagleView FireAI:** Pre/post aerial change detection + AI damage scoring
- **Nearmap:** Multi-capture aerial with AI property attributes
- **LexisNexis:** 80+ property elements + claims history
- **Guidewire HazardHub:** 1,000+ data points per property, embedded in carrier workflows
- **IBHS Wildfire Prepared Home:** Building-level mitigation designations, 70K+ properties

---

## Revised Agent Tool Architecture

| Tool | Data Source | Status |
|---|---|---|
| `get_distance` | WFIGS perimeters + GOES hotspots | Upgrade existing |
| `get_terrain` | USGS 3DEP DEM (1m) | ✅ Existing |
| `get_canopy` | LANDFIRE + CAL FIRE FVEG | ✅ Existing |
| `get_ember_exposure` | HRRR wind + LANDFIRE fuel + gridMET moisture | Upgrade existing |
| `get_cascade_potential` | Overture footprints (separation distance) | Upgrade existing |
| `get_structural_vulnerability` | **USACE NSI 2.0** (materials, stories) | **Major upgrade** |
| `get_burn_severity` | MTBS/BAER 30m severity | **NEW** |
| `get_fire_context` | IRWIN (behavior, projected spread, weather) | **NEW** |
| `get_wind` | HRRR 3km hourly wind fields | **NEW** |
| `get_code_compliance` | Regrid year-built + FHSZ zone | **NEW** |
| `get_fire_weather` | RAWS/MesoWest station observations | **NEW** |

---

## Key Gaps Remaining

1. **Ember transport modeling** — no data source provides this directly. Must be physics-modeled from HRRR wind + LANDFIRE fuel + NEXRAD plume height
2. **Real-time rate of spread** — must derive from GOES/VIIRS hotspot progression timestamps
3. **Individual building mitigation features** — vent screening, deck material, defensible space clearance. Only available from Cape/Zesty (carrier provides) or DINS (post-event only)
4. **Zone-level fire behavior** — IRWIN is incident-level. NIST has spatial detail but only for ~5-10 fires ever investigated
5. **Insurance policy data** — carrier must provide lat/lons, policy limits, coverage type

---

## Related Documents

- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — Structure-level damage predictors that consume many of these data sources (DINS, LANDFIRE, DEM)
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — NIST Camp Fire investigation data (TN 2135) referenced as Tier 1 source here
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent-per-building architecture that defines which data sources feed which tools
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Fire physics fundamentals that explain why each data source matters
- [[FOUNDATION_MODELS_EO_RESEARCH]] — Foundation models that can replace hand-crafted features from these data sources
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — Competitive landscape showing how competitors use these same data sources
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE SAR data as a commercial alternative to free satellite sources listed here
- [[SWISS_RE_BELLWETHER_ANALYSIS]] — Swiss Re Bellwether's 600 geospatial data layers mapped against free public data sources inventoried here
