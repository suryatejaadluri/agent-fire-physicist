# Existing Systems & Competitive Research: Wildfire Building Damage Prediction & Assessment

**Last Updated:** 2026-03-26
**Research Scope:** Deployed commercial systems, government tools, and open-source projects for wildfire building-level damage prediction and assessment.

---

## Table of Contents

1. [Market Landscape Overview](#market-landscape-overview)
2. [Post-Fire Damage Detection Systems](#post-fire-damage-detection-systems)
   - ICEYE
   - DamageMap (Stanford)
3. [Pre-Fire Risk Scoring Platforms](#pre-fire-risk-scoring-platforms)
   - Zesty.ai (Z-FIRE)
   - Cape Analytics (Moody's)
   - First Street Foundation (Fire Factor)
   - CoreLogic / Cotality
   - BirdsEyeView
4. [Catastrophe Modeling Platforms](#catastrophe-modeling-platforms)
   - Verisk / AIR Worldwide
   - Moody's RMS
5. [Physics-Based & MGA Underwriters](#physics-based--mga-underwriters)
   - Delos Insurance
   - Green Shield / Technosylva
   - Kettle
6. [Parametric Insurance](#parametric-insurance)
   - Descartes Underwriting
7. [Fire Behavior Simulation Tools](#fire-behavior-simulation-tools)
   - FARSITE / FlamMap (USFS)
   - Phoenix RapidFire (Australia)
   - Prometheus (Canada)
   - Technosylva Wildfire Analyst
8. [Open-Source Tools](#open-source-tools)
9. [Competitive Gap Analysis: Agent-Per-Building Approach](#competitive-gap-analysis)
10. [Key Takeaways for Virtual AI CAT Agent](#key-takeaways)

---

## Market Landscape Overview

The wildfire damage prediction/assessment market is segmented into distinct niches, each addressing a different phase of the wildfire lifecycle:

| Phase | Players | Approach |
|-------|---------|----------|
| **Pre-fire risk scoring** | Zesty.ai, Cape Analytics, First Street, CoreLogic, BirdsEyeView | Statistical/ML models scoring risk at address level |
| **Catastrophe modeling** | Verisk/AIR, Moody's RMS | Stochastic event catalogs for portfolio-level loss estimation |
| **Physics-based underwriting** | Delos, Green Shield/Technosylva | Fire behavior simulation for granular underwriting |
| **Post-fire damage detection** | ICEYE, DamageMap | SAR/optical satellite imagery + ML classification |
| **Parametric coverage** | Descartes, Kettle | Index-based triggers for rapid payout |
| **Fire behavior simulation** | FARSITE/FlamMap, Phoenix RapidFire, Prometheus | Government/academic fire spread modeling |

**Critical observation:** No existing system combines real-time fire behavior simulation with building-specific physics (heat transfer, ember vulnerability, structural response) in an agent-per-building architecture. This is the gap our Virtual AI CAT Agent targets.

---

## Post-Fire Damage Detection Systems

### 1. ICEYE

| Attribute | Details |
|-----------|---------|
| **Company** | ICEYE (Finland, est. 2014) |
| **Product** | Wildfire Insights |
| **What it does** | Post-fire building-level damage detection using SAR satellite imagery. Binary classification: destroyed/undamaged. Near real-time updates during active fires. |
| **Data inputs** | Synthetic Aperture Radar (SAR) imagery from ICEYE's own constellation (60+ satellites); pre-fire baseline imagery; building footprint databases |
| **Accuracy (validated)** | **Palisades Fire (2025):** 99% precision, 91% recall (8,360 buildings assessed, 4,653 destroyed). **Eaton Fire (2025):** 99% precision, 95% recall (10,199 buildings assessed, 6,858 destroyed). Validated against CAL FIRE ground truth field inspections. |
| **Customer base** | Munich Re (reseller partnership), Swiss Re, Juniper Re, Insurity, CAL FIRE, FEMA, state/local emergency management agencies |
| **Pricing** | Enterprise subscription (not publicly disclosed). Sold via direct sales and through Munich Re's reseller channel. Available on Esri ArcGIS Marketplace. |
| **Limitations** | (1) Post-fire only — cannot predict damage before a fire occurs. (2) Binary classification only (destroyed vs. undamaged) — no partial damage grades. (3) Accuracy varies with terrain (multi-angle acquisition needed for hilly areas). (4) Eaton Fire initial accuracy for destroyed buildings was only 12% before iterative refinement. (5) SAR resolution limits detection of minor structural damage. (6) No causal explanation — cannot tell you *why* a building was destroyed. |

**How it differs from agent-per-building:** ICEYE is purely reactive — it tells you what happened after the fire. It cannot predict which buildings will survive before a fire arrives. Our agent-per-building approach would simulate fire-structure interaction *before* destruction occurs, enabling evacuation prioritization and pre-positioning of resources. ICEYE's data could serve as ground truth validation for our predictive models.

---

### 2. DamageMap (Stanford)

| Attribute | Details |
|-----------|---------|
| **Institution** | Stanford University + Cal Poly |
| **Product** | DamageMap — post-wildfire building damage classifier |
| **What it does** | Uses AI to classify building damage from post-fire satellite/aerial/drone imagery. Does NOT require pre-fire imagery of the same type (a key innovation). |
| **Data inputs** | Post-fire satellite, aerial, or drone imagery (any source). Pre-fire imagery of any type used only for building location mapping. |
| **Accuracy** | 92-96% accuracy across multiple wildfire events. Trained on 47,543 images from 5 different wildfires. Processes at 60ms per image on NVIDIA GPU. |
| **Customer base** | Research tool — used by CAL FIRE and emergency management for post-event assessment. Not a commercial product. |
| **Pricing** | Open-source (academic). |
| **Limitations** | (1) Post-fire only. (2) Academic project — not maintained as production software. (3) Binary damage classification. (4) Requires imagery acquisition post-event. (5) No operational deployment pipeline. |

**How it differs from agent-per-building:** Same limitation as ICEYE — purely post-fire assessment. However, DamageMap's training data and methodology could inform our agent's damage classification outputs, and its open-source nature makes it a potential component for validation pipelines.

---

## Pre-Fire Risk Scoring Platforms

### 3. Zesty.ai (Z-FIRE)

| Attribute | Details |
|-----------|---------|
| **Company** | ZestyAI (San Francisco, est. 2015) |
| **Product** | Z-FIRE wildfire risk model; Z-SPARK (non-weather fire, launched March 2026) |
| **What it does** | Property-level wildfire risk scoring across 100% of U.S. properties. Two-layer model: (1) Exposure Risk — likelihood property falls within future fire perimeter; (2) Structure Vulnerability — likelihood of ignition given fire proximity. |
| **Data inputs** | Gradient boosted machines trained on 1,500+ historical wildfire events. Inputs: aerial/oblique imagery (roof shape, materials, defensible space via computer vision), topography, slope, elevation, WUI proximity, historical burn patterns, regional climatology, vegetation density, building permits, weather data. |
| **Accuracy (validated)** | 94% of Palisades Fire zone and 87% of Eaton Fire zone rated High/Very High Risk pre-event. Milliman report: 10x predictive power vs. traditional models. Used by 1/3+ of California insurance market including CA FAIR Plan. Validated on millions of insurance claims. |
| **Customer base** | CA FAIR Plan (state insurer of last resort), carriers in 6+ U.S. states, over 1/3 of California's insurance market. Filed/approved for underwriting and rating. |
| **Pricing** | Enterprise SaaS — per-lookup API or batch delivery. Pricing not publicly disclosed but estimated $0.50-$5.00 per property lookup based on industry norms. |
| **Limitations** | (1) Statistical model, not physics-based — cannot simulate specific fire scenarios. (2) Risk score, not damage prediction — tells you likelihood of fire reaching a property, not what will happen to the building. (3) No real-time fire behavior modeling. (4) Backward-looking training (historical fire events) limits ability to predict unprecedented fire behavior (urban conflagrations). (5) Cannot model specific mitigation interventions dynamically. (6) ASOP compliance focus may constrain model innovation. |

**How it differs from agent-per-building:** Z-FIRE is a *risk score*, not a damage simulator. It answers "how likely is this property to be in a fire zone?" but not "if fire arrives at 40 kW/m intensity with 2cm embers at this wind speed, will this specific roof survive?" Our agent would take Z-FIRE-type risk context and add physics-based structural vulnerability simulation at the individual building level.

**Z-SPARK (March 2026):** New model for non-weather "everyday fire" (grills, appliances, electrical). 30x risk differentiation vs. territory models. Trained on millions of real fire incidents. Complementary to Z-FIRE but addresses the $25B/year non-wildfire fire loss market.

---

### 4. Cape Analytics (now Moody's)

| Attribute | Details |
|-----------|---------|
| **Company** | Cape Analytics (acquired by Moody's, January 2025) |
| **Product** | CAPE Wildfire Intelligence; 120+ property attributes |
| **What it does** | AI-powered property-level attribute extraction from geospatial imagery. Provides wildfire risk scores combining regional hazard with address-level vulnerability. Includes mitigation potential scoring. |
| **Data inputs** | Multiple geospatial imagery sources (ground, aerial, satellite), computer vision / ML for attribute extraction. IBHS research-based methodology. |
| **Property attributes captured** | Vegetation density (Zone 1 & 2), roof material, structure footprint, building density, wood deck presence, parcel size, katabatic wind zones, historic wildfire perimeters, local rainfall, wildland fuel load, 120+ total attributes. |
| **Accuracy** | Not publicly disclosed. Validated through IBHS research alignment. |
| **Customer base** | Nearly half of top 50 U.S. property insurers. Hippo Insurance (documented). Filed/approved in 40+ states, 300+ regulatory filings. Post-acquisition: integrated into Moody's Intelligent Risk Platform. |
| **Pricing** | Enterprise per-property lookup. Pricing bundled into Moody's platform post-acquisition. |
| **Limitations** | (1) Attribute extraction, not fire behavior simulation. (2) Static assessment — does not model dynamic fire scenarios. (3) Vulnerability score based on property features, not physics-based structural analysis. (4) Dependent on imagery currency — attributes may lag reality if vegetation or structures change. (5) No temporal modeling (how risk changes with weather conditions). |

**How it differs from agent-per-building:** CAPE provides the *input data layer* (what is the roof material? how much vegetation is within 30 feet?) but does not simulate what happens when fire arrives. Our agent would consume CAPE-type property attributes as inputs to physics-based damage modeling. CAPE's 120+ attributes could be valuable feature inputs for our building agents.

---

### 5. First Street Foundation (Fire Factor)

| Attribute | Details |
|-----------|---------|
| **Organization** | First Street Foundation (nonprofit, Brooklyn NY) |
| **Product** | Fire Factor — property-level wildfire risk scores (1-10 scale) |
| **What it does** | Probabilistic wildfire risk scoring for every property in the contiguous U.S. Models 30-year cumulative wildfire likelihood including climate change projections. Includes building vulnerability via fragility curves. |
| **Data inputs** | 150 million+ simulated wildfire events. USFS LANDFIRE fuel data. NOAA 10-year hourly weather (2011-2021). CMIP6 SSP245 climate projections. Building vulnerability via Arup Corporation fragility curves. Aerial/satellite imagery for defensible space. |
| **Accuracy** | Peer-reviewed. Validated against historic wildfire records (fire count, severity, area burned, structures lost). Specific accuracy metrics not publicly disclosed. |
| **Customer base** | Realtor.com (integrated into listings), Redfin (integrated into listings), Zillow (reduced visibility as of 2025). Available via API for insurance, real estate, mortgage, and government applications. |
| **Pricing** | Free for consumers via riskfactor.com. API access for commercial users — pricing not publicly disclosed. |
| **Limitations** | (1) 30-year probabilistic model — not designed for real-time fire event prediction. (2) Climate projections hold vegetation and wind patterns static. (3) Building vulnerability based on generic fragility curves, not building-specific physics. (4) No urban conflagration modeling. (5) No real-time weather integration. (6) Resolution limited by LANDFIRE fuel data granularity. |

**How it differs from agent-per-building:** Fire Factor provides long-term probabilistic risk context (useful for mortgage/real estate decisions) but cannot simulate specific fire events or predict building-specific outcomes. Our agent would operate in the "tactical" timeframe — given an approaching fire with specific characteristics, what happens to this specific building? Fire Factor's 150M+ simulated events could serve as scenario libraries for our agents.

---

### 6. CoreLogic / Cotality

| Attribute | Details |
|-----------|---------|
| **Company** | CoreLogic (rebranded platform: Cotality) |
| **Product** | Wildfire Risk Score (1-100), Conflagration Score, Wildfire Mitigation Score, U.S. Wildfire Model |
| **What it does** | Property-level wildfire risk scoring and catastrophe loss modeling. Wildfire Risk Score covers 16 states at 30m resolution. Separate Conflagration Score captures structure-to-structure fire spread threat. Wildfire Mitigation Score is California-specific. Full stochastic CAT model with 3.5M+ events. |
| **Data inputs** | Slope, aspect, fuel, surface composition, drought, wind at 30m resolution. Historical fire data back to 1900s. Property characteristics for vulnerability functions. High-resolution terrain and environmental data. Includes Palisades and Eaton fire footprints. |
| **Accuracy** | Not publicly disclosed. Won InsuranceERM Analytics Solution of the Year 2024. |
| **Customer base** | Major U.S. property insurers (not individually named). Underwriters, actuaries, portfolio managers. |
| **Pricing** | Enterprise license — not publicly disclosed. Integrated into Cotality platform. |
| **PRID status** | Model v25.1 submitted for California PRID review, procedure initiated January 5, 2026. Earlier version (v22) was declined by CDI in May 2025 — resubmitted with enhancements. |
| **Limitations** | (1) Conflagration modeling is new addition — may not be as mature as core wildfire model. (2) Earlier version rejected by California CDI. (3) 30m resolution may miss property-level micro-features. (4) Historical data dependency may underpredict novel fire behavior. (5) Limited to 16 states for Risk Score. |

**How it differs from agent-per-building:** CoreLogic provides portfolio-level risk management tools — risk scores for underwriting and stochastic event catalogs for capital allocation. It does not simulate individual building response to fire physics. Our agent would complement CoreLogic's portfolio view with building-specific damage predictions.

---

### 7. BirdsEyeView

| Attribute | Details |
|-----------|---------|
| **Company** | BirdsEyeView (London, UK; ESA-backed) |
| **Product** | CERA (Catastrophic Exposure and Risk Analytics) platform |
| **What it does** | Multi-peril catastrophe risk modeling for underwriters. Street-level resolution wildfire models for North America and Australia. Real-time portfolio exposure monitoring. AI Data Scrubbing for data quality. |
| **Data inputs** | High-resolution satellite imagery, AI/ML analytics, weather data, exposure data. Human-caused and climate-driven ignition modeling. |
| **Accuracy** | Not publicly disclosed. |
| **Customer base** | 20+ insurers, brokers, and MGAs globally: Allianz, Liberty Specialty Markets, AXA XL, HDI, Aon. |
| **Pricing** | Enterprise SaaS — not publicly disclosed. |
| **Limitations** | (1) Relatively young company (still in growth phase). (2) Street-level resolution, not building-level physics. (3) Limited track record compared to Verisk/Moody's. (4) No physics-based fire behavior simulation — ML-driven. (5) Multi-peril focus may mean less depth on wildfire specifically. |

**How it differs from agent-per-building:** BirdsEyeView provides portfolio-level exposure management for underwriters — it does not simulate individual building outcomes. Its street-level resolution is closer to our approach than most competitors but still lacks the building-specific physics simulation that defines our agent architecture.

---

## Catastrophe Modeling Platforms

### 8. Verisk / AIR Worldwide

| Attribute | Details |
|-----------|---------|
| **Company** | Verisk Analytics (Jersey City, NJ) — includes former AIR Worldwide |
| **Product** | Verisk Wildfire Model for the United States (within Touchstone / Touchstone Re platforms) |
| **What it does** | Stochastic catastrophe modeling for wildfire. Event-based model simulating fires >100 acres across 13 western states. Generates 10K/50K/100K-year event catalogs. Portfolio-level loss estimation for insurers and reinsurers. |
| **Data inputs** | High-resolution fuel, wind, vegetation, topographic data. Historical fire data by ecological region. Stochastic weather generation. Damage functions for 105 construction classes and 110 occupancy classes. Fire spread modeling (ignition, spread, spotting, suppression). |
| **Accuracy** | First wildfire CAT model to complete California PRID review (July 2025). Also approved by Nevada DOI (Feb 2025). Criticized in one Medium analysis for R-squared of ~0.15 on historical validation. |
| **Customer base** | Major global insurers and reinsurers. Dominant market position in CAT modeling alongside Moody's RMS. |
| **Pricing** | Enterprise license for Touchstone platform — typically $100K-$1M+ annually depending on perils and territory. Not publicly disclosed. |
| **Limitations** | (1) Portfolio-level tool — not designed for individual building damage prediction. (2) Damage functions use construction class averages, not building-specific physics. (3) R-squared criticism suggests limited predictive power at granular level. (4) 13 western states only (no eastern U.S. wildfire risk). (5) Stochastic approach generates probability distributions, not deterministic building-level outcomes. (6) Expensive and complex — requires specialized modelers to operate. |

**How it differs from agent-per-building:** Verisk's model answers "what is the probable maximum loss for my portfolio of 50,000 policies in California?" Our agent answers "will 123 Oak Street survive the approaching fire and what will be the damage state?" Verisk operates at portfolio level with statistical damage functions; our agent operates at individual building level with physics simulation. Verisk's 105 construction classes are a coarse approximation of what our agent would model per-building.

---

### 9. Moody's RMS

| Attribute | Details |
|-----------|---------|
| **Company** | Moody's (formerly RMS, now integrated) |
| **Product** | North America Wildfire HD Model v2.0 |
| **What it does** | Catastrophe modeling for wildfire across continental U.S., Hawaii, Canada. Urban conflagration modeling. Up to 160 million heat, ember, and smoke footprints per model run. Property-level and community-level mitigation recognition. |
| **Data inputs** | Latest fuel data, historical fire databases, burn probability maps. Fire weather simulations up to 100,000 years. Refined damage curves by construction type. Property-specific data for mitigation assessment. |
| **Accuracy** | Completed California PRID review (August 2025). LA wildfire insured loss estimate: $20-30B (validated within industry range). |
| **Customer base** | Major global insurers, reinsurers. Dominant CAT modeling platform alongside Verisk. |
| **Pricing** | Enterprise platform license — comparable to Verisk ($100K-$1M+ annually). Not publicly disclosed. |
| **Limitations** | (1) Same portfolio-level limitation as Verisk. (2) 160M footprints impressive but still probabilistic, not deterministic per-building. (3) Urban conflagration modeling is new in v2.0 — limited track record. (4) Requires specialized modelers. (5) Mitigation recognition is a step toward building-level, but still uses damage curves not physics simulation. |

**How it differs from agent-per-building:** Similar gap as Verisk. RMS v2.0's urban conflagration modeling and mitigation recognition move closer to building-level thinking, but it remains a portfolio-level probabilistic tool. Our agent would provide the building-specific deterministic damage prediction that feeds into — or complements — RMS-type portfolio models.

---

## Physics-Based & MGA Underwriters

### 10. Delos Insurance

| Attribute | Details |
|-----------|---------|
| **Company** | Delos Insurance Solutions (San Francisco, est. 2017) |
| **Product** | Physics-based wildfire underwriting model (proprietary); Homeowners insurance MGA |
| **What it does** | Uses physics-based wildfire risk assessment to underwrite homeowners policies in areas other carriers have abandoned. Focuses on fire scalability — whether landscape allows fires to become uncontrollable — rather than ignition probability alone. |
| **Data inputs** | Fuel structure and continuity, ember generation potential, terrain/slope, wind alignment, firefighter access/road density, suppression feasibility, high-resolution wind data, vegetation age/burn history, urban conflagration potential. |
| **Accuracy (validated)** | **Zero insured losses during 2025 LA fires across 25,000-policy portfolio.** Model correctly identified that Palisades/Eaton fires emerged from large continuous fuel blocks in steep terrain that hadn't burned in decades, while nearby Sunset fire (similar conditions) was containable. Post-LA refinement enabled expansion to 270,000 additional homes in SoCal. Now eligible to write 12M homes across California. |
| **Founding team** | Kevin Stein (CEO) — Berkeley/Stanford engineering, aerospace industry, $50M+ satellite sales. Shanna McIntyre (CDO) — Berkeley physics, Lockheed Martin, satellite predictive modeling. |
| **Customer base** | 25,000+ policyholders (pre-LA fires). Partnership with InnSure. AM Best 'A' rated capacity. |
| **Pricing** | Standard homeowners insurance premiums — claims to offer competitive rates in areas deemed uninsurable by others. |
| **Limitations** | (1) Proprietary model — no external validation published beyond zero-loss claim. (2) Still a relatively small portfolio (25K policies). (3) Model details not publicly disclosed — "physics-based" claim cannot be independently verified. (4) Underwriting model, not a damage prediction tool — optimized for risk selection, not damage assessment. (5) California-focused. |

**How it differs from agent-per-building:** Delos is the closest philosophical analog to our approach — they use physics-based fire behavior analysis rather than statistical risk scores. However, Delos's model is used for *underwriting selection* (insure or don't insure), not for *damage prediction* during an active event. Our agent would go further: simulating specific building damage outcomes given specific fire scenarios, useful for claims triage, real-time emergency response, and post-event loss estimation. Delos proves the market values physics-based approaches — their zero-loss track record is the strongest validation signal in the industry.

---

### 11. Green Shield Risk Solutions / Technosylva

| Attribute | Details |
|-----------|---------|
| **Companies** | Green Shield Risk Solutions (Chicago, est. 2022) + Technosylva (La Jolla CA / Leon Spain, est. 1997) |
| **Product** | Property Guardian platform (Green Shield) powered by FireSim (Technosylva) |
| **What it does** | Property-level wildfire risk assessment with real-time fire behavior simulation. Simulates 100 wildfires within 5-mile radius of any property. Includes Property Guardian Overwatch for active wildfire intelligence with 1-14 day spread forecasts. |
| **Data inputs** | Technosylva: 20 years of proprietary high-resolution weather data, fuel models, topography. FireSim: fire speed, direction, flame length, probability based on current conditions. Green Shield: defensible space, structure condition, vegetation management, community-level factors. |
| **Accuracy** | Not publicly disclosed. Technosylva is used operationally by CAL FIRE and major fire agencies for real-time decision support. |
| **Customer base** | Striior Insurance Solutions, BMS Group, Arden Insurance Services, Fortune 100 insurance companies. Guardian Elite Home program in Colorado and California. |
| **Pricing** | Not publicly disclosed. Sold as part of MGA underwriting programs and standalone analytics platform. |
| **Limitations** | (1) Fire simulation is landscape-level, not building-physics level — simulates fire spread to a property, not structural response. (2) 100 simulations per property is a reasonable sample but may miss tail scenarios. (3) Relatively new partnership (December 2024) — limited operational track record as combined product. (4) Dependent on Technosylva's proprietary data — not independently reproducible. |

**How it differs from agent-per-building:** Green Shield/Technosylva is the closest deployed system to our concept. They simulate fire behavior reaching a property. But they stop at the property boundary — they model "will fire reach this building?" not "what happens to this building's structure when fire arrives with specific intensity?" Our agent extends the simulation into the building itself — heat transfer through walls, ember penetration through vents, roof ignition threshold analysis. Green Shield could be a potential partner (their fire-to-property simulation feeds our building-level simulation).

---

### 12. Kettle

| Attribute | Details |
|-----------|---------|
| **Company** | Kettle (San Francisco, est. 2020) |
| **Product** | ML-based wildfire reinsurance; "Fire in a Parcel" parametric insurance |
| **What it does** | Uses three AI models (ignition, spread, building vulnerability) to price wildfire reinsurance. Parametric product triggers automatically when wildfire crosses property boundary. |
| **Data inputs** | 130+ terabytes across ~40 geospatial, spatial, satellite, and real estate datasets. 70 risk indicators extracted. Millions of cloud-simulated wildfire scenarios. 7+ billion lines of satellite/weather/ground truth data. Swarm Neural Networks for pattern detection. |
| **Accuracy** | Claims 97% of California's burned properties classified in top risk quartile (validated over 4 years). 97.23% accuracy on burned property classification. |
| **Customer base** | HOAs in California (particularly large wildfire-zone HOAs). Reinsurers in Bermuda and London markets. California is "far and away" largest state. |
| **Pricing** | Parametric reinsurance premiums — pre-determined payouts triggered by fire crossing parcel boundary. Actual premium rates not disclosed. |
| **LA fire performance** | Had exposure in Palisades/Eaton fire zones. Expected to be among fastest to determine and pay losses due to parametric structure. Specific loss figures not disclosed. |
| **Limitations** | (1) Parametric trigger means no actual damage assessment — pays predetermined amount when fire crosses boundary. (2) Reinsurance focus — doesn't help with primary claims adjustment. (3) Building vulnerability model details not disclosed. (4) "Swarm Neural Networks" — limited academic validation of this specific architecture for wildfire. (5) 130TB of data is large but model architecture transparency is low. |

**How it differs from agent-per-building:** Kettle's parametric approach is the opposite of our detailed damage prediction — it pays a fixed amount when fire reaches a parcel boundary, regardless of actual damage. Our agent would provide the granular damage assessment that traditional (non-parametric) insurance needs for claims adjustment. Kettle's ignition and spread models could complement our building-level vulnerability agent.

---

## Parametric Insurance

### 13. Descartes Underwriting

| Attribute | Details |
|-----------|---------|
| **Company** | Descartes Underwriting (Paris, France) |
| **Product** | Parametric wildfire insurance — "Fire-in-a-Circle" and "Burnt Area" products |
| **What it does** | Parametric coverage triggered by satellite-detected wildfire events. Fire-in-a-Circle: pays when wildfire occurs within predefined radius of insured location. Burnt Area: pays based on hectares burned. No claims adjustment needed. |
| **Data inputs** | Sentinel-2 satellite imagery (10m resolution), private satellite providers, AI-driven burn scar detection, real-time IoT monitoring. |
| **Accuracy** | N/A — parametric product doesn't assess building damage. Satellite burn scar detection accuracy not disclosed. |
| **Customer base** | 150+ corporate and public sector clients. Fortune 500 companies. 500+ partner brokers. Sectors: hospitality, renewable energy, forestry, timber/carbon credits, HOAs, viticulture. |
| **Pricing** | Up to $200M per contract capacity (increased from $80M). Premium based on parametric trigger probability — not publicly disclosed. |
| **Geographic coverage** | 60+ countries across all major continents. |
| **Payout speed** | 5-10 business days after trigger event (some cases 2-4 weeks). |
| **Limitations** | (1) No actual damage assessment — pays on index trigger. (2) Basis risk: payout may not match actual losses. (3) Requires declaration of loss statement (Fire-in-a-Circle). (4) Not a substitute for traditional indemnity insurance. (5) Limited to commercial/institutional clients — not individual homeowners. |

**How it differs from agent-per-building:** Descartes explicitly avoids damage assessment — their business model is speed of payment without claims investigation. Our agent provides the detailed damage assessment that traditional indemnity insurance requires. For the parametric market, our agent could reduce basis risk by providing more accurate damage estimates tied to parametric triggers.

---

## Fire Behavior Simulation Tools

### 14. FARSITE / FlamMap (USFS)

| Attribute | Details |
|-----------|---------|
| **Agency** | U.S. Forest Service, Missoula Fire Sciences Laboratory |
| **Product** | FlamMap (desktop application; incorporates former FARSITE fire growth simulator) |
| **What it does** | Simulates wildfire growth and behavior across landscapes. Computes fire spread rate, flame length, fireline intensity, crown fire activity, and conditional burn probabilities. FARSITE (now integrated into FlamMap) simulates long-duration fire growth under changing weather/fuel conditions. |
| **Data inputs** | LANDFIRE fuel models (30m resolution), topography (slope, aspect, elevation), weather streams (temperature, humidity, wind speed/direction, precipitation), fuel moisture content. |
| **Methodology** | Rothermel fire spread model for surface fire. Van Wagner crown fire initiation/spread. Albini spotting model. Huygens' wave propagation principle for fire perimeter growth (FARSITE). Minimum Travel Time algorithm (FlamMap alternative). |
| **Accuracy** | Extensively validated in research literature. Known to overpredict fire spread in some vegetation types and underpredict in others. Accuracy highly dependent on input fuel model quality. Not designed for building damage — no structural vulnerability component. |
| **Users** | Federal wildland fire management, prescribed fire planning, research. Not used directly for insurance. |
| **Pricing** | Free (public domain, USFS). |
| **Limitations** | (1) No building damage prediction — landscape fire behavior only. (2) Desktop application — not cloud-scalable. (3) Deterministic single-scenario runs (not probabilistic). (4) LANDFIRE fuel models can be outdated. (5) Does not model urban/structure fire behavior. (6) Requires expert meteorological input. (7) Cannot model ember impact on structures. |

**How it differs from agent-per-building:** FARSITE/FlamMap provides the fire behavior physics that our agent needs for the "fire side" of the equation — how fast is fire spreading, what is flame length, where do embers land? But it has zero building physics. Our agent would integrate FARSITE-class fire behavior models with building-specific thermal and structural response models. FlamMap's Rothermel spread model could be a physics engine component within our building agents.

---

### 15. Phoenix RapidFire (Australia)

| Attribute | Details |
|-----------|---------|
| **Institution** | University of Melbourne / Bushfire & Natural Hazards CRC |
| **Product** | PHOENIX RapidFire bushfire simulation |
| **What it does** | Simulates bushfire spread including flame height, intensity, size, ember density, spotting behavior, and asset impact. Explicitly models eucalyptus ember generation (unique Australian fire behavior). Includes suppression simulation. RapidFire module analyzes fire interaction with assets (houses, power lines, etc.). |
| **Data inputs** | Landscape fuels, weather, topography. Specialized eucalyptus ember and spotting models. Asset databases (buildings, infrastructure). |
| **Accuracy** | Validated operationally — credited with saving the town of Marysville during the 2009 Black Saturday fires. Used by CFA (Country Fire Authority) Victoria for operational fire prediction. |
| **Users** | Victorian CFA, other Australian fire agencies, researchers. |
| **Pricing** | Government/institutional license. Commercial access via Fire Prediction Services Pty Ltd. |
| **Limitations** | (1) Australia-specific fire behavior models (eucalyptus spotting). (2) Asset impact module uses statistical vulnerability, not building physics. (3) Not designed for U.S. fire conditions. (4) Proprietary — limited external access. |

**How it differs from agent-per-building:** Phoenix RapidFire's asset impact module (RapidFire) is conceptually similar to what we're building — it simulates fire interaction with buildings. But it uses statistical vulnerability functions, not physics-based structural response. Our agent would model heat transfer through specific wall assemblies, ember penetration through specific vent configurations, etc. Phoenix's ember density modeling is sophisticated and could inform our agent's ember exposure calculations.

---

### 16. Prometheus (Canada)

| Attribute | Details |
|-----------|---------|
| **Agency** | Canadian Forest Service |
| **Product** | Prometheus — Canadian Wildland Fire Growth Simulation Model |
| **What it does** | Deterministic fire growth simulation using Canadian Forest Fire Behavior Prediction System. Uses Huygens' wave propagation for fire perimeter evolution. Produces spatially-explicit fire behavior and spread outputs at user-specified time intervals. |
| **Data inputs** | Canadian Fire Weather Index (FWI), Fire Behavior Prediction (FBP) sub-systems, topography (slope, aspect, elevation), fuel types, weather streams. |
| **Accuracy** | Well-validated within Canadian fire management. Peer-reviewed methodology. |
| **Status** | **End of Life: 2023.** Built on deprecated Microsoft COM technology. No longer actively maintained. |
| **Limitations** | (1) EOL — deprecated and unsupported. (2) Canada-specific fuel types and fire behavior models. (3) No building damage component. (4) Windows-only desktop application. (5) Deterministic single-scenario. |

**How it differs from agent-per-building:** Prometheus is relevant only as a historical reference for fire behavior modeling methodology. Its Huygens wave propagation approach is elegant and could inspire our agent's fire spread calculations. The Canadian FBP system's fuel type classification is more sophisticated than LANDFIRE in some respects.

---

### 17. Technosylva Wildfire Analyst / FireSim

| Attribute | Details |
|-----------|---------|
| **Company** | Technosylva (La Jolla CA / Leon Spain, est. 1997) |
| **Product** | Wildfire Analyst (WFA), FireSim, integrated fire simulation platform |
| **What it does** | Real-time fire behavior simulation and prediction. Supports operational firefighting decisions. Simulates fire spread, flame height, intensity, probability. Powers both fire agency operations and insurance analytics (via Green Shield). |
| **Data inputs** | 20 years of proprietary high-resolution weather data, LANDFIRE and proprietary fuel models, real-time weather feeds, topography. Multiple fire behavior models (Rothermel, FlamMap-derived). |
| **Customer base** | CAL FIRE, major U.S. and international fire agencies, Pacific Gas & Electric (PG&E) and other utilities, Green Shield Risk Solutions (insurance). |
| **Pricing** | Enterprise license for fire agencies and utilities. Partnership-based for insurance integration. |
| **Limitations** | (1) Fire behavior only — no structural damage modeling. (2) Proprietary data creates vendor lock-in. (3) Real-time capability requires significant compute infrastructure. (4) Insurance application is early-stage (Green Shield partnership from December 2024). |

**How it differs from agent-per-building:** Technosylva provides the most operationally mature fire behavior simulation available. Our agent would integrate with or replicate Technosylva-class fire behavior prediction and add the missing piece: building-level structural response. Technosylva is a potential data/simulation partner rather than a competitor.

---

## Open-Source Tools

### Notable GitHub Projects

| Project | Description | Stars | Relevance |
|---------|-------------|-------|-----------|
| **WildfireDB** | Open-source dataset linking wildfire occurrence with satellite features. 17M+ data points. | Moderate | Training data for our agents |
| **wildfire-prediction (brian-xu)** | Deep learning wildfire spread prediction | Low | Research reference |
| **Wildfire-Prediction-from-Satellite-Imagery** | Building wildfire risk models from satellite images | Low | Methodology reference |
| **ai-stop-wildfire (AI for Mankind)** | Low-cost deployable wildfire detection solution | Moderate | Detection component |
| **SimFire** | Open-source wildfire simulator in Python for RL agent training | Moderate | Training environment for our agents |
| **WildfireGPT** | LLM tailored for wildfire analysis (Feb 2024) | Research | Closest to our approach conceptually |

### Key Research Papers (Agent-Based Approaches)

1. **WildfireGPT** (2024) — Tailored LLM for wildfire analysis using RAG and specialized tools.
2. **Multimodal Multiple Perspective Agent** (DOE/AGU 2025) — LLM-based agentic AI for interpretable wildfire evolution prediction.
3. **Generative AI for Wildfire Spread** (2025) — Generative models exceeding physics-based models for 2D/3D spread prediction.
4. **Geospatial LLM Agents** (2025) — Geospatial awareness layer converting spatial signals to symbolic representations for LLM reasoning.

**No open-source tool exists that combines fire behavior simulation with building-specific physics for damage prediction.** This is the core gap our Virtual AI CAT Agent addresses.

---

## Competitive Gap Analysis: Agent-Per-Building Approach

### What No Existing System Does

| Capability | Our Agent | Closest Existing | Gap |
|-----------|-----------|-----------------|-----|
| **Per-building physics simulation** | Heat transfer, ember penetration, structural response for individual buildings | Verisk (105 construction class damage curves) | Verisk uses statistical damage curves per class; we simulate individual building physics |
| **Real-time fire-to-building coupling** | Fire behavior feeds directly into building damage model | Green Shield/Technosylva (fire reaches property) | They stop at property boundary; we simulate inside the structure |
| **Causal damage explanation** | "Roof ignited due to ember accumulation in valley, time-to-ignition 14 min at 35 kW/m2" | ICEYE (binary destroyed/not-destroyed) | ICEYE tells you what happened, not why or when |
| **Mitigation counterfactual** | "If Class A roof installed, survival probability increases from 23% to 87%" | Cape Analytics (mitigation potential score) | Cape gives a score; we simulate the specific physics of the mitigation |
| **Dynamic scenario modeling** | Given specific wind/humidity/fire-line, what happens to this building? | Delos (physics-based underwriting selection) | Delos decides insure/don't-insure; we predict specific damage outcomes |
| **Claims triage prioritization** | Ranked building damage estimates before adjusters arrive | None | No system predicts building-specific damage during active events for claims triage |
| **LLM-orchestrated reasoning** | Natural language explanation of damage assessment with uncertainty quantification | None | All existing systems output scores or classifications, not reasoned explanations |

### What Each System Would Need to Match Our Approach

| System | What They'd Need to Add |
|--------|------------------------|
| **ICEYE** | Predictive capability (currently post-fire only) + building physics engine |
| **Zesty.ai** | Physics-based damage simulation (currently statistical risk scoring) + real-time fire behavior |
| **Cape Analytics** | Fire behavior simulation + structural engineering models (currently attribute extraction) |
| **Verisk/Moody's** | Per-building physics engine replacing damage curves + real-time scenario capability |
| **Delos** | Damage prediction output (currently binary insure/don't-insure) + real-time scenario modeling |
| **Green Shield/Technosylva** | Building physics engine (currently fire-to-property only) |
| **First Street** | Real-time capability (currently 30-year probabilistic) + building physics |
| **Kettle** | Actual damage assessment (currently parametric trigger only) |
| **DamageMap** | Predictive capability (currently post-fire detection only) |

### Could an LLM Agent with Physics Tools Match or Exceed Each System?

| System | Can LLM Agent Match? | What It Needs |
|--------|----------------------|---------------|
| **ICEYE** | **Complement, not replace.** ICEYE's SAR data is irreplaceable for post-fire ground truth. Agent adds prediction. | SAR data feed for validation |
| **Zesty.ai** | **Yes, potentially exceed.** Z-FIRE's gradient boosted machines could be replicated with physics reasoning. Agent adds causal explanation. | Property attribute data (imagery pipeline), historical fire training data |
| **Cape Analytics** | **Complement.** Cape's computer vision attribute extraction is the input layer our agent needs. | Integration partnership — consume Cape's 120+ attributes |
| **Verisk/Moody's** | **Exceed at building level, complement at portfolio level.** Agent provides granular building predictions; CAT models aggregate to portfolio. | Portfolio aggregation framework to feed into CAT platforms |
| **Delos** | **Match conceptually, differentiate by output.** Both use physics. Agent produces damage predictions, not just underwriting decisions. | Comparable fire behavior physics expertise + structural engineering models |
| **Green Shield/Technosylva** | **Exceed.** Agent extends Technosylva-class fire behavior into the building with structural physics. | Fire behavior engine (build or partner), high-res weather data |
| **First Street** | **Exceed for tactical use cases.** Fire Factor serves 30-year risk context; agent serves "fire approaching now" scenario. | Long-term climate risk context (consume Fire Factor as input) |
| **Kettle** | **Exceed for damage accuracy.** Agent provides what parametric products deliberately skip — actual damage assessment. | ML training data, geospatial datasets |
| **DamageMap** | **Exceed by adding prediction.** DamageMap is post-fire; agent is pre/during fire. | Post-fire imagery for validation feedback loop |
| **FARSITE/FlamMap** | **Integrate as physics engine.** Rothermel spread model + Albini spotting model are components within our agent. | Fire behavior physics engine integration |

---

## Key Takeaways for Virtual AI CAT Agent

### 1. The Market Validation Is Clear
- Delos proved physics-based wildfire models work (zero losses in LA fires on 25K portfolio)
- Zesty.ai proved property-level scoring has massive market demand (1/3 of CA insurance market)
- Verisk/Moody's PRID approvals prove regulators want forward-looking models
- ICEYE proved building-level damage assessment has immense value during active events

### 2. The Gap Is Real and Specific
No existing system simulates fire-to-building physics at the individual structure level. The market has:
- Fire behavior models that stop at the property boundary (Technosylva, FARSITE)
- Statistical risk scores that don't simulate physics (Zesty.ai, Cape Analytics, First Street)
- Portfolio loss models that use damage curves instead of building physics (Verisk, Moody's RMS)
- Post-fire detection that can't predict (ICEYE, DamageMap)
- Physics-based underwriting that outputs binary decisions, not damage predictions (Delos)

### 3. Integration Opportunities
Our agent doesn't need to replace these systems — it occupies the missing middle:
- **Consume** Cape Analytics property attributes as input features
- **Consume** First Street / Z-FIRE risk context for scenario prioritization
- **Integrate** FARSITE/Rothermel fire behavior physics as the fire-side engine
- **Validate against** ICEYE SAR data and DamageMap classifications for ground truth
- **Feed into** Verisk/Moody's CAT models for portfolio-level aggregation
- **Complement** Delos-style underwriting with damage prediction outputs
- **Enhance** Kettle/Descartes parametric products by reducing basis risk

### 4. Competitive Moat
- **Data moat:** Per-building physics simulation generates proprietary damage prediction data no one else has
- **LLM reasoning:** Natural language damage explanations with causal chains — unique in the market
- **Counterfactual modeling:** "What if" mitigation scenarios with physics-based quantification
- **Speed:** Real-time agent-per-building during active fires fills a gap no existing system addresses
- **Regulatory alignment:** California PRID framework actively seeking forward-looking models — physics-based agent approach is naturally compliant

### 5. Risks and Challenges
- **Data acquisition:** Need high-quality property attributes (partner with Cape/Zesty or build own imagery pipeline)
- **Physics engine validation:** Must demonstrate accuracy exceeding statistical models (Delos's zero-loss track record is the bar)
- **Compute cost:** Per-building physics simulation is orders of magnitude more expensive than statistical scoring
- **Regulatory acceptance:** New approach needs to demonstrate ASOP compliance and pass PRID review
- **Incumbent inertia:** Verisk and Moody's RMS have deep insurer relationships — displacement is hard, complement is easier

---

*Research compiled from public sources, product documentation, press releases, regulatory filings, and academic publications. Pricing estimates are industry-informed approximations where exact figures are not publicly available.*

---

## Related Documents

- [[ICEYE_COMPETITIVE_ANALYSIS]] — Deep dive into ICEYE's business model, SAR constellation, and insurance market positioning
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Our agent-per-building architecture that fills the gap identified in this competitive analysis
- [[FOUNDATION_MODELS_EO_RESEARCH]] — Foundation models (Prithvi, AlphaEarth, xView2) used by and competing with the systems cataloged here
- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — The predictive features that differentiate our physics-based approach from statistical risk scores (Zesty, Cape, First Street)
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Data sources consumed by the systems analyzed here (DINS, LANDFIRE, SAR, fire perimeters)
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Fire physics fundamentals underlying the fire behavior simulation tools (FARSITE, FlamMap, Technosylva) reviewed here
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — NIST research on building ignition mechanisms that inform the physics-based underwriting approaches (Delos, Green Shield)
- [[SWISS_RE_BELLWETHER_ANALYSIS]] — Deep analysis of Swiss Re's Bellwether wildfire model (600 geospatial layers, CatNet integration, Alphabet X partnership)
