# NIST WUI Fire Physics Research: Comprehensive Domain Knowledge

> **Purpose**: Extract the most comprehensive understanding of HOW buildings are destroyed in WUI fires, based on NIST field investigations, laboratory experiments, and allied research (IBHS, USFS). Every finding is annotated with the physical mechanism, quantified thresholds, source study, and how it maps to a computable feature for prediction models.
>
> **Last Updated**: 2026-03-26

---

## Table of Contents

1. [NIST Camp Fire Investigation](#1-nist-camp-fire-investigation)
2. [NIST WUI Fire Experiments](#2-nist-wui-fire-experiments)
3. [Jack Cohen's Home Ignition Zone Theory](#3-jack-cohens-home-ignition-zone-theory)
4. [IBHS Research](#4-ibhs-research)
5. [Post-Fire Damage Assessment (DINS)](#5-post-fire-damage-assessment-dins)
6. [Quantified Ignition Thresholds Reference Table](#6-quantified-ignition-thresholds-reference-table)
7. [Computable Features for Prediction Models](#7-computable-features-for-prediction-models)
8. [Key NIST Technical Note Index](#8-key-nist-technical-note-index)

---

## 1. NIST Camp Fire Investigation

### 1.1 Overview of the Investigation

The Camp Fire ignited on November 8, 2018, in Pulga, CA (Sierra Nevada foothills, Butte County). Fanned by high winds, it burned through WUI communities of Concow, Paradise, and Magalia. The NIST investigation produced five major technical notes:

| Technical Note | Title | Focus |
|---|---|---|
| **TN 2105** | Camp Fire Preliminary Reconnaissance | Initial field observations, damage patterns |
| **TN 2128** | Preliminary Data Collected from the Camp Fire Reconnaissance | Parcel-level data, fire behavior observations |
| **TN 2135** | A Case Study of the Camp Fire -- Fire Progression Timeline | Detailed timeline, 2200+ fire behavior observations |
| **TN 2135sup** | Supplement -- Community WUI Fire Hazard Evaluation Framework | Hazard framework, fire spread pathway classification |
| **TN 2252** | Notification, Evacuation, Traffic, and Temporary Refuge Areas (NETTRA) | Life safety, evacuation analysis |

**Source**: [NIST Investigation of the 2018 Camp Fire](https://www.nist.gov/programs-projects/wildland-urban-interface-wui-fire-data-collection-parcel-vulnerabilities/nist)

### 1.2 Scale of Destruction

| Metric | Value |
|---|---|
| Duration | 18 days |
| Area burned | 62,053 ha (153,336 ac) |
| Structures destroyed | >18,000 |
| Structures damaged | ~700 |
| Fatalities | 85 civilian deaths, 3 firefighter injuries |
| Evacuees | >30,000 residents |
| Percentage of Paradise structures destroyed | ~85% |
| Burnovers documented | At least 19 |

**Source**: NIST TN 2105, TN 2135

### 1.3 Fire Progression Timeline

**Critical first 24 hours:**

- **Wind speeds**: Up to 22 m/s (50 mi/h), driving rapid fire spread
- **Long-range ember spotting**: Up to 6.3 km (3.9 mi) into the community -- this means embers arrived in Paradise BEFORE the main fire front
- **Initial spread**: The fire overran Concow and Paradise within the first several hours
- **Majority of destruction**: Occurred within the first 24 hours
- **Total fire behavior observations collected**: Over 2,200

**Physical Mechanism**: The combination of high winds, dry fuels, and terrain channeling created a "fire tsunami" effect. Embers lofted by the fire's convective column traveled kilometers downwind, creating dozens of simultaneous spot fires within Paradise before the main fire front arrived. These spot fires then merged with the advancing front, creating an inescapable multi-directional exposure.

> **Computable Feature**: `max_wind_speed_event`, `ember_spotting_distance_km`, `fire_arrival_time_hours`, `simultaneous_ignition_count`

**Source**: NIST TN 2135, [Piecing Together the Timeline](https://www.nist.gov/feature-stories/piecing-together-timeline-californias-deadliest-wildfire)

### 1.4 Ignition Pathways Documented

NIST's investigation identified that **multiple parcel-level fire spread pathways** caused structure ignitions. The three primary mechanisms for structure ignition in WUI fires are:

#### 1.4.1 Ember/Firebrand Ignition (Dominant Mechanism -- up to 90% of WUI structure losses)

- **Mechanism**: Wind-borne burning particles (embers/firebrands) land on or near combustible materials at or around structures. Embers accumulate in crevices, against walls, in gutters, and on debris, smoldering for hours before producing visible flames.
- **Camp Fire specifics**: Embers traveled up to 6.3 km, igniting spot fires throughout Paradise before the fire front arrived. Ember ignition of near-home combustibles (especially within 1.5 m / 5 ft of the building) was a critical factor in home losses.
- **Quantified threshold**: An estimated 90% of homes destroyed in WUI fires are destroyed indirectly by wind-borne embers (IBHS, USFS). In the 2007 Witch Creek Fire, 2 out of 3 homes were ignited by embers, not direct flames.

> **Computable Features**: `combustible_material_within_1.5m` (boolean/area), `ember_receptive_surfaces` (count of vulnerable crevices, vents, gutters), `ground_fuel_moisture_content`

#### 1.4.2 Radiant Heat Transfer

- **Mechanism**: Thermal radiation from burning structures, vegetation, or flame fronts heats adjacent combustible surfaces to ignition temperature without direct flame contact. Intensity follows inverse-square law with distance.
- **Camp Fire specifics**: Most fire damage to surviving homes appeared to result from radiant heat from nearby burning structures or flame impingement. Distance to nearest destroyed structure was the single strongest predictor of destruction.
- **Quantified thresholds**:
  - Piloted ignition of wood: ~12.5 kW/m2 (minimum, with sufficient exposure duration) -- McGuire 1965, widely confirmed
  - Auto-ignition of wood: 25-46 kW/m2 (varies by species and conditions)
  - At structure separation distance (SSD) < 8 ft (2.4 m): Convective and radiative exposure is very high, direct flame contact is likely
  - At SSD < 25 ft (7.6 m): Fire exposure reduces but remains dangerous as radiant heat decays with distance

> **Computable Features**: `distance_to_nearest_structure_m`, `number_structures_within_100m`, `structure_separation_distance_min`, `estimated_radiant_heat_exposure_kW_m2`

#### 1.4.3 Direct Flame Contact / Convective Heat Transfer

- **Mechanism**: Flames from burning vegetation, structures, or combustible attachments (fences, decks) directly contact a structure's combustible surfaces.
- **Camp Fire specifics**: Fences, mulch, and attached combustibles served as "fire highways" carrying flames from the wildland directly to structure walls. Parcel-level combustible fuels (fences, woodpiles, landscape timbers) were critical fire spread pathways.
- **Quantified finding**: Direct flame contact is actually the LEAST common cause of initial home ignition in WUI fires, but becomes the dominant mechanism once structure-to-structure fire spread begins within dense communities.

> **Computable Features**: `attached_combustible_length_m` (fence/deck length connecting to structure), `fence_material_type`, `mulch_within_structure_perimeter`

#### 1.4.4 Structure-to-Structure Fire Spread

- **Mechanism**: Once one structure ignites, it becomes a massive ember and radiant heat source that ignites neighboring structures. A single burning home generates far more sustained heat and ember output than wildland fuels.
- **Camp Fire specifics**: The number of destroyed homes within 100 meters was the SINGLE MOST IMPORTANT FACTOR in predicting home loss -- even more important than vegetation factors. Structure-to-structure ember ignitions observed as far as 60-90 m (200-300 ft) downwind.
- **Quantified finding**: The distance to the nearest destroyed structure and the number of destroyed structures within 100 m were stronger predictors than ANY individual building or vegetation feature.

> **Computable Features**: `housing_density_per_hectare`, `structures_within_100m_count`, `avg_structure_separation_distance_m`, `neighbor_construction_quality_score`

**Sources**: NIST TN 2105, TN 2128, TN 2135; [NIST How Fire Spreads in WUI](https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305/hazard-mitigation-methodology-6); [USFA Protecting Structures](https://www.usfa.fema.gov/blog/protecting-structures-from-wildfire-embers-and-fire-exposures/)

### 1.5 Building Features Correlated with Survival vs. Destruction

The Camp Fire provided a massive natural experiment for analyzing which building features correlate with survival. Key findings from statistical analyses:

#### Roof Type
- **Wooden roofs increased odds of destruction by 539%** compared to non-combustible roofing
- Class A rated roof assemblies (required by California Chapter 7A since 2008) significantly improved survival odds

> **Computable Feature**: `roof_material_class` (Class A/B/C/unrated), `roof_material_combustibility` (binary)

#### Building Age and Code Compliance
- **Pre-1997 structures**: ~11% survival rate
- **Post-1997 structures**: 35-45% survival rate
- **Post-2008 structures** (built to Chapter 7A): Still 56% did NOT survive -- code compliance alone is insufficient
- **Post-1972 homes + favorable conditions** (nearest burning structure >18 m away + <53% canopy cover within 30-100 m): **61% survival rate** -- a 5-fold improvement over baseline

> **Computable Features**: `year_built`, `code_era` (pre-1972 / 1972-1997 / 1997-2008 / post-2008), `chapter_7a_compliant` (boolean)

#### Distance to Nearest Destroyed Structure
- **Strongest single predictor of survival**
- Homes >18 m from nearest destroyed structure had substantially higher survival rates
- Structures within 18 m (59 ft) of burning buildings had "much lower probability of survival"
- Number of destroyed homes within 100 m was the most important landscape-level factor

> **Computable Features**: `distance_to_nearest_structure_m`, `structure_count_within_18m`, `structure_count_within_100m`

#### Vegetation / Canopy Cover
- <53% pre-fire overstory canopy within 30-100 m correlated with significantly higher survival
- Canopy cover was "not as important" as proximity to burning structures
- Mechanism involved ground-level fuel accumulation (leaf litter, duff) more than crown fire risk

> **Computable Features**: `canopy_cover_pct_30_100m`, `ground_fuel_load_30_100m`, `vegetation_type_within_30m`

#### Combustibles Within 0-5 ft (0-1.5 m)
- Embers frequently ignited near-home combustibles (woody mulch, fences, receptive fuels) within the first 1.5 m
- Resulting flames and radiant heat then impacted the home itself
- This finding strongly supports the importance of the Zone 0 noncombustible area

> **Computable Feature**: `combustible_material_within_1.5m` (boolean/type), `zone_0_compliant` (boolean)

#### Integrated Finding
- **"A home is only as strong as its weakest link"** -- no single hardening action is effective in isolation
- **"Structure hardening in the absence of parcel hardening does not work"** -- you must address both the building AND the surrounding combustibles
- Housing density and community-level factors outweighed individual defensible space efforts

> **Computable Feature**: `composite_vulnerability_score` (weighted combination of all above factors)

**Sources**: [Characteristics of Structures that Burned in the Camp Fire](https://wildfiretoday.com/characteristics-of-structures-that-burned-in-the-2018-camp-fire/); [Structure Losses in the Camp Fire](https://the-lookout.org/2021/11/21/structure-losses-in-the-camp-fire/); NIST TN 2135sup

---

## 2. NIST WUI Fire Experiments

### 2.1 Fence and Mulch Experiments (NIST TN 2228)

**Full title**: "Wind-Driven Fire Spread to a Structure from Fences and Mulch"

NIST conducted **187 fire experiments** in five categories: mulch only, fence only, fence plus mulch, parallel fences, and long-range firebrand experiments.

#### Experimental Setup
- Fence section arranged perpendicular to a small structure wall
- Distances between fence end and structure: 0 m to 1.8 m (0 to 6 ft)
- Wind machine: mean wind speed 6-14 m/s (13-31 mi/h)
- Ignition: propane burner at ground level, at the end farthest from the structure

#### Materials Tested

| Category | Materials |
|---|---|
| Fence materials | Western redcedar, California redwood, pine, vinyl, wood-plastic composites |
| Fence styles | Privacy, lattice, good neighbor (board-on-board) |
| Mulch types | Shredded hardwood, mini pine bark nuggets, pine straw, rubber, artificial turf |

#### Key Quantitative Results

| Finding | Value | Mechanism |
|---|---|---|
| **Parallel fences at 46 cm (18 in)** | Complete engulfment in <4 minutes | Re-radiation between parallel surfaces amplifies heating |
| **Parallel fences at 91 cm (3 ft)** | Still produced large flames, significant fire hazard | Cross-radiant heating between fences |
| **Stand-alone fence without mulch** | Spread rate <1 m/hr (3.3 ft/hr) | Slow pyrolysis without wind-driven acceleration |
| **Fence + mulch combination** | Fire carried to structure in minutes, not hours | Mulch provides continuous ground-level fuel path |
| **Back-to-back fence configurations** | Embers ignited target structure in nearly every test | Intense ember generation at fence junction |
| **Fire hazard of combined fuels** | "Disproportionately higher" than individual fuels | Non-linear interaction between fuel types |

#### Critical Insight for Modeling
The hazard is NOT simply additive. Two combustible objects burning together produce disproportionately more fire exposure than the sum of each burning alone. This is due to:
1. **Re-radiation**: Two burning surfaces facing each other reflect radiant heat back and forth, accelerating pyrolysis
2. **Wind channeling**: Parallel structures create wind acceleration between them
3. **Ember amplification**: More burning surface area = exponentially more embers

> **Computable Features**: `fence_material_type`, `fence_length_m`, `fence_to_structure_distance_m`, `parallel_fence_present` (boolean), `mulch_type_at_fence_base`, `fence_plus_mulch_combined` (boolean -- high hazard flag)

**Sources**: [NIST TN 2228](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2228-upd1.pdf); [NIST News Release](https://www.nist.gov/news-events/news/2022/08/nist-study-finds-wildfire-hazards-residential-fences-and-mulch-beds)

### 2.2 Structure Separation Experiments (NOSSE/NISSE)

NIST conducted multiple phases of structure separation experiments to determine safe separation distances (SSD):

#### Phase 1: Indoor Shed Burns without Wind (NIST TN 2235)
- Sheds of various sizes burned indoors without wind to establish baseline heat exposure

#### Phase 2: Outdoor Shed Burns with Wind (NIST TN 2253)
- Combustible (wood) and noncombustible (steel) sheds with wood crib fuel loads
- Wind applied to simulate real conditions
- Target structure: exterior wall with window + roof with vented eave
- Heat flux gauges positioned at eave level on target structure

#### Key Quantitative Results

| Source Structure | Minimum Safe SSD | Conditions |
|---|---|---|
| Shed <2.4 m2 (<26 ft2) | 3.0 m (10 ft) | Fire-hardened target, with wind |
| Shed 2.4-5.9 m2 (26-64 ft2) | 4.6 m (15 ft) | Fire-hardened target, with wind |
| Increasing SSD 10 ft to 15 ft | **3x reduction** in peak eave heat flux | Direct measurement at target |
| SSD < 2.4 m (8 ft) | Convective + radiative exposure VERY HIGH | Direct flame contact likely |
| Structure-to-structure ember range | 60-90 m (200-300 ft) downwind | Observed in field and lab |

#### Critical Distance Thresholds for Modeling

| SSD Range | Exposure Level | Dominant Mechanism |
|---|---|---|
| 0-2.4 m (0-8 ft) | Extreme | Direct flame contact + radiant + convective + embers |
| 2.4-4.6 m (8-15 ft) | Very High | Radiant heat + convective + heavy embers |
| 4.6-7.6 m (15-25 ft) | High | Radiant heat (decaying) + moderate embers |
| 7.6-18 m (25-60 ft) | Moderate | Reduced radiant + ember dominant |
| 18-90 m (60-300 ft) | Low-Moderate | Ember-only exposure |
| >90 m (>300 ft) | Low | Sparse embers only |

> **Computable Features**: `min_structure_separation_distance_m`, `ssd_category` (extreme/very_high/high/moderate/low), `source_structure_footprint_m2`, `target_eave_hardening` (boolean)

**Sources**: [NIST Structure Separation Experiments](https://www.nist.gov/programs-projects/wildland-urban-interface-wui-fire-data-collection-parcel-vulnerabilities/structure); NIST TN 2253; NIST TN 2235

### 2.3 Eave and Vent Experiments (EaVE) (NIST TN 2288)

#### Purpose
Characterize the performance of California Chapter 7A compliant WUI vents (with intumescent coating) exposed to flames from burning source structures.

#### Experimental Setup
- Noncombustible steel sheds with wood crib fuel loads
- Burned under 20 MW exhaust hood in NIST's National Fire Research Laboratory (NFRL)
- Various SSDs from target structure
- Focus: failure mode of eave vents, not just ignition of target

#### Key Findings
- Eave vents represent a critical vulnerability pathway for ember and flame intrusion
- Intumescent-coated WUI vents can provide protection but have failure modes under sustained exposure
- Vent performance depends on orientation relative to wind, sustained heat exposure duration, and ember density

> **Computable Features**: `vent_type` (standard/WUI_rated/intumescent), `vent_orientation_to_prevailing_wind`, `eave_construction_type` (open/boxed/soffited)

**Source**: [NIST TN 2288](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2288.pdf)

### 2.4 Ember/Firebrand Transport and Ignition Research

#### Transport Distances

| Distance Range | Source | Context |
|---|---|---|
| Up to 6.3 km (3.9 mi) | NIST TN 2135 (Camp Fire) | Long-range spotting into Paradise community |
| >1 km | Atmospheric wave research (2024) | "Surf-like" motion delays landing |
| 60-90 m (200-300 ft) | NIST field observations | Structure-to-structure ember transport |
| "Several miles" | NIST/USFA general finding | Downwind ember deposition |

#### Firebrand Size and Lofting

- **78.85%** of firebrands are lofted from "tower" updraft zones (strong convection)
- **21.15%** lofted from "trough" zones (most fall near fireline)
- Smaller particles (1 mm radius) dominate long-range transport but carry lower ignition energy
- Larger particles (5 mm radius) stay closer but carry higher ignition potential
- Modeled as cylindrical, spherical, or disc shapes

#### Ignition Probability

| Parameter | Value | Source |
|---|---|---|
| Firebrands of sufficient temp/size for ignition at 8 m | 6-30% | Mediterranean fuel bed experiments |
| Burning firebrands needed for spot fire >60 m | Only burning (not glowing) firebrands | Field research |
| Fuel moisture as critical factor | Very important for ignition delay | Multiple studies |
| 3-ft ember documented traveling 1/4 mile | Marshall Fire 2021 | USFA field observation |

#### NIST Emberometer System
- Camera-based 3D Particle Tracking Velocimetry (3D-PTV)
- Measures: ember 3D flux (number per area per time), size/shape distributions, combustion state (glowing vs. flaming), motion dynamics
- Being deployed at large-scale controlled burns for field calibration

> **Computable Features**: `predicted_ember_flux_per_m2_per_s`, `fuel_moisture_content_pct`, `wind_speed_at_structure_m_s`, `ember_receptive_surface_area_m2`, `distance_to_wildland_fuel_km`

**Sources**: [NIST Firebrand Exposure Project](https://www.nist.gov/programs-projects/quantifying-firebrand-exposures-wildland-urban-interface-wui-ignition-potential); NIST TN 2296; [Extreme Firebrand Transport by Atmospheric Waves](https://arxiv.org/html/2411.13275)

### 2.5 Ignitibility of Structural Wood Products (NIST TN 2153)

#### Scope
Literature review of ember ignitibility of common structural wood products.

#### Key Findings
- Relationships established between **ember size**, **fuel moisture content**, and **ignition frequency** of common structural components
- Electrical resistance heaters can replicate ember heat transfer conditions for standardized testing
- Smoldering ignition is the primary concern -- embers cause smoldering that transitions to flaming
- Ember accumulation on surfaces creates localized heating zones exceeding single-ember capacity

> **Computable Feature**: `exterior_wood_product_type`, `wood_moisture_content_pct`, `ember_accumulation_zones_count` (based on geometry -- re-entrant corners, gutters, etc.)

**Source**: [NIST TN 2153](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2153.pdf)

---

## 3. Jack Cohen's Home Ignition Zone Theory

### 3.1 Background

Jack D. Cohen, USDA Forest Service research scientist (retired 2016), created the foundational framework for understanding WUI fire as a **structure ignition problem** rather than a wildfire control problem. His work underpins the Firewise program and all modern WUI mitigation strategies.

### 3.2 Core Thesis

> "Local conditions and the characteristics of a home and its immediate surroundings within 100 feet (30 m) principally determine home-structure ignitions."

This reframing is critical: WUI fire destruction is NOT primarily about controlling the wildland fire. It is about the **ignitibility of the home and its immediate surroundings**.

### 3.3 The Three-Zone Model (Home Ignition Zone)

#### Zone 0: Immediate Zone (0-5 ft / 0-1.5 m from structure)

- **Requirement**: Noncombustible area, void of ALL flammable materials
- **Physical basis**: Embers accumulate against structure walls and in re-entrant corners. Even small amounts of combustible material (dead leaves, mulch, firewood) can be ignited by embers and deliver direct flame contact to the structure
- **Critical finding**: Combustibles within 1.5 m of the building were identified in the Camp Fire as a critical factor in home losses
- **Maintenance**: Remove all dead vegetation, relocate firewood, replace combustible mulch with gravel/stone

> **Computable Feature**: `zone_0_combustible_material` (boolean), `zone_0_area_noncombustible_pct`

#### Zone 1: Intermediate Zone (5-30 ft / 1.5-9 m from structure)

- **Requirement**: Careful landscaping with breaks in vegetation continuity, reduced fuel loading
- **Physical basis**: Within 30 ft, radiant heat from burning vegetation or structures can reach ignition thresholds for wood. Vegetation fires within this zone produce flame lengths capable of direct structure contact.
- **Key actions**: Create fuel breaks, space trees/shrubs to prevent canopy continuity, maintain low grass height, remove ladder fuels

> **Computable Feature**: `vegetation_fuel_load_zone_1`, `fuel_continuity_zone_1` (boolean), `tree_canopy_gap_pct_zone_1`

#### Zone 2: Extended Zone (30-100+ ft / 9-30+ m from structure)

- **Requirement**: Reduce density of vegetation to slow fire approach and reduce ember generation
- **Physical basis**: Crown fires within this zone produce intense radiant heat and massive ember showers. Research shows crown fire flames must be within 30 m to ignite wooden exterior via radiant heat alone.
- **Key actions**: Thin trees, reduce brush, create shaded fuel breaks, manage canopy cover to <53%

> **Computable Feature**: `canopy_cover_pct_30_100m`, `vegetation_density_zone_2`, `slope_degrees` (fire behavior intensifies on steep slopes)

### 3.4 Cohen's Radiant Heat Experiments

Cohen used physical-theoretical models and experimental crown fires to quantify the structure-to-flame distance required for wood wall ignition:

| Parameter | Value | Source |
|---|---|---|
| Minimum radiant heat flux for piloted wood ignition | 12.5 kW/m2 | McGuire 1965, confirmed by Cohen |
| Crown fire maximum distance for wooden wall ignition | 30 m (100 ft) via radiant heat alone | Cohen 2004, Canadian J. Forest Research |
| Experimental crown fire measured peak radiant flux | 46 kW/m2 (measured) vs 69 kW/m2 (modeled) | Cohen 2004 |
| Wall sections ignited during experimental crown fires | Did NOT sustain flaming after crown fire burnout | Cohen 2004 -- radiant heat alone may not be sufficient |
| Primary ignition source during WUI fires | Burning embers (up to 60% of WUI ignitions) | Cohen, multiple publications |

#### Key Insight from Cohen's Experiments

The flame radiation model **overestimated** the structure-to-flame distance that would result in wood wall ignition. Wall sections that ignited during experimental crown fires **did not sustain flaming** after crown fire burnout. This means:
- Radiant heat from a passing crown fire alone is often insufficient for sustained ignition
- The REAL threat is **embers** that land on receptive fuels near or on the structure
- Ember-initiated smoldering can transition to flaming HOURS after the fire front passes

> **Computable Features**: `distance_to_wildland_fuel_m`, `estimated_crown_fire_intensity_kW_m`, `radiant_heat_at_structure_kW_m2` (can be computed from distance + flame characteristics using view factor calculations)

**Sources**: Cohen 2004 "Relating flame radiation to home ignition using modeling and experimental crown fires" Canadian J. Forest Research; [Cohen WUI Fire Problem](https://foresthistory.org/wp-content/uploads/2016/12/Cohen_wildland-urban-interface-fire-problem.pdf); Cohen 1995 SIAM model

---

## 4. IBHS Research (Insurance Institute for Business & Home Safety)

### 4.1 Full-Scale WUI Fire Experiments (2011)

IBHS conducted the first-ever full-scale wildfire demonstration at their Research Center, using highly realistic ember storm simulations.

#### Experimental Setup
- Full-scale test building instrumented in large testing chamber
- Burning embers injected into wind stream to reproduce ember storms
- Evaluated building-as-a-whole response to ember exposure

#### Component Failure Sequence (Cascade Model)

The experiments revealed a **cascade failure model** -- building destruction follows a predictable sequence:

**Step 1: Ember Accumulation** --> Embers land in gutters, on roof edges, against walls, in mulch beds, and on debris
**Step 2: Near-Home Combustible Ignition** --> Accumulated embers ignite mulch, leaf litter, or debris near the structure
**Step 3: Vinyl Siding Deformation** --> Direct flame contact from burning ground-level combustibles causes vinyl siding to deform and fall away, exposing underlying sheathing
**Step 4: Gutter/Roof Edge Ignition** --> Burning debris in vinyl/metal gutters ignites wood shake roof near roof edges
**Step 5: Window Screen Failure** --> Flames from ignited debris destroy fiberglass window screens, allowing flames AND embers to enter building interior
**Step 6: Vent Intrusion** --> Embers readily enter through standard gable end vents into attic space
**Step 7: Interior Ignition** --> Embers and flames inside attic/interior ignite insulation, stored combustibles, leading to total structure loss

> **Computable Features**: `siding_material` (vinyl = high risk), `gutter_material_debris_potential`, `window_screen_type` (fiberglass = vulnerable), `vent_type_and_mesh_size`, `roof_edge_detail`, `attic_combustible_load`

**Source**: [IBHS Building Vulnerability to Ember Exposure](https://ibhs.org/wildfire/building-vulnerability-to-ember-exposure/)

### 4.2 Vent Vulnerability Studies (2011, 2013-2014)

#### 2011 Experiments
- Embers **readily entered** through standard gable end vents into the attic

#### 2013-2014 Comprehensive Vent Testing
- Used IBHS's rotating test building to control wind angle precisely
- Tested inlet vents (open-eave, soffited-eave) and outlet vents (gable, ridge, off-ridge)
- Varied wind speeds and directions

#### Key Findings

| Vent Configuration | Ember Entry Risk | Notes |
|---|---|---|
| Gable end vent (standard) | **HIGH** | Embers readily enter |
| Soffited (boxed-in) eave vents | **LOW** | Minimal ember entry |
| Fascia-to-roof sheathing gap | **MODERATE** | Primary ember pathway in soffited construction |
| Vent face perpendicular to wind | **HIGHEST** | Wind drives embers directly into vent opening |
| Vent face parallel to wind | **LOWER** | Reduced direct ember impingement |
| 1/8" mesh screening | **REDUCED** | IBHS/Chapter 7A requirement |
| 1/16" mesh screening | **LOWEST** | Maximum protection, may reduce airflow |

> **Computable Features**: `vent_type` (gable/ridge/soffit/off-ridge), `vent_mesh_size_inches` (1/4, 1/8, 1/16), `vent_orientation_to_prevailing_wind`, `eave_type` (open/soffited), `fascia_gap_present` (boolean)

**Source**: [IBHS Vulnerability of Vents to Wind-Blown Embers](https://ibhs.org/wp-content/uploads/member_docs/Vulnerability-of-Vents-to-Wind-Blown-Embers_IBHS.pdf)

### 4.3 Deck Vulnerability Research

- Decks tested for ember and flame exposure
- Combustible decking materials (wood, composite) represent significant ignition risk
- Embers accumulate between deck boards and between deck and structure
- Noncombustible decking required for IBHS Wildfire Prepared Home "Plus" designation

> **Computable Feature**: `deck_material` (wood/composite/noncombustible), `deck_to_structure_attachment_type`, `under_deck_clearance_and_fuel`

**Source**: [IBHS Vulnerability of Decks to Embers and Flames](https://ibhs.org/wildfire/vulnerability-of-decks-to-embers-and-flames/)

### 4.4 IBHS Wildfire Prepared Home Standard

The program (established 2022) provides two designation levels representing computable hardening standards:

#### Base Level (Protection from wind-driven embers)
- 0-5 ft noncombustible zone around structure
- 30 ft of maintained defensible space
- Flame- and ember-resistant vents (1/8" mesh minimum)
- Class A roof covering

#### Plus Level (Additional protection from direct flame and radiant heat)
- All Base requirements
- Noncombustible decking
- Upgraded windows (tempered glass)
- Upgraded siding (ignition-resistant)
- Enhanced defensible space (up to 100 ft)

> **Computable Feature**: `ibhs_base_compliant` (boolean), `ibhs_plus_compliant` (boolean) -- can be derived from component features

**Sources**: [IBHS Wildfire Prepared Home](https://wildfireprepared.org/wildfire-prepared-home-overview/); [IBHS Updated Standard](https://ibhs.org/ibhs-news-releases/ibhs-releases-updated-wildfire-prepared-home-standard/)

---

## 5. Post-Fire Damage Assessment (DINS)

### 5.1 Overview

CAL FIRE's **Damage Inspection Program (DINS)** is the primary database of structures damaged and destroyed by wildland fire in California since 2013. It is the richest publicly available ground-truth dataset for WUI structure loss.

### 5.2 Assessment Protocol

- **Scope**: All structures inside or within 100 m of the fire perimeter
- **Method**: Field inspectors conduct systematic visual inspections using ESRI Collector/Field Maps app
- **Timing**: During or immediately after fire incident
- **Limitation**: Not all structures may be identified due to fire damage and access constraints

### 5.3 Damage Classification

| Category | Damage Percentage | Description |
|---|---|---|
| No Damage | 0% | Structure intact, no fire effects |
| Affected | 1-10% | Minor cosmetic effects, smoke damage |
| Minor Damage | 10-25% | Some component damage, structure habitable |
| Major Damage | 25-50% | Significant structural damage |
| Destroyed | 50-100% | Structure uninhabitable or gone |

### 5.4 Data Fields Collected

#### Address and Location
- Street number, street name, street type (field-determined by inspector)
- Parcel address and APN (added via spatial join post-collection)
- GPS coordinates

#### Structure Attributes
- **Structure type** (residential, commercial, etc.)
- **Construction features** (as determinable even from destroyed structures)
- **Category** (based on ICS 209 reporting requirements)

#### Defensible Space
- Some defensible space attributes recorded
- Determined "as best as possible even when the structure is completely destroyed"
- Fields may be null when conditions prevent determination

### 5.5 Data Access

Available in multiple formats through the California Open Data Portal:
- ArcGIS Hub, GeoService REST API
- CSV, Shapefile, GeoJSON, KML
- File Geodatabase, Excel, GeoPackage, SQLite Geodatabase

**URL**: [CAL FIRE DINS Data](https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data)

### 5.6 Companion Dataset: DINS Template Schema

CAL FIRE also publishes a **Wildfire Damage Inspection Template (GDB)** that defines the full schema used for data collection. This provides the complete field definitions, including additional construction detail fields.

**URL**: [CAL FIRE DINS Template](https://catalog.data.gov/dataset/cal-fire-wildfire-damage-inspection-template-gdb-e6bad)

> **Computable Features from DINS**: `damage_level` (target variable for models), `structure_type`, `construction_features`, `defensible_space_attributes`, `location_relative_to_fire_perimeter`

**Sources**: [CAL FIRE DINS Data](https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data); [DINS Course Plan](https://osfm.fire.ca.gov/media/2693/dins-courseplan.pdf)

---

## 6. Quantified Ignition Thresholds Reference Table

### 6.1 Radiant Heat Flux Thresholds

| Material / Component | Piloted Ignition (kW/m2) | Auto-Ignition (kW/m2) | Exposure Duration | Source |
|---|---|---|---|---|
| Wood (general) | 12.5 | 25-46 | Minutes at threshold | McGuire 1965; multiple reviews |
| Wood siding | ~12.5 | ~25-33 | Varies by thickness | Cohen experiments; literature review |
| Vinyl siding | Melts/deforms at lower flux | N/A (melts, doesn't ignite cleanly) | Seconds | IBHS experiments |
| Tempered glass failure | N/A | ~40 (thermal shock) | Minutes | Chapter 7A testing |
| Single-pane window cracking | N/A | ~20 | Minutes | Fire research literature |

### 6.2 Distance-Based Ignition Thresholds

| Source | Distance | Mechanism | Outcome |
|---|---|---|---|
| Crown fire | <30 m (100 ft) | Radiant heat | Possible wood wall ignition (Cohen 2004) |
| Burning structure | <2.4 m (8 ft) | Flame contact + radiant + convective | Near-certain ignition of adjacent structure |
| Burning structure | <7.6 m (25 ft) | Radiant heat + embers | High probability of ignition |
| Burning structure (embers) | 60-90 m (200-300 ft) | Ember transport | Ignition of receptive fuels observed |
| Wildland fire (embers) | Up to 6.3 km (3.9 mi) | Long-range spotting | Camp Fire documented |
| Burning fence at 0 m from wall | Seconds | Direct flame | Near-certain ignition |
| Burning fence + mulch | Minutes | Flame + embers | "In nearly every test" -- target ignited |

### 6.3 Wind Speed Effects

| Wind Speed | Effect | Source |
|---|---|---|
| 6 m/s (13 mph) | Moderate ember transport, fence fire spread | NIST TN 2228 |
| 14 m/s (31 mph) | Aggressive ember transport, rapid fence fire | NIST TN 2228 |
| 22 m/s (50 mph) | Long-range spotting, rapid community destruction | NIST TN 2135 (Camp Fire) |

### 6.4 Ember Properties

| Parameter | Range | Significance |
|---|---|---|
| Ember size for long-range transport | ~1 mm radius | Low individual ignition energy, but high deposition density |
| Ember size for high ignition potential | ~5 mm radius | Higher ignition energy, shorter transport range |
| Smoldering duration before flaming | Hours | Delayed ignition long after fire front passes |
| Ember temperature (glowing) | 500-900 degC | Sufficient for smoldering ignition of wood |
| Documented ember size (Marshall Fire) | ~1 m (3 ft) across | Traveled 0.25 miles |

---

## 7. Computable Features for Prediction Models

### 7.1 Structure-Level Features

| Feature | Data Source | Type | Importance |
|---|---|---|---|
| `roof_material_class` | Building permits, aerial imagery, assessor data | Categorical (A/B/C/unrated) | **High** -- wooden roof = 539% increased destruction odds |
| `roof_material_combustibility` | Derived from roof_material_class | Binary | **High** |
| `year_built` | Assessor data | Integer | **High** -- proxy for code era |
| `code_era` | Derived from year_built | Categorical | **High** -- pre-1972, 1972-1997, 1997-2008, post-2008 |
| `chapter_7a_compliant` | Building permits | Binary | **Moderate** -- 56% of compliant homes still destroyed |
| `siding_material` | Building permits, imagery | Categorical | **Moderate** -- vinyl = high risk |
| `vent_type` | Inspection data | Categorical | **Moderate** |
| `vent_mesh_size` | Inspection data | Continuous (inches) | **Moderate** |
| `eave_type` | Inspection data, imagery | Categorical (open/soffited) | **Moderate** |
| `window_glazing_type` | Building permits | Categorical | **Moderate** |
| `deck_material` | Permits, imagery | Categorical | **Moderate** |
| `attached_combustible_area_m2` | Imagery analysis | Continuous | **High** |

### 7.2 Parcel-Level Features

| Feature | Data Source | Type | Importance |
|---|---|---|---|
| `combustible_material_within_1.5m` | Imagery, LiDAR | Binary/Area | **Very High** -- Zone 0 compliance |
| `fence_material_type` | Imagery | Categorical | **High** -- wood fences = fire highways |
| `fence_to_structure_distance_m` | GIS/imagery | Continuous | **High** |
| `mulch_type_at_structure_base` | Imagery | Categorical | **Moderate** |
| `vegetation_fuel_load_zone_1` | LiDAR, NDVI | Continuous | **High** |
| `fuel_continuity_zone_1` | LiDAR, imagery | Binary | **High** |
| `defensible_space_compliant` | Inspection/imagery | Binary | **High** |

### 7.3 Neighborhood/Community-Level Features

| Feature | Data Source | Type | Importance |
|---|---|---|---|
| `distance_to_nearest_structure_m` | GIS/building footprints | Continuous | **Very High** -- strongest single predictor |
| `structures_within_100m` | GIS | Count | **Very High** -- most important landscape factor |
| `structures_within_18m` | GIS | Count | **Very High** |
| `housing_density_per_hectare` | Census/GIS | Continuous | **Very High** |
| `avg_structure_separation_distance_m` | GIS | Continuous | **Very High** |
| `canopy_cover_pct_30_100m` | LiDAR, satellite | Continuous | **High** -- <53% = significantly better survival |
| `slope_degrees` | DEM | Continuous | **High** -- fire behavior intensifies upslope |
| `aspect` | DEM | Categorical | **Moderate** -- south-facing = drier fuels |

### 7.4 Fire Event Features

| Feature | Data Source | Type | Importance |
|---|---|---|---|
| `max_wind_speed_m_s` | Weather stations | Continuous | **Very High** |
| `wind_direction_relative_to_structure` | Weather/GIS | Angular | **High** |
| `fuel_moisture_content_pct` | NFDRS, weather | Continuous | **Very High** |
| `fire_weather_index` | Calculated | Continuous | **Very High** |
| `distance_to_fire_origin_km` | GIS | Continuous | **Moderate** |
| `time_since_fire_arrival_hours` | Fire progression model | Continuous | **Moderate** |

### 7.5 Feature Importance Hierarchy (Based on All Research)

Based on the cumulative evidence from NIST, IBHS, USFS, and post-fire statistical analyses, the features ranked by predictive importance for structure survival are:

1. **Distance to nearest destroyed structure** (strongest single predictor -- Camp Fire analysis)
2. **Number of destroyed structures within 100 m** (most important landscape factor)
3. **Housing density** (community-level fire spread potential)
4. **Wind speed during event** (drives ember transport and fire spread rate)
5. **Combustible materials within 0-1.5 m** (Zone 0 -- ember ignition pathway)
6. **Roof material combustibility** (539% increased destruction odds with wood roof)
7. **Building age / code era** (proxy for multiple hardening features)
8. **Canopy cover within 30-100 m** (<53% threshold)
9. **Attached combustibles** (fences, decks connecting to structure)
10. **Vent type and mesh size** (ember intrusion pathway)
11. **Slope** (fire behavior modifier)
12. **Fuel moisture content** (governs ignitibility of all receptive fuels)

---

## 8. Key NIST Technical Note Index

| TN Number | Year | Title | Key Content |
|---|---|---|---|
| TN 1748 | 2012 | Framework for Addressing the National WUI Fire Problem -- WUI Hazard Scale | Ember (E1-E4) and fire exposure zone classification |
| TN 2105 | 2020 | Camp Fire Preliminary Reconnaissance | Initial field observations, damage overview |
| TN 2128 | 2020 | Preliminary Data Collected from Camp Fire Reconnaissance | Parcel-level data, fire behavior data |
| TN 2135 | 2021 | Camp Fire -- Fire Progression Timeline | 2200+ observations, detailed timeline |
| TN 2135sup | 2021 | Camp Fire Supplement -- Community WUI Fire Hazard Evaluation Framework | Hazard framework, fire spread pathway classification |
| TN 2153 | 2021 | Ignitibility of Structural Wood Products Exposed to Embers | Literature review of ember-wood ignition |
| TN 2199 | 2022 | NOSSE Preliminary Test Plan | Structure separation experiment design |
| TN 2205 | 2022 | WUI Structure/Parcel/Community Fire Hazard Mitigation Methodology | HMM -- 16-month NIST/IBHS/CAL FIRE collaboration |
| TN 2228 | 2022 | Wind-Driven Fire Spread from Fences and Mulch | 187 experiments, fence/mulch fire hazards |
| TN 2235 | 2022 | Structure Separation Experiments -- Shed Burns without Wind | Indoor baseline heat exposure |
| TN 2253 | 2023 | NOSSE with Wind | Outdoor shed burns, SSD measurements |
| TN 2252 | 2023 | Camp Fire NETTRA | Notification, evacuation, traffic analysis |
| TN 2288 | 2024 | Eave and Vent Experiments (EaVE) | Vent failure modes, ember intrusion |
| TN 2296 | 2024 | NIST WUI Fire Data Collection Framework | Case study methodology, Emberometer |

---

## 9. California Building Code Chapter 7A Requirements (Computable Compliance Features)

Applicable to new construction in Fire Hazard Severity Zones since 2008:

| Component | Requirement | Test Standard | Computable Feature |
|---|---|---|---|
| Roof covering | Class A rating | ASTM E108 / UL790 | `roof_class_A` (boolean) |
| Roof with airspace | 72 lb cap sheet over deck | ASTM D3909 | `roof_underlayment_compliant` (boolean) |
| Exterior walls | Noncombustible, ignition-resistant, or tested | SFM 12-7A-1 | `wall_material_ignition_resistant` (boolean) |
| Windows/Glazing | Insulating glass, at least one tempered pane | Multiple | `window_tempered_glass` (boolean) |
| Vents | WUI Flame and Ember Resistant | ASTM E2886 | `vent_wui_rated` (boolean) |
| Vent temperature limit | Max 350 degC (662 degF) unexposed side | ASTM E2886 | N/A (certification-based) |
| Vent ember intrusion | No flaming ignition of cotton material | ASTM E2886 | N/A (certification-based) |
| Decking | Ignition-resistant or noncombustible | SFM testing | `deck_ignition_resistant` (boolean) |

**Source**: [California Building Code Chapter 7A](https://up.codes/viewer/california/ca-building-code-2022/chapter/7A/sfm-materials-and-construction-methods-for-exterior-wildfire-exposure)

---

## 10. NIST WUI Hazard Scale (TN 1748) -- Exposure Zone Classification

The first-ever system linking wildfire risk assessment to building codes:

### Ember Exposure Zones

| Zone | Level | Description |
|---|---|---|
| E1 | No/minimal | No likely ember exposure |
| E2 | Low | Some ember exposure expected |
| E3 | Moderate | Moderate ember shower likely |
| E4 | High | Intense ember storm expected |

### Fire Exposure Zones
Based on wildland fuel characteristics, topography, and weather conditions.

### Application to Models
The WUI Hazard Scale provides a **spatial exposure classification** that can be pre-computed for any location and used as a categorical feature in prediction models.

> **Computable Feature**: `wui_hazard_scale_ember_zone` (E1-E4), `wui_hazard_scale_fire_zone`

**Source**: [NIST TN 1748](https://nvlpubs.nist.gov/nistpubs/technicalnotes/nist.tn.1748.pdf)

---

## 11. Summary: The Physics of Building Destruction in WUI Fires

### The Destruction Pathway (Synthesized from All Research)

1. **Wildland fire generates embers** -- Vegetation and structural fuels produce millions of burning particles lofted by convective updrafts
2. **Wind transports embers into community** -- Up to 6.3 km ahead of the fire front; smaller embers travel farther, larger ones carry more energy
3. **Embers accumulate on/near structures** -- In gutters, on roofs, against walls, in mulch, on debris, in re-entrant corners
4. **Near-structure combustibles ignite** -- Mulch, dead vegetation, fences, woodpiles within 0-5 ft ignite from ember smoldering
5. **Flames impinge on structure** -- Ground-level fires from combustibles produce flames that contact walls, melt siding, break windows
6. **Ember intrusion through openings** -- Vents (especially gable end), gaps (fascia-to-sheathing), broken windows allow embers into attic/interior
7. **Interior/attic ignition** -- Embers ignite insulation, stored materials; structure burns from inside out
8. **Burning structure becomes mega-ember-source** -- A single burning home generates far more heat and embers than wildland fuels
9. **Structure-to-structure cascade** -- Radiant heat (<8 ft: direct flame; <25 ft: radiant; <300 ft: embers) ignites neighbors
10. **Community conflagration** -- Dense housing enables self-sustaining urban fire spread independent of wildland fuels

### The Three Laws of WUI Structure Survival

Based on all evidence reviewed:

**Law 1: Ember Defense is Primary** -- Up to 90% of WUI structure ignitions begin with embers. Defending against embers (Zone 0 maintenance, hardened vents, noncombustible roofing) provides the highest marginal return on mitigation investment.

**Law 2: Your Neighbors Matter More Than Your Trees** -- The strongest predictor of structure survival is not vegetation characteristics but proximity to other burning structures. Community-level hardening outweighs individual property hardening.

**Law 3: No Single Feature Saves a Home** -- A home is "only as strong as its weakest link." Structure hardening without parcel hardening does not work. The most effective strategy addresses Zone 0 combustibles + hardened vents/roof + adequate structure separation simultaneously.

---

## References

### NIST Technical Notes
- [NIST TN 2105 - Camp Fire Preliminary Reconnaissance](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2105.pdf)
- [NIST TN 2128 - Preliminary Data from Camp Fire](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2128.pdf)
- [NIST TN 2135 - Camp Fire Timeline](https://www.nist.gov/publications/case-study-camp-fire-fire-progression-timeline)
- [NIST TN 2135sup - Camp Fire Supplement](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2135sup.pdf)
- [NIST TN 1748 - WUI Hazard Scale Framework](https://nvlpubs.nist.gov/nistpubs/technicalnotes/nist.tn.1748.pdf)
- [NIST TN 2153 - Ignitibility of Structural Wood](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2153.pdf)
- [NIST TN 2205 - Hazard Mitigation Methodology](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2205.pdf)
- [NIST TN 2228 - Fence and Mulch Experiments](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2228-upd1.pdf)
- [NIST TN 2253 - NOSSE with Wind](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2253.pdf)
- [NIST TN 2288 - Eave and Vent Experiments](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2288.pdf)
- [NIST TN 2296 - WUI Fire Data Collection Framework](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=958136)

### NIST Web Resources
- [NIST WUI Fire Group](https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305)
- [NIST Hazard Mitigation Methodology](https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305/hazard-mitigation-methodology)
- [NIST How Fire Spreads in WUI](https://www.nist.gov/el/fire-research-division-73300/wildland-urban-interface-fire-73305/hazard-mitigation-methodology-6)
- [NIST Structure Separation Experiments](https://www.nist.gov/programs-projects/wildland-urban-interface-wui-fire-data-collection-parcel-vulnerabilities/structure)
- [NIST Firebrand Exposure Characterization](https://www.nist.gov/programs-projects/quantifying-firebrand-exposures-wildland-urban-interface-wui-ignition-potential)

### IBHS Resources
- [IBHS Building Vulnerability to Ember Exposure](https://ibhs.org/wildfire/building-vulnerability-to-ember-exposure/)
- [IBHS Vulnerability of Vents to Wind-Blown Embers](https://ibhs.org/wp-content/uploads/member_docs/Vulnerability-of-Vents-to-Wind-Blown-Embers_IBHS.pdf)
- [IBHS Wildfire Prepared Home](https://wildfireprepared.org/wildfire-prepared-home-overview/)
- [IBHS Transforming Wildfire Science](https://ibhs.org/10-year-anniversary/transforming-wildfire-science/)

### Jack Cohen / USFS
- Cohen 2004 "Relating flame radiation to home ignition using modeling and experimental crown fires" Canadian J. Forest Research ([link](https://cdnsciencepub.com/doi/10.1139/x04-049))
- [Cohen "The Wildland-Urban Interface Fire Problem"](https://foresthistory.org/wp-content/uploads/2016/12/Cohen_wildland-urban-interface-fire-problem.pdf)
- [USFS - Reducing the Wildfire Threat to Homes](https://www.fs.usda.gov/psw/publications/documents/psw_gtr173/psw_gtr173_04_cohen.pdf)

### Damage Assessment
- [CAL FIRE DINS Data](https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data)
- [CAL FIRE DINS Template Schema](https://catalog.data.gov/dataset/cal-fire-wildfire-damage-inspection-template-gdb-e6bad)
- [DINS Course Plan](https://osfm.fire.ca.gov/media/2693/dins-courseplan.pdf)

### Building Codes
- [California Building Code Chapter 7A](https://up.codes/viewer/california/ca-building-code-2022/chapter/7A/sfm-materials-and-construction-methods-for-exterior-wildfire-exposure)

### Additional Research
- [USFA Protecting Structures from Wildfire](https://www.usfa.fema.gov/blog/protecting-structures-from-wildfire-embers-and-fire-exposures/)
- [Camp Fire Structure Survival Analysis](https://wildfiretoday.com/characteristics-of-structures-that-burned-in-the-2018-camp-fire/)
- [Structure Losses in the Camp Fire](https://the-lookout.org/2021/11/21/structure-losses-in-the-camp-fire/)
- [Extreme Firebrand Transport by Atmospheric Waves](https://arxiv.org/html/2411.13275)
- [First Street Foundation Fire Factor Methodology](https://help.firststreet.org/hc/en-us/articles/6072394389911-The-methodology-behind-Fire-Factor)
- [ZestyAI Z-FIRE Wildfire Risk Model](https://zesty.ai/products/wildfire)

---

## Related Documents

- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — Peer-reviewed features (ember defense, structure separation, roof material) grounded in the NIST physics documented here
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] — Broader fire science context (Rothermel, fire triangle, topography) that complements NIST's structure-focused research
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent architecture design that translates these NIST findings into computable tools and features
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Data source inventory including NIST TN 2135 as a Tier 1 source for Camp Fire validation
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — How competitors use (or ignore) NIST-level physics in their damage prediction approaches
- [[FOUNDATION_MODELS_EO_RESEARCH]] — ML models for damage assessment that could be validated against NIST ground truth data
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE's SAR-based approach contrasted with NIST's forensic-level building damage mechanisms
