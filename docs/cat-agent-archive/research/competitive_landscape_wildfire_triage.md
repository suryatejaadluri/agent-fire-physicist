# Competitive Landscape: Wildfire Simulation + Insurance Claims Triage

**Research Date:** February 11, 2026
**Classification:** Brutally Honest Assessment
**Prepared by:** J.A.R.V.I.S.

---

## Executive Summary

**The bad news:** The physics has indeed existed for 50 years, and large insurers absolutely have CAT models. Several companies already combine fire behavior physics, ember transport, building vulnerability, and satellite data for insurance. The Big 3 CAT modelers (Verisk, Moody's RMS, CoreLogic) all have wildfire models approved by California regulators. Multiple well-funded insurtechs (Delos, Kettle, Zesty.ai) are already in market.

**The worse news:** The specific combination we're proposing -- Rothermel + Albini ember transport + building vulnerability + EO data for claims triage -- is conceptually similar to what Verisk, Moody's RMS, and Delos already do. Verisk's model explicitly simulates ember spotting and structure-to-structure spread. Moody's RMS v2.0 has an urban conflagration module. Delos uses physics-based fire behavior with NASA EO data.

**The good news:** Nobody has nailed the POST-EVENT claims triage use case with physics-based modeling. The existing models are all built for PRE-EVENT underwriting and pricing. Post-event, insurers still rely on boots-on-ground adjusters, ICEYE's binary destroyed/undamaged satellite classification, and drone imagery. There's a real gap between the fire physics models and the claims workflow.

---

## 1. Competitor Matrix

### Tier 1: Big 3 CAT Modelers (Enterprise)

| Company | What They Do | Model Type | Fire Physics? | Ember Transport? | Building-Level? | Claims Triage? | Gap vs. Our Approach |
|---------|-------------|------------|--------------|------------------|-----------------|----------------|---------------------|
| **Verisk (AIR)** | Full probabilistic wildfire CAT model, CA-approved for ratemaking (Jul 2025) | Physics-based + statistical hybrid | Yes -- fire spread simulation using fuel, terrain, wind | Yes -- explicit ember generation and spotting, fires can jump firebreaks | Yes -- structure-level vulnerability + mitigation scoring | NO -- model is for underwriting/pricing, not claims | They have the physics engine but don't apply it to post-event triage |
| **Moody's RMS** | North America Wildfire HD v2.0, CA-approved (Aug 2025) | Physics-based + ML hybrid | Yes -- simulates fire start, travel, intensity | Yes -- explicitly models urban conflagration including house-to-house spread | Yes -- property-level and community-wide mitigation | NO -- pricing and portfolio management only | Same physics, no claims workflow. They added urban conflagration module post-LA fires |
| **CoreLogic (Cotality)** | Wildfire Risk Score (WFRS) + Mitigation Score (WFMS) + probabilistic model | Statistical/ML with physics inputs | Limited -- 30m resolution fuel/slope/wind scoring | Mentioned -- "proximity to ember-generating areas" but not full simulation | Yes -- AI/ML prefills 12 CA-mandated mitigation factors | NO -- underwriting tool only | Lighter on physics, heavier on ML. No claims use case |

### Tier 2: InsurTech Disruptors

| Company | What They Do | Model Type | Fire Physics? | Ember Transport? | Building-Level? | Claims Triage? | Gap vs. Our Approach |
|---------|-------------|------------|--------------|------------------|-----------------|----------------|---------------------|
| **Delos Insurance** | MGA writing wildfire-exposed homeowners in CA. Zero losses in LA fires (25K policies) | Physics-based (partnership with Spatial Informatics Group, 100+ academics) | Yes -- fire spread simulation, fuel continuity, wind alignment | Implicitly -- models "ember dynamics" and fuel structure | Yes -- structural hardening, neighborhood-level | NO -- underwriting only. They decline risky areas, not triage claims | Most similar to our physics approach. But they're an MGA, not a claims tool. CEO says "risk isn't about whether fire starts -- it's about whether landscape allows it to become unstoppable" |
| **Kettle** | Reinsurance MGA using deep learning. Lloyd's Lab alumni | ML/AI (Swarm Neural Networks) | Not Rothermel -- 3 AI models (ignition, spread, vulnerability) trained on 130TB data | Not physics-based -- ML pattern matching on historical burns | Yes -- 70 risk indicators per property | NO -- reinsurance pricing | ML-heavy, not physics-based fire behavior. Good loss prediction (97% accuracy on CA burns) but black-box |
| **Zesty.ai (Z-FIRE)** | Property-level wildfire risk scoring, adopted by Berkshire Hathaway, Cincinnati Insurance, Kin | AI/ML trained on historical loss data | No explicit physics -- uses "expert fire science" + AI | Not explicit -- evaluates "vegetation density, nearby building density" | Yes -- trained on largest historical wildfire loss database | NO -- underwriting/rating only | Pure ML approach. Claims 44X improvement over regional models but no physics simulation |
| **Cape Analytics** | Computer vision on aerial/satellite imagery for property intelligence | AI/Computer Vision | No -- vegetation analysis, not fire behavior | No -- measures "defensible space" and proximity, not ember dynamics | Yes -- property-level vegetation, roof material, structure setback | Partial -- can assess post-event damage via imagery change detection | Imagery analysis, not fire simulation. Strong on property attributes |
| **ICEYE** | SAR satellite constellation for post-event damage assessment | SAR satellite + ML classification | No | No | Yes -- building-level binary (destroyed/undamaged) within 24 hours | YES -- closest to claims triage. First product of its kind | Binary classification only. No fire physics, no partial damage, no "why did this building burn" |
| **Green Shield Risk Solutions** | MGA + wildfire analytics using Technosylva's FireSim | Physics-based (Technosylva fire spread) | Yes -- simulates 100 fires within 5-mile radius | Likely -- Technosylva captures fire spread mechanisms | Yes -- 200+ wildfire data points per property | YES -- "Property Guardian Overwatch" for active wildfire intelligence and triage priorities | Closest competitor to our vision. Just launched (2025). Uses Technosylva for physics + their own analytics for triage |

### Tier 3: Adjacent Players

| Company | What They Do | Model Type | Claims Triage? | Gap vs. Our Approach |
|---------|-------------|------------|----------------|---------------------|
| **OroraTech + Opterrix** | Thermal satellite constellation for early fire detection + insurance platform. USAA pilot | Satellite thermal + AI fire spread | Partial -- "prioritize claims triage and issue early warnings" | Detection-focused, not retrospective claims evidence |
| **Technosylva** | Fire behavior simulation SaaS for fire agencies. FireSim engine | Physics-based fire spread (FARSITE-heritage) | No -- sells to fire agencies, not directly to insurers (except via Green Shield) | The engine behind Green Shield. Not directly competing in insurance |
| **ImageCat** | Post-disaster damage assessment using satellite/aerial imagery | Remote sensing + ML | Partial -- damage classification for earthquakes, expanding to wildfire | Earthquake-focused, wildfire is secondary |
| **AISIX Solutions** | Canadian wildfire risk intelligence, S&P 500 contract | Physics + ML hybrid | No -- underwriting/risk scoring | Canada-focused, early stage |
| **Nearmap/Spexi** | Aerial imagery providers for pre/post-event comparison | High-res aerial imagery | Partial -- imagery for claims validation | Imagery pipeline, not analytics |
| **Guidewire HazardHub** | Property risk data platform integrated into claims workflows | Risk scoring aggregation | Partial -- feeds into claims management systems | Aggregator, not fire behavior modeler |

---

## 2. Do Existing CAT Models Use Rothermel + Ember Transport?

### Honest Answer: Yes, Partially

**Verisk (AIR):** Their model "explicitly captures all the major methods of fire spread (surface fires, canopy fires, and others)" and models "ember generation and downwind spread" that "can initiate secondary ignitions (spotting) considerably ahead of the fire front." While they don't publicly confirm using Rothermel by name, the fire spread methodology is rooted in the same physics tradition. Their documentation references "physical intensity (flame length) of the leading edge" -- standard Rothermel output parameters. Source: [Verisk Bushfire Model](https://www.verisk.com/blog/beyond-the-fire-the-science-of-bushfire-risk-modeling-in-australia/)

**Moody's RMS v2.0:** The model "doesn't just examine where a fire might burn in the wildland; it explicitly simulates the leap to a dense urban environment -- the house-to-house spread that defines an urban conflagration." They incorporate "advanced science" for fire behavior including all major spread mechanisms. Source: [Moody's Wildfire HD v2.0](https://www.moodys.com/web/en/us/insights/insurance/advancing-wildfire-risk-management-with-the-north-america-wildfire-hd-version-20-model.html)

**Kettle:** Uses 3 separate ML models (ignition, spread, vulnerability) consuming 130TB of data. NOT physics-based Rothermel -- they use Swarm Neural Networks. Source: [Kettle Case Study](https://www.tribe.ai/case-studies/kettle-uses-machine-learning-to-balance-risk-in-a-changing-climate)

**Delos:** Partners with Spatial Informatics Group (100+ academics) and uses NASA LANDFIRE data, fire spread simulation, and "ember dynamics." Closest to a pure physics-based approach among insurtechs. The CEO explicitly argues for physics-based assessment over ignition probability. Source: [Delos Carrier Management](https://www.carriermanagement.com/features/2025/01/30/271058.htm)

**Bottom line:** The Big 3 have fire physics engines that incorporate Rothermel-heritage spread models and ember transport. They just don't talk about it in marketing materials because insurers care about loss ratios, not differential equations.

---

## 3. What Does FARSITE/FlamMap Actually Do? Why Don't Insurers Use It Directly?

### What FARSITE Does
FARSITE (Fire Area Simulator) was developed by Mark Finney at the USDA Missoula Fire Sciences Laboratory. It uses Huygens' principle to simulate wildfire spread via expanding ellipsoidal wave fronts with heterogeneous terrain, fuels, and weather conditions changing over space and time. It's the gold standard for fire behavior prediction used by federal and state fire agencies. Source: [FARSITE - Fire Lab](https://www.firelab.org/project/farsite)

### Why Insurers Don't Use FARSITE Directly

1. **FARSITE is a tactical tool, not a probabilistic risk engine.** It simulates a SINGLE fire under specific weather conditions. Insurance CAT models need to simulate MILLIONS of possible fires across decades to build loss exceedance curves. FARSITE runs are computationally expensive and designed for real-time fire management, not actuarial pricing.

2. **No vulnerability component.** FARSITE tells you where fire spreads and at what intensity. It doesn't tell you whether Building A (stucco roof, 100-ft defensible space) survives while Building B (wood shake roof, brush to the eaves) burns down. Insurance needs the damage-to-dollars translation.

3. **Input data requirements.** FARSITE requires high-resolution fuel maps (LANDFIRE), weather streams, and terrain data configured per-scenario. Setting up a run for a specific location is expert work. Insurers need a push-button risk score per address.

4. **Not designed for urban environments.** FARSITE models wildland fire spread through vegetation fuels. It doesn't model structure-to-structure fire spread in urban/suburban settings -- which is exactly what caused the catastrophic losses in the 2025 LA fires (urban conflagration).

5. **No stochastic event catalog.** Insurance regulators (especially California) require a stochastic events set -- thousands to millions of simulated fire seasons. FARSITE is deterministic. The CAT modelers (Verisk, RMS) built their own probabilistic wrappers around fire behavior physics.

### What the CAT Modelers Actually Did
They took the fundamental physics (Rothermel-style spread equations, Albini-style ember models) and wrapped them in:
- Stochastic ignition models (where fires start)
- Probabilistic weather generators (wind, humidity scenarios)
- Monte Carlo simulation frameworks (millions of runs)
- Vulnerability functions (damage ratio per building type)
- Financial loss modules (policy terms, deductibles, reinsurance)

This is a multi-year, multi-million-dollar engineering effort. FARSITE was just one building block.

---

## 4. Has Anyone Productized Ember Transport Modeling for Insurance?

### Yes -- But Only Inside CAT Models

**Verisk:** "Ember generation and downwind spread can initiate secondary ignitions (spotting) considerably ahead of the fire front and may allow a [fire] to jump natural and human-constructed fire breaks. Ember generation, the primary method by which fires spread into the WUI and even reach urban areas in extreme scenarios, is captured explicitly in the AIR model." Source: [Verisk Wildfire Models](https://www.verisk.com/products/wildfire-models/)

**Moody's RMS v2.0:** Explicitly simulates house-to-house spread (urban conflagration). The v2.0 release was specifically motivated by the 2025 LA fires demonstrating that WUI-to-urban conflagration is the dominant loss mechanism.

**Delos:** References "ember dynamics" as a key differentiator. Their CEO Kevin Stein argues: "Risk isn't about whether a fire starts -- it's about whether the landscape allows it to become unstoppable." Source: [Risk & Insurance](https://riskandinsurance.com/wildfire-insurance-needs-physics-based-risk-assessment-not-just-ignition-probability/)

**IBHS Research:** The Insurance Institute for Business & Home Safety has extensive laboratory research on ember exposure and building vulnerability. They found embers cause up to 90% of home ignitions during wildfire events. Their research on vent entry, deck vulnerability, and ember-resistant buffers directly feeds into building vulnerability models. Source: [IBHS Ember Research](https://ibhs.org/wildfire/building-vulnerability-to-ember-exposure/)

**WindTL (Improving Aviation):** A cutting-edge ember spotting model combining physics, ML, and in-situ data for wildfire management. Not insurance-focused yet. Source: [WindTL](https://www.improvingaviation.com/resources/revolutionizingwildfiremanagment)

### As a Standalone Product for Claims? No.
Nobody sells "here's the ember transport analysis for your specific claim" as a product. The ember physics are buried inside enterprise CAT models or academic research tools.

---

## 5. What's the Actual Gap?

### It's NOT Technical. It's NOT Data. It's a WORKFLOW gap.

Here's the honest breakdown:

#### What Already Exists (Not a Gap)
- **Fire spread physics** -- Rothermel, Albini, FARSITE, FlamMap are mature (50 years). Verisk and RMS have productized them.
- **Ember transport** -- Modeled by Verisk, RMS, and IBHS research. Well-understood physics.
- **Building vulnerability** -- IBHS has extensive research. CoreLogic prefills 12 CA-mandated mitigation factors. Cape Analytics reads defensible space from imagery.
- **Satellite EO data** -- ICEYE does SAR damage assessment. OroraTech does thermal detection. Delos uses NASA LANDFIRE and imagery.
- **Pre-event wildfire risk scoring** -- Zesty.ai, Cape Analytics, CoreLogic, Verisk FireLine all do this at property level.

#### Where the REAL Gaps Are

**Gap 1: Post-event physics-informed claims triage (THE OPPORTUNITY)**

Current post-event workflow:
1. Fire happens
2. ICEYE says "destroyed" or "undamaged" (binary, 24 hours)
3. Drone/aerial imagery shows physical damage (days to weeks)
4. Adjusters visit site (weeks to months, massive backlog)
5. Claims are processed based on adjuster reports and photos

What's missing: Nobody takes the fire physics (how did the fire actually spread? what was the ember exposure? what was the flame front intensity at this specific building?) and combines it with building vulnerability (this building had a Class A roof, 5-ft stucco, but vents weren't ember-resistant) to produce a **per-building damage probability and cause-of-loss narrative** in the first 48 hours.

This is the gap between ICEYE saying "it's destroyed" and an adjuster spending 4 hours on-site documenting WHY it's destroyed.

**Gap 2: Partial damage assessment**

ICEYE only classifies destroyed vs. undamaged. Most buildings in a wildfire zone have PARTIAL damage -- smoke, heat, ember entry through vents, melted siding, cracked windows. Nobody models this from physics. Adjusters have to visit to assess partial damage. Source: [ICEYE Wildfire Insights](https://www.iceye.com/solutions/insurance/wildfire-insights)

**Gap 3: Claims evidence packs**

Adjusters need documentation: What caused the damage? Was it direct flame, radiant heat, or ember attack? Was the defensible space maintained? Did the building meet code? Nobody packages the fire behavior analysis + building data + EO imagery into a ready-to-go claims evidence pack.

**Gap 4: Triage prioritization with physics**

Current triage is geographic (zip code) or binary (ICEYE destroyed/not). Nobody triages by: "this building had 3x the ember exposure of its neighbor because of upwind fuel load and vent type -- inspect this one first, the other can wait."

**Gap 5: Structure-to-structure validation gap**

Per the Cal Poly Humboldt report to CDI: "Gaps propagate uncertainty, particularly in structure-to-structure spread models, where empirical validation is nearly impossible without granular, real-world datasets." The models exist in theory but lack field validation data. Source: [CDI Public Wildfire Model Strategy](https://www.insurance.ca.gov/01-consumers/180-climate-change/upload/Public-Wildfire-Model-Strategy-Group-Chaired-by-Cal-Poly-Humboldt-Future-Directions-and-Considerations-05-16-2025.pdf)

---

## 6. What Do Large Insurers ACTUALLY Use for CAT Claims Triage Today?

Based on research and industry reporting:

### During an Active Wildfire Event
1. **CAT team activation** -- carriers deploy internal CAT teams and contract with independent adjusters
2. **ICEYE Wildfire Insights** -- building-level destroyed/undamaged classification via SAR within 24 hours (adopted by major carriers)
3. **OroraTech/Opterrix** -- thermal satellite detection and fire spread forecasts (USAA pilot)
4. **Property Guardian Overwatch (Green Shield)** -- 1-14 day fire spread forecasts with property-level exposure
5. **Cape Analytics** -- post-event aerial imagery comparison for property damage

### During Claims Processing
1. **Guidewire ClaimCenter** -- core claims management system used by most P&C carriers
2. **Independent adjusters + public adjusters** -- boots on ground (massive bottleneck)
3. **Drone imagery** -- property-level damage documentation
4. **Xactimate** -- repair cost estimation software (standard tool)
5. **Manual photo documentation** -- adjusters take hundreds of photos per property

### What They DON'T Use
- Physics-based fire behavior analysis per building
- Ember exposure modeling per address
- Automated cause-of-loss narratives
- Building vulnerability scoring integrated into claims workflow
- Partial damage prediction from fire physics

### The Bottleneck
From the industry analysis: "Notice of loss must be given to an intake adjuster, then reviewed by a desk adjuster, followed by field inspection by an adjuster or independent adjuster, and inspection reports must then be submitted to a carrier quality review team." Each step is manual. During a CAT event with 16,000+ destroyed structures, this creates a backlog measured in months. Source: [Insurance Journal Viewpoint](https://www.insurancejournal.com/news/west/2025/09/02/837381.htm)

---

## 7. Recent Startups (2020-2026) in Wildfire InsurTech

| Startup | Founded | Funding | What They Offer | Status (Feb 2026) |
|---------|---------|---------|----------------|-------------------|
| **Delos Insurance** | 2017 | Corporate-funded | MGA with physics-based wildfire model. Zero losses in LA fires across 25K policies. Expanded to 270K additional homes post-fires | Active, growing rapidly. Strategic partnership with InnSure (Feb 2026) |
| **Kettle** | 2020 | VC-backed, Lloyd's Lab | Reinsurance MGA with deep learning wildfire model. 3 AI models consuming 130TB data | Active, writing reinsurance in Bermuda/London |
| **Zesty.ai** | 2019 | Series B+ | Z-FIRE wildfire risk model. Adopted by Berkshire Hathaway, Cincinnati Insurance, Kin. 40% CA homeowners market | Market leader in ML-based risk scoring |
| **Green Shield Risk** | ~2023 | Unknown | MGA + analytics. Property Guardian suite with Technosylva fire physics + ImageCat damage assessment | Active, launched Overwatch (2025) |
| **ICEYE** | 2014 | 300M+ total | SAR satellite constellation for post-event building damage assessment. First-of-kind wildfire insights | Active, established in insurance market |
| **OroraTech** | 2018 | VC-backed | Thermal satellite constellation for early wildfire detection. Partnership with Opterrix for insurance | Active, USAA pilot (2025) |
| **Opterrix** | ~2022 | Unknown | Insurance-focused geospatial risk platform integrating OroraTech data | Active, USAA pilot |
| **AISIX Solutions** | ~2021 | Public (AISXF) | Canadian wildfire risk intelligence. Wildfire 3.0 + Climate Genius dashboard. S&P 500 contract | Active, early commercial traction |
| **Pinepeak** | ~2024 | Unknown | "Ultra-high-resolution wildfire risk assessment" (UK-based) | Early stage |

---

## 8. Academic Research Connections

### Key Research Centers
- **Missoula Fire Sciences Laboratory (USDA)** -- Birthplace of Rothermel model, FARSITE, FlamMap. Still active in fire behavior research
- **IBHS (Insurance Institute for Business & Home Safety)** -- Ember exposure testing, building vulnerability research. Their finding that "embers cause up to 90% of home ignitions" is foundational
- **Spatial Informatics Group (SIG)** -- Delos's academic partner. 100+ researchers. Proprietary fire behavior algorithms
- **Cal Poly Humboldt** -- Leading California's Public Wildfire Model Strategy Group for CDI
- **Stanford** -- AI system for post-wildfire building damage classification from satellite imagery

### Key Publications/Findings
- **Rothermel (1972):** "A Mathematical Model for Predicting Fire Spread in Wildland Fuels" -- foundational, still embedded in every fire behavior system
- **Albini (1976, 1979):** Surface fire spread adjustments and ember transport physics
- **IBHS (2010-present):** Systematic research on ember entry through vents, deck vulnerability, ember-resistant buffers
- **Nature Communications (2025):** "Fire risk to structures in California's Wildland-Urban Interface" -- XGBoost classifier predicting structure survivability to 82% accuracy
- **Cal Poly Humboldt/CDI (2025):** "Future Directions and Considerations of Modeling Wildfire Risk" -- identified structure-to-structure spread validation as a critical gap

---

## 9. Why Hasn't Physics-Based Claims Triage Been Built? (Honest Assessment)

### Reason 1: The incentives are misaligned
CAT modelers (Verisk, RMS, CoreLogic) make money selling PRE-EVENT risk models to underwriters and reinsurers. That's a $2B+ market. Claims triage is a different buyer (claims VP, not actuarial VP), different sales cycle, different integration point (ClaimCenter, not rating engine). The physics team and the claims team don't talk to each other.

### Reason 2: Real-time physics simulation is hard
Running Rothermel-based fire spread simulation for a specific active event requires real-time weather data, current fuel conditions, and significant compute. FARSITE was designed for fire agencies with trained analysts, not for SaaS delivery within 24 hours of a CAT event. The CAT modelers run their simulations offline for event catalogs, not in real-time.

### Reason 3: Building-level data was historically garbage
Until recently, insurers didn't have good property-level data on construction materials, vent types, defensible space, roof class. Cape Analytics and Zesty.ai changed this in the last 3-5 years with AI-powered imagery analysis. The vulnerability models couldn't be property-specific because the data wasn't there.

### Reason 4: The claims process doesn't want physics -- it wants photos
Adjusters and their managers are trained on visual damage documentation. The claims workflow runs on Xactimate repair estimates and photo evidence. Telling an adjuster "the ember exposure intensity at this location was 2.3 kW/m2 based on our Rothermel simulation" doesn't fit into any existing workflow. Claims teams want: damaged/not damaged, photos, repair estimate.

### Reason 5: Regulatory/legal caution
Using a physics simulation to determine claim validity raises legal questions. If your model says "this building should have survived based on our physics" but the adjuster finds it burned, who's right? Insurers are conservative about introducing model-driven claims decisions that could lead to bad faith lawsuits.

### Reason 6: It's a chicken-and-egg data problem
Physics-based claims models need post-fire validation data (which building actually burned, at what damage level, and why) to prove accuracy. But that data only comes from... claims adjusters doing inspections. The structure-to-structure validation gap cited by Cal Poly Humboldt is real: "empirical validation is nearly impossible without granular, real-world datasets."

---

## 10. Where the REAL Opportunity Is

### The "Evidence Pack" Wedge -- Between ICEYE and the Adjuster

**What exists:** ICEYE tells you binary destroyed/undamaged within 24 hours. Then there's a 2-8 week gap before adjusters complete on-site inspections.

**What's missing:** A physics-informed, building-specific damage assessment that:
1. Reconstructs fire spread through the specific neighborhood using actual weather + fuel conditions
2. Estimates ember exposure, radiant heat flux, and flame contact per building
3. Cross-references building attributes (roof type, siding, vents, defensible space)
4. Produces a damage probability by mechanism (ember ignition via vents, direct flame, radiant heat, structure-to-structure spread)
5. Prioritizes which buildings need urgent field inspection vs. which can be desk-adjusted
6. Generates a cause-of-loss narrative with supporting data for the claims file

### Why This Could Work NOW (2026)

1. **California regulation demands it.** The CDI Wildfire Catastrophe Model Checklist (Jan 2025) requires models to address "fire intensity, flame length, ember deposition" and building mitigation. The regulatory framework is creating demand for physics-based outputs. Source: [CDI Checklist](https://www.insurance.ca.gov/01-consumers/180-climate-change/upload/WildfireCatastropheModelChecklist_PRID_20250101.pdf)

2. **Post-LA fires urgency.** $30-44.5B in insured losses. 16,000+ structures. Adjusters overwhelmed. The industry is desperately seeking faster claims processing. Source: [Morningstar via Insurance Journal](https://www.insurancejournal.com/news/west/2026/01/06/853253.htm)

3. **Building data now exists.** Cape Analytics, Zesty.ai, and CoreLogic have property-level attributes (roof type, vegetation, defensible space) at scale. The vulnerability model inputs are available.

4. **Satellite data is abundant.** ICEYE (SAR), OroraTech (thermal), Sentinel-2 (optical), LANDFIRE (fuels) -- the EO data pipeline is mature.

5. **Compute is cheap.** Cloud GPU instances can run fire spread simulations orders of magnitude faster than when FARSITE was designed. What took fire agencies hours can now run in minutes.

6. **Delos proved the thesis.** Their zero-loss result on 25K policies validates that physics-based fire behavior assessment works for risk selection. The question is: can the same physics inform claims triage?

### Who Would Buy This?

**Primary buyer:** VP of Claims or CAT Claims Manager at a mid-to-large P&C carrier writing wildfire-exposed business in California.

**Use case:** "When the next fire hits, I need to triage 5,000 claims in the first 72 hours instead of sending 200 adjusters into a disaster zone for 6 weeks."

**Alternative buyer:** Public adjusters and independent adjusting firms who need to process claims faster for their clients.

**Adjacent buyer:** California CDI, which is building a public wildfire catastrophe model and may need post-event validation tools.

---

## 11. What's Been Tried and Failed

### Known Failures/Pivots

1. **FARSITE-for-insurance direct ports:** Multiple academic groups have attempted to run FARSITE simulations for insurance risk scoring. These consistently failed because FARSITE is deterministic (single scenario), computationally expensive, and requires expert configuration. The CAT modelers solved this by building custom probabilistic wrappers -- they didn't use FARSITE directly.

2. **Pure ML approaches that ignore physics:** Early wildfire ML models (pre-2020) often relied on historical burn area regression or satellite-derived fire probability maps. These failed during novel events like the 2025 LA fires because they couldn't extrapolate to conditions outside training data. This is why Delos specifically argues for physics-based approaches. Source: [Risk & Insurance](https://riskandinsurance.com/wildfire-insurance-needs-physics-based-risk-assessment-not-just-ignition-probability/)

3. **Drone-only post-event assessment:** Several startups tried to build drone-based damage assessment platforms. These work for individual property inspections but can't scale to 16,000 buildings in the first 72 hours. The bottleneck is flight time, airspace restrictions, and processing latency.

4. **Parametric wildfire insurance:** Descartes Underwriting and others have tried parametric triggers (e.g., "if burned area > X acres, pay Y"). These are conceptually clean but struggle with moral hazard, basis risk, and policyholder acceptance. Not a mainstream replacement for indemnity claims.

---

## 12. Competitive Positioning Map

```
                    PRE-EVENT                           POST-EVENT
                    (Underwriting/Pricing)              (Claims/Triage)

Physics-Based    +--------------------------+     +------------------+
                 | Verisk (AIR)             |     |                  |
                 | Moody's RMS v2.0         |     |   ** OUR GAP **  |
                 | Delos Insurance          |     |                  |
                 | Technosylva/Green Shield |     +------------------+
                 +--------------------------+

ML/Statistical   +--------------------------+     +------------------+
                 | Zesty.ai (Z-FIRE)        |     | ICEYE (binary)   |
                 | Kettle (neural nets)     |     | Cape Analytics   |
                 | CoreLogic (WFRS)         |     | DamageMap (acad) |
                 | AISIX                    |     | Drones/aerial    |
                 +--------------------------+     +------------------+

Satellite/EO     +--------------------------+     +------------------+
                 | OroraTech (thermal)      |     | ICEYE (SAR)      |
                 | Cape Analytics (imagery) |     | OroraTech (burnt)|
                 | Nearmap/Spexi            |     | Nearmap (aerial) |
                 +--------------------------+     +------------------+
```

**The upper-right quadrant -- physics-based post-event claims triage -- is essentially empty.**

Green Shield's Property Guardian Overwatch comes closest with 1-14 day fire spread forecasts during active events, but it's oriented toward active-event response and portfolio monitoring, not retrospective claims evidence generation.

---

## 13. Key Evidence & Quotes

> "Risk isn't about whether a fire starts -- it's about whether the landscape allows it to become unstoppable."
> -- Kevin Stein, CEO, Delos Insurance Solutions ([Risk & Insurance](https://riskandinsurance.com/wildfire-insurance-needs-physics-based-risk-assessment-not-just-ignition-probability/))

> "Approximately 50% of properties currently insured through California's FAIR Plan may qualify for private market coverage under more precise risk assessment."
> -- Delos analysis, Jan 2025 ([beinsure.com](https://beinsure.com/news/la-wildfires-reveal-gaps-in-insurance-wildfire-risk-models/))

> "Gaps propagate uncertainty, particularly in structure-to-structure spread models, where empirical validation is nearly impossible without granular, real-world datasets."
> -- Cal Poly Humboldt, CDI Public Wildfire Model Strategy Group, May 2025 ([CDI Report](https://www.insurance.ca.gov/01-consumers/180-climate-change/upload/Public-Wildfire-Model-Strategy-Group-Chaired-by-Cal-Poly-Humboldt-Future-Directions-and-Considerations-05-16-2025.pdf))

> "Embers cause up to 90% of home and business ignitions during wildfire events."
> -- Insurance Institute for Business & Home Safety ([IBHS](https://ibhs.org/wildfire/building-vulnerability-to-ember-exposure/))

> "The model doesn't just examine where a fire might burn in the wildland; it explicitly simulates the leap to a dense urban environment -- the house-to-house spread that defines an urban conflagration."
> -- Moody's RMS on Wildfire HD v2.0 ([Moody's](https://www.moodys.com/web/en/us/insights/insurance/advancing-wildfire-risk-management-with-the-north-america-wildfire-hd-version-20-model.html))

> "Notice of loss must be given to an intake adjuster, then reviewed by a desk adjuster, followed by field inspection by an adjuster or independent adjuster, and inspection reports must then be submitted to a carrier quality review team."
> -- Insurance claims workflow bottleneck analysis ([Insurance Journal](https://www.insurancejournal.com/news/west/2025/09/02/837381.htm))

> "The Verisk Wildfire Model for the United States incorporates leading knowledge of the wildfire hazard and vulnerability as well as recent trends... accounts for both property-level and community-level mitigation efforts."
> -- Verisk press release on CA certification, Jul 2025 ([Verisk](https://www.verisk.com/company/newsroom/verisk-sets-precedent-as-first-to-complete-wildfire-catastrophe-model-review-process-in-california-for-insurance-ratemaking/))

> "ICEYE Wildfire Insights delivers building-level damage assessment with binary classification (destroyed/undamaged) within 24 hours."
> -- ICEYE product documentation ([ICEYE](https://www.iceye.com/solutions/insurance/wildfire-insights))

---

## 14. Final Honest Assessment

### What We CANNOT Claim
- That we're the first to use fire physics for insurance (Verisk, RMS, Delos already do)
- That nobody does ember transport modeling (Verisk explicitly does)
- That building vulnerability modeling is novel (IBHS, CoreLogic, Cape Analytics all do it)
- That EO data for wildfire insurance is new (ICEYE, OroraTech, Cape Analytics, Delos all use it)

### What We CAN Claim (If We Build It)
- **First physics-based post-event claims triage system** that combines fire spread reconstruction, ember exposure analysis, building vulnerability, and EO damage validation into a per-building claims evidence pack
- **Bridges the 2-8 week gap** between ICEYE's binary "destroyed/undamaged" and adjuster completion
- **Partial damage modeling** that no current product addresses (everything is binary destroyed vs. intact)
- **Cause-of-loss narratives** -- not just "did it burn" but "why did it burn and what mechanism caused it"
- **Claims prioritization by fire physics** -- not just geography, but ember exposure intensity and building vulnerability

### Risk Factors
1. **Green Shield + Technosylva** is the most dangerous near-competitor. They have fire physics (Technosylva) and are building claims-adjacent tools (Overwatch). If they pivot to post-event claims evidence, they'd be ahead of us.
2. **Verisk could do this tomorrow.** They have the fire physics engine, the building data, and the insurance industry relationships. They haven't because claims triage isn't their business model (they sell to underwriting/actuarial). But if the market demands it, they could build it in 6-12 months.
3. **Validation data.** We face the same chicken-and-egg problem everyone else does: we need post-fire ground truth data to validate physics-based damage predictions. Without validation, no insurer will trust our output for claims decisions.
4. **Delos's academic firepower.** 100+ academics at SIG giving them proprietary fire behavior algorithms. We'd need comparable scientific credibility.

### The One-Line Pitch (If We Proceed)
"We turn 50 years of fire physics into 48-hour claims evidence packs -- the missing link between satellite detection and the adjuster's clipboard."

---

*Research compiled from 30+ sources across insurance industry publications, company websites, regulatory filings, and academic literature. All claims verified against primary sources where possible.*
