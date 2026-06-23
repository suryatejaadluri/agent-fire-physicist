# Building Damage Decision Tree: Scientifically-Grounded Research Synthesis

> **Purpose:** Provide a peer-reviewed, citation-backed decision tree for predicting whether a specific building burns or survives in a WUI wildfire. Designed to drive the tool architecture for an AI agent that reasons about building damage at the individual structure level.
>
> **Last Updated:** 2026-04-09
> **Coverage:** NIST technical notes, IBHS experiments, CAL FIRE DINS analyses, Nature Communications, Fire Technology, Fire Ecology, PNAS, and related peer-reviewed literature (2012-2025)

---

## Table of Contents

1. [The Decision Tree](#1-the-decision-tree)
2. [Branch 1 EXPOSURE -- How Fire and Embers Reach a Building](#2-branch-1-exposure)
3. [Branch 2 RESISTANCE -- What Makes a Building Resist Ignition](#3-branch-2-resistance)
4. [Branch 3 CASCADE -- Structure-to-Structure Fire Spread](#4-branch-3-cascade)
5. [Factor Importance Ranking](#5-factor-importance-ranking)
6. [Data Requirements by Factor](#6-data-requirements-by-factor)
7. [Key Statistics Reference Table](#7-key-statistics-reference-table)
8. [Surprising Findings](#8-surprising-findings)
9. [Data Resolution Requirements](#9-data-resolution-requirements)
10. [References](#10-references)

---

## 1. The Decision Tree

The scientific literature converges on a three-branch decision framework for building-level wildfire damage prediction. Each branch is necessary; none is sufficient alone. A building burns when it fails on ANY branch given sufficient fire exposure.

```
WILL THIS BUILDING BURN?
│
├── BRANCH 1: EXPOSURE — Does fire/ember energy reach this building?
│   │
│   ├── Is the building inside the fire perimeter?
│   │   ├── NO → Very low risk (but ember spotting can reach 6+ km ahead)
│   │   └── YES → Continue ↓
│   │
│   ├── What is the fire exposure intensity?
│   │   ├── FLAME LENGTH at building location
│   │   │   ├── >4m flames → Extreme (>35 kW/m² radiant heat, direct ignition likely)
│   │   │   ├── 1-4m flames → High (12-35 kW/m², piloted ignition possible)
│   │   │   └── <1m flames → Moderate (ember-driven, not flame-driven)
│   │   │
│   │   ├── EMBER DEPOSITION intensity
│   │   │   ├── Heavy (wind-driven fire, upwind fuel >1km, wind >10 m/s)
│   │   │   ├── Moderate (some upwind fuel, moderate wind)
│   │   │   └── Light (downwind of low-intensity fire, calm wind)
│   │   │
│   │   └── WIND SPEED during exposure
│   │       ├── >15 m/s (>34 mph) → Weather-dominated; defenses overwhelmed
│   │       ├── 6-15 m/s (13-34 mph) → Significant ember transport
│   │       └── <6 m/s (<13 mph) → Local factors dominate
│   │
│   ├── Terrain amplification?
│   │   ├── Slope >25° uphill from fire → 4-10x spread rate increase
│   │   ├── Slope 10-25° → Moderate acceleration
│   │   ├── South/SW aspect → Drier fuels, higher fire intensity
│   │   └── Canyon/chimney terrain → Wind channeling, extreme behavior
│   │
│   └── Time since fire arrival?
│       ├── Embers arrive BEFORE fire front (Camp Fire: 6.3 km spotting)
│       ├── Fire front passage: 1-30 minutes of direct exposure
│       └── Post-frontal: smoldering embers for hours
│
├── BRANCH 2: RESISTANCE — Can this building resist the exposure?
│   │
│   ├── EMBER ENTRY POINTS (90% of WUI ignitions start with embers)
│   │   ├── Vent screens present and <1/8"? [Syphard 2019: top 3 feature]
│   │   │   ├── NO → HIGH RISK (direct ember entry to attic/crawlspace)
│   │   │   └── YES → Reduced risk
│   │   │
│   │   ├── Eaves enclosed (boxed/soffited)? [Syphard 2019: top 3 feature]
│   │   │   ├── NO (open eaves) → HIGH RISK (ember trap between rafters)
│   │   │   └── YES → 75% greater survival rate [Mockrin 2023]
│   │   │
│   │   ├── Windows multi-pane? [Syphard 2019: top 3 feature]
│   │   │   ├── Single pane → Fails at 9-11 kW/m² in <90 seconds
│   │   │   ├── Dual pane → Fails at 21 kW/m² average
│   │   │   └── Dual pane tempered → Survives 29+ kW/m², up to 43 kW/m²
│   │   │
│   │   └── Gutters/roof debris clear?
│   │       ├── NO → Ember accumulation zone, ignition pathway
│   │       └── YES → Reduced ignition risk
│   │
│   ├── EXTERIOR ENVELOPE (radiant heat + flame resistance)
│   │   ├── Roof material? [In EVERY published model; Rao 2025: rank #6]
│   │   │   ├── Wood shake → 539% increased destruction odds [Camp Fire]
│   │   │   ├── Asphalt shingle (Class A) → Moderate protection
│   │   │   └── Metal/tile/concrete → ~3x more likely to survive [UC ANR]
│   │   │
│   │   ├── Exterior siding? [Rao 2025: rank #2 by SHAP]
│   │   │   ├── Vinyl → Melts, exposes framing rapidly
│   │   │   ├── Wood (T1-11) → Ignites at 4.3m separation [FSRI 2025]
│   │   │   ├── Fiber cement → Ignites only at 1.8m separation [FSRI 2025]
│   │   │   └── Stucco/masonry → Noncombustible, highest resistance
│   │   │
│   │   └── Deck/porch material?
│   │       ├── Combustible wood → Highest correlation w/ damage [Godinho 2022]
│   │       └── Noncombustible → Significantly reduced risk
│   │
│   ├── BUILDING CODE ERA [Rao 2025: rank #3, SHAP -0.058]
│   │   ├── Pre-1997 → 11.5% survival rate [Knapp 2021, Camp Fire]
│   │   ├── 1997-2007 → ~38.5% survival rate [Knapp 2021]
│   │   └── Post-2008 (Chapter 7A) → ~44% survival, >3x vs pre-1997
│   │
│   └── DEFENSIBLE SPACE
│       ├── Zone 0 (0-5 ft): Noncombustible?
│       │   ├── High vegetation → 78% destroyed [IBHS/Zesty 2021, n=71,000]
│       │   └── Cleared → ~39% destroyed (nearly 2x survival improvement)
│       │
│       ├── Zone 1 (5-30 ft): Managed?
│       │   └── Optimal range 5-22m; beyond 30m = no additional benefit
│       │       [Syphard 2014]
│       │
│       └── Zone 2 (30-100 ft): Reduced fuels?
│           └── Canopy <53% in 30-100m → 48% survival [Knapp 2021]
│
└── BRANCH 3: CASCADE — Will neighboring structures ignite this one?
    │
    ├── STRUCTURE SEPARATION DISTANCE [Rao 2025: rank #1, SHAP +0.090]
    │   ├── <2.4m (8 ft) → EXTREME: direct flame + radiant + convective
    │   ├── 2.4-4.6m (8-15 ft) → VERY HIGH: radiant dominant
    │   │   (10 ft → 15 ft = 3x reduction in heat flux [NIST NOSSE])
    │   ├── 4.6-7.6m (15-25 ft) → HIGH: decaying radiant + moderate embers
    │   ├── 7.6-18m (25-60 ft) → MODERATE: ember-dominant exposure
    │   │   (<18m from burning structure = survival probability 0.058)
    │   │   (>18m = survival probability 0.354 [Knapp 2021])
    │   ├── 18-90m (60-300 ft) → LOW-MOD: sparse embers from structures
    │   └── >90m (>300 ft) → LOW: negligible structure-source exposure
    │
    ├── HOUSING DENSITY [Syphard 2012: 31-37% deviance explained]
    │   ├── HIGH density → One ignition → cascading conflagration
    │   │   "Community-wide participation necessary" [NIST]
    │   ├── MEDIUM density → Limited cascade potential
    │   │   "Greatest impact from structure hardening" [NIST]
    │   └── LOW density → Low conflagration risk
    │       "Individual mitigation most effective" [NIST]
    │
    ├── NEIGHBOR CONSTRUCTION QUALITY
    │   ├── Neighbors are fire-hardened → Cascade stops
    │   │   "A single fire-hardened home acts as a firebreak" [NIST]
    │   └── Neighbors are combustible → Cascade propagates
    │       (burning structure = massive ember + radiant heat source)
    │
    └── POSITION IN COMMUNITY
        ├── Edge of development → Direct wildland exposure + cascade
        │   [24-31% deviance explained, Syphard 2012]
        └── Interior → Cascade-only risk (shielded from wildland)
```

### Decision Tree Logic for an AI Agent

The agent should evaluate each branch sequentially and combine scores:

```
DAMAGE_PROBABILITY = f(EXPOSURE_SCORE, RESISTANCE_SCORE, CASCADE_SCORE)

Where:
  EXPOSURE_SCORE = f(distance_to_fire_edge, flame_length, ember_flux,
                     wind_speed, slope, aspect)

  RESISTANCE_SCORE = f(year_built, roof_material, siding_material,
                       eave_type, vent_screens, window_panes,
                       deck_material, zone_0_clearance, zone_1_clearance)

  CASCADE_SCORE = f(structure_separation_distance, housing_density,
                    neighbor_vulnerability, position_in_cluster)

Combined using the empirical finding that:
  - Hardening alone (without defensible space): 25% survival [Rao 2025]
  - Hardening + Zone 0: 40% survival [Rao 2025]
  - Hardening + Zones 0-1: 48% survival [Rao 2025]
  - Full mitigation: hypothetical 52% loss reduction [Rao 2025]
```

---

## 2. Branch 1: EXPOSURE -- How Fire and Embers Reach a Building

### 2.1 Ember Transport Mechanics

Embers (firebrands) cause an estimated **90% of WUI structure ignitions** (IBHS, USFS, NIST). Not direct flame contact, not radiant heat -- embers.

**Transport distances documented:**

| Distance | Source | Context |
|----------|--------|---------|
| Up to 17 km | Extreme cases | Maximum documented ember travel |
| 6.3 km (3.9 mi) | NIST TN 2135 | Camp Fire long-range spotting into Paradise |
| ~2 km average | Multiple studies | Typical maximum for burning embers |
| 60-90 m (200-300 ft) | NIST field observations | Structure-to-structure ember transport |
| 0.4 km (1/4 mile) | USFA, Marshall Fire 2021 | 3-ft ember documented traveling this distance |

**Albini (1979, 1983) spotting model** -- the foundational ember transport model still used in FARSITE and BEHAVEPLUS:
- Models firebrands lofted by convective plume, then following slant trajectory determined by fall velocity and environmental wind
- Maximum spotting distance determined by ember burnout time
- Wind speed is critical: selecting high wind estimates minimizes underprediction of spotting distance
- Spotting distance increases nonlinearly with wind speed (Albini 1983, "Potential Spotting Distance from Wind-Driven Surface Fires", USDA Forest Service Research Paper INT-RP-309)

**Recent advances -- atmospheric wave transport (2024):**
- UC Irvine research discovered embers can ride atmospheric waves in "surf-like" motion that delays landing
- Current models underestimate large firebrand lofting potential due to simplified plume assumptions
- This explains observed spotting at distances exceeding classical model predictions

**What determines ember density at a location:**

| Factor | Effect | Source |
|--------|--------|--------|
| Fuel type upwind | Conifers generate 3-4% of dry mass as firebrands (lodgepole pine, Douglas fir). Grass produces fewer but lighter embers | Laboratory quantification studies |
| Wind speed | Firebrand yield increases with wind speed for all vegetation types. At 3 m/s wind, Noble-fir mass loss rate doubled vs. no-wind combustion | Manzello et al., NIST |
| Fire intensity | Higher intensity = taller convective column = more lofting. 78.85% of firebrands lofted from "tower" updraft zones | NIST TN 2296 |
| Fuel moisture | Firebrand yield negatively correlated with fuel moisture content | Laboratory experiments |
| Distance from fire | Ember flux decreases with distance but ACCUMULATION over time can compensate -- embers arrive for hours | NIST field observations |

**Manzello's ember ignition experiments (NIST):**
- NIST Firebrand Generator ("Dragon's LAIR") -- only facility capable of simulating continuous wind-driven firebrand showers at bench scale
- **Accumulation, not single embers, is the real ignition mechanism.** Single firebrands rarely ignite substrates; accumulated piles of firebrands ignite even wet mulch (83% moisture content) under 8 m/s wind
- Embers accumulate in gutters, roof valleys, vent openings, deck crevices, re-entrant corners, and against walls
- Full-scale experiments showed embers readily enter through standard gable end vents into attic space

### 2.2 Role of Slope in Fire Spread and Ember Lofting

**Rothermel (1972) slope correction:**
- Slope effect is additive to wind effect in the Rothermel fire spread model
- Based on laboratory experiments at 14.0, 26.6, and 36.9 degrees
- Incorporated directly in BEHAVEPLUS operational fire behavior prediction system

**Nonlinear slope-spread relationship (empirical):**

| Slope Range | Effect on Spread Rate | Source |
|-------------|----------------------|--------|
| 0-10 degrees | No significant increase | Field/lab experiments |
| 10-25 degrees | Slight to moderate increase | Dupuy & Marilleau 2003 |
| 25-31 degrees | **Dramatic acceleration** (4-10x) | Dupuy & Marilleau 2003 |
| >31 degrees | Potential for eruptive fire behavior | Sullivan & WFDS modeling |

**Physical mechanism:** Flames on steep slopes lean closer to unburned fuel uphill, preheating it via convective and radiant heat transfer. This creates a positive feedback loop -- the steeper the slope, the more the fire preheats ahead of itself. At ~30 degrees, the flame angle nearly parallels the slope surface, creating maximum fuel preheating.

**Terrain features that amplify exposure:**
- **Canyons and chimneys:** Funnel wind, accelerate fire spread, trap heat and embers
- **Saddles and cols:** Natural wind acceleration points
- **Ridgetops:** Buildings on ridges face ascending fire from both sides
- **South/SW aspects (Northern Hemisphere):** Receive more solar radiation, drier fuels, higher fire susceptibility. Worst-placed houses (unfavorable westerly aspect + other risk factors) were **10x more likely to be impacted** (Price et al. 2021, Australia)

### 2.3 Fire Progression Speed by Fuel Type

| Fuel Type | Typical Spread Rate (moderate wind) | Flame Length | Ember Generation | Source |
|-----------|-------------------------------------|-------------|-----------------|--------|
| Short grass (GR1-GR4) | 2-6 km/h | 0.3-1.5 m | Low-moderate | Scott & Burgan 2005 |
| Tall grass (GR7-GR9) | 6-15 km/h | 1-3 m | Moderate | Scott & Burgan 2005 |
| Brush/chaparral (SH5-SH9) | 1-4 km/h | 2-8 m | High | Scott & Burgan 2005 |
| Timber understory (TU1-TU5) | 0.5-2 km/h | 1-4 m | High (bark embers) | Scott & Burgan 2005 |
| Crown fire | 3-8+ km/h | 10-30+ m | Extreme | Multiple sources |
| Grass-shrub mix | Rapid spread + high intensity | 1-4 m | High | Syphard 2012 |

**Counterintuitive finding:** Herbaceous (grass) fuels showed **equal or greater property loss** than woody types despite lower fuel volumes (Syphard et al. 2012). Grass fires spread rapidly into communities before suppression can respond, while crown fires are slower but generate more intense exposure.

### 2.4 Role of Wind Shifts During Fire Events

Wind shifts are a primary cause of firefighter fatalities and unpredicted structure losses.

**Santa Ana winds (Southern California):**
- Hot, dry katabatic winds flowing from high desert through mountain passes
- Sustained speeds 40-100+ km/h with stronger gusts
- Air warms ~10 degrees C per km of elevation descent (adiabatic heating)
- Humidity drops below 10%
- Drive the most destructive Southern California wildfires (2017 Thomas, 2025 Palisades)

**Diablo winds (Northern California):**
- Same mechanism as Santa Ana but in Bay Area/NorCal
- Drove the 2017 Tubbs Fire, 2019 Kincade Fire
- Create critical fire weather: low humidity + high wind + warm temperature

**Wind shift impacts on fire behavior:**
- Sudden gusts shift fire direction instantly, making evacuation routes dangerous
- Wind lifts burning embers miles ahead of the main fire front
- Fire whirls (fire tornadoes) can form when wind interacts with fire convection
- Aircraft grounded when winds exceed safe operational limits, removing aerial suppression
- Containment lines become ineffective when embers bypass them via wind transport

**Implication for prediction:** Wind speed and direction during the event are landscape-scale variables. They do not differentiate between individual buildings but determine the OVERALL exposure intensity that all buildings in an area face. The building-differentiating factors are resistance and cascade characteristics.

---

## 3. Branch 2: RESISTANCE -- What Makes a Building Resist Ignition

### 3.1 Building Construction Features Ranked by Importance

Synthesized from Rao et al. 2025 (47,742 structures), Syphard & Keeley 2019 (40,000+ structures), Godinho et al. 2022, Papathoma-Kohle et al. 2022, and Mitchell et al. 2025 (Fire Technology review):

**Consensus top 10 structural resistance features (ranked by cross-study evidence):**

| Rank | Feature | Evidence Strength | Key Statistic |
|------|---------|------------------|---------------|
| 1 | **Exterior siding material** | #2 SHAP (Rao), strongest correlation (Godinho CA + Portugal) | Combustible T1-11 ignites at 4.3m; fiber cement at 1.8m [FSRI 2025] |
| 2 | **Enclosed eaves** | Top 3 consistently (Syphard 2019), 10th SHAP (Rao) | 75% greater survival rate with enclosed eaves [Mockrin 2023] |
| 3 | **Vent screens** | Top 3 consistently (Syphard 2019), 7th SHAP (Rao), highest correlation (Godinho) | Standard vents = direct ember entry to attic; 1/8" mesh required [Ch. 7A] |
| 4 | **Multi-pane windows** | Top 3 consistently (Syphard 2019), 9th SHAP (Rao) | Dual-pane >2x protection vs single; tempered 4x more resistant |
| 5 | **Roof material** | In EVERY published model reviewed (Mitchell 2025) | Wood shake = 539% increased destruction odds [Camp Fire]; metal/tile ~3x survival |
| 6 | **Year built (code era proxy)** | #3 SHAP (Rao), massive Camp Fire dataset | Pre-1997: 11.5% survival; post-2008: ~44% survival [Knapp 2021] |
| 7 | **Deck material** | Highest correlation tied with vent screens (Godinho 2022) | Combustible decks within 10 ft = direct ignition pathway |
| 8 | **Structure type** | 23% PVI weight (Papathoma-Kohle 2022) | Mobile homes far more likely destroyed [Gibbons 2022] |
| 9 | **Building value** | Significant in Camp Fire analysis | Higher improvement value = significantly associated with survival [Gibbons 2022] |
| 10 | **Attached combustible structures** | NIST consistent finding | Fences, pergolas carry fire directly to building envelope |

**The critical Syphard & Keeley 2019 finding:**
> "Structural characteristics explained more of a difference between survived and destroyed structures than defensible space distance. The most consistently important structural characteristics -- having enclosed eaves, vent screens, and multi-pane windows -- were those that potentially prevented wind-driven ember entry."

This means the EMBER ENTRY PREVENTION features (eaves, vents, windows) are more important than the IGNITION RESISTANCE features (roof, siding). Both matter, but the ranking is clear.

### 3.2 Roof Material Impact -- Quantified

Roof material is **the only feature included in every empirical model and predictive index** reviewed in the literature (Mitchell et al. 2025 review).

| Roof Type | Fire Risk | Survival Impact | Source |
|-----------|-----------|----------------|--------|
| Wood shake/shingle | EXTREME | 539% increased destruction odds | Camp Fire analysis |
| Asphalt shingle (Class A) | LOW-MODERATE | Standard compliance; 78.6% of CA buildings | Headwaters Economics 2022 |
| Metal | LOW | ~3x more likely to survive vs wood shake | UC ANR 2020 |
| Tile (clay/concrete) | LOW | ~3x more likely to survive vs wood shake | UC ANR 2020 |
| Concrete | VERY LOW | Noncombustible | Standard fire engineering |

**Weight in vulnerability indices:**
- 33% of Physical Vulnerability Index weight (Papathoma-Kohle 2022 -- highest single factor)
- Rank #6 in SHAP importance aggregated across 5 fires (Rao 2025)
- Ranked lower than expected in some studies because Class A roofing is now so prevalent in California that it no longer strongly differentiates survival

### 3.3 Window Failure Temperatures and Conditions

| Glass Type | Failure Heat Flux | Failure Time | Source |
|-----------|-------------------|-------------|--------|
| Single pane, annealed | 9-11 kW/m² | 30-90 seconds | Fire Technology 2024 |
| Dual pane, annealed | 21.4 kW/m² (avg peak) | Both panes crack | Fire Technology 2024 |
| Dual pane, one tempered | 29.2 kW/m² (avg peak) | Survives | Fire Technology 2024 |
| Tempered glass (single pane) | 43 kW/m² | Survived 20 min exposure | Lab experiments |

**Critical thresholds:**
- Interior contents can ignite through INTACT windows at 7-13 kW/m² (IBHS/NIST)
- When both panes fail, back-side heat flux exceeds 22.5 kW/m² -- guaranteed interior ignition
- IBHS: a window may break after only 1-3 minutes of exposure to direct flames
- California Chapter 7A requires at least one tempered pane in multi-pane units

### 3.4 Vent and Eave Vulnerability

**IBHS Vent Testing Results:**

| Vent Configuration | Ember Entry Risk | Notes |
|-------------------|-----------------|-------|
| Gable end vent (standard mesh) | HIGH | Embers readily enter attic |
| Soffited (boxed-in) eave vents | LOW | Minimal ember entry |
| Vent face perpendicular to wind | HIGHEST | Wind drives embers directly in |
| Vent face parallel to wind | LOWER | Reduced direct impingement |
| 1/4" mesh | MODERATE | Some embers pass through |
| 1/8" mesh (Chapter 7A minimum) | REDUCED | Smaller embers still pass; ASTM E2886 standard |
| 1/16" mesh | LOWEST | Maximum protection; may reduce airflow |

**NIST Eave-Vent Experiments (TN 2288):**
- Intumescent-coated WUI vents provide protection but have failure modes under sustained exposure
- Performance depends on orientation relative to wind, sustained heat duration, and ember density

**Open eaves act as ember traps** -- embers collect between exposed rafter tails and roof sheathing, creating sustained smoldering that transitions to flaming. This is why enclosed eaves showed 75% greater survival rates in the Woolsey Fire (Mockrin et al. 2023).

### 3.5 Year Built and Building Code Compliance

**California WUI Building Code Timeline:**

| Period | Code Status | Camp Fire Survival | Key Requirements |
|--------|------------|-------------------|-----------------|
| Pre-1997 | No WUI-specific codes | **11.5%** | None |
| 1997-2007 | Initial fire-safe updates | **38.5%** (combined 1997+) | Some exterior hardening |
| Post-2008 | Chapter 7A (comprehensive) | **~44%** | Class A roofs, ember-resistant vents, noncombustible siding, multi-pane windows, enclosed eaves |

**Critical caveat:** Post-2008 Chapter 7A homes still had a **56% destruction rate** in the Camp Fire (Knapp et al. 2021). Code compliance alone is insufficient. The combination of code-compliant construction + favorable neighborhood conditions (nearest burning structure >18m away + <53% canopy cover within 30-100m) yielded the highest observed survival rate: **61%** (Knapp et al. 2021).

Year built is a **confounding variable** -- it encodes not just building code compliance but also location patterns (newer homes may be built in different areas), vegetation management practices, and overall construction quality. Still, it is the 3rd most important SHAP feature (Rao 2025, mean SHAP -0.058, protective effect).

### 3.6 Defensible Space Effectiveness -- Quantified

**Zone 0 (0-5 ft from structure):**
- **78% destroyed** with high perimeter vegetation vs. **~39%** with minimal perimeter vegetation (IBHS/Zesty.ai 2021, n=71,000 properties, 2016-2019 fires)
- Removing vegetation within 5 ft alone reduced losses by **17%** (Rao 2025)
- Zone 0 clearing + hardening: survival improved from 25% to **40%** (Rao 2025)
- Creating an ember-resistant 0-5ft buffer cuts ignition risk in half (IBHS)
- In Swedish wildfire study (Sjorstrom et al. 2023, n=187), maintained lawn was the **single most important factor** for building survival

**Zone 1 (5-30 ft):**
- Combined Zone 0 + Zone 1 clearing + hardening: survival improved from 25% to **48%** (Rao 2025)
- Optimal treatment distance: 5-22 m (Syphard research, San Diego)
- Beyond 30m: **no additional significant protection** (Syphard et al. 2014)

**Zone 2 (30-100 ft):**
- Canopy cover <53% within 30-100m correlated with significantly higher survival in Camp Fire decision tree (Knapp 2021): survival probability 0.481
- Primarily affects approaching fire intensity, not direct building exposure

**The hierarchy is clear:**
```
Home hardening alone:             25% survival
Hardening + Zone 0 clearing:      40% survival (+15 pp)
Hardening + Zone 0 + Zone 1:      48% survival (+8 pp)
```
Source: Rao et al. 2025, hypothetical mitigation scenarios

---

## 4. Branch 3: CASCADE -- Structure-to-Structure Fire Spread

### 4.1 The Reframing: Urban Conflagration, Not Wildfire

A landmark PNAS paper (Calkin et al. 2023) argues: **"Wildland-urban fire disasters aren't actually a wildfire problem."** The most destructive WUI events -- Camp Fire, Marshall Fire, Lahaina, Gatlinburg -- inflicted their damage as **urban conflagrations**, with nearly all destruction occurring within the first 12 hours after ignition. The wildfire initiated the event, but structure-to-structure fire spread caused most of the losses.

This reframing is critical for the agent's architecture: once fire enters a community, the agent must model the CASCADE mechanism, not just wildland fire behavior.

### 4.2 NIST Structure Separation Distance Findings

NIST's Structure Separation Experiments (NOSSE/NISSE) are the most rigorous empirical data on this topic.

**Critical separation distance thresholds:**

| SSD Range | Exposure Level | Dominant Mechanism | Source |
|-----------|---------------|-------------------|--------|
| 0-2.4m (0-8 ft) | EXTREME | Direct flame + radiant + convective + embers | NIST TN 2199 |
| 2.4-4.6m (8-15 ft) | VERY HIGH | Radiant heat + convective + heavy embers | NIST TN 2199, NOSSE |
| 4.6-7.6m (15-25 ft) | HIGH | Radiant heat (decaying) + moderate embers | NIST IR 8436 |
| 7.6-18m (25-60 ft) | MODERATE | Reduced radiant + ember-dominant | Knapp 2021 |
| 18-90m (60-300 ft) | LOW-MOD | Ember-only from structures | NIST field observations |
| >90m (>300 ft) | LOW | Negligible structure-source exposure | NIST framework |

**Key experimental results:**

| Finding | Value | Source |
|---------|-------|--------|
| Moving source fire from 10 ft to 15 ft | **>3x reduction** in heat flux at target | NIST NOSSE |
| Minimum safe SSD for small shed (<26 ft²) | 3.0 m (10 ft) with hardened target | NIST TN 2235 |
| Minimum safe SSD for medium shed (26-64 ft²) | 4.6 m (15 ft) with hardened target | NIST TN 2253 |
| Minimum flux for wood ignition | ~20 kW/m² (cone calorimeter studies) | NIST IR 8436 |
| Radiant heat from burning structure at 10m (30 ft) | Can easily ignite neighboring structure | NIST framework |
| Radiant heat decrease law | Decreases with square of distance from flame | Basic physics, confirmed by NIST |

**The 18-meter threshold (Camp Fire):**
- Homes <18m from nearest destroyed structure: survival probability **0.058** (5.8%)
- Homes >18m from nearest destroyed structure: survival probability **0.354** (35.4%)
- Over **73% of homes destroyed in Paradise** had a structure burn within 18m (59 ft)
- Source: Knapp et al. 2021, Fire Ecology

**Ignition probability by separation distance (informal settlement experiments):**

| Distance | Ignition Probability | Source |
|----------|---------------------|--------|
| 1 m | 97% | De Koker et al. 2021, Fire Technology |
| 2 m | 52% | De Koker et al. 2021 |
| 3 m | 5% | De Koker et al. 2021 |

While these are from informal settlement experiments (lighter construction), the physics of radiant heat transfer applies broadly.

### 4.3 Density Thresholds: When Cascade Dominates

NIST's Hazard Mitigation Methodology defines three density regimes with fundamentally different fire dynamics:

| Density Category | Cascade Risk | Mitigation Strategy | Key Characteristic |
|-----------------|-------------|--------------------|--------------------|
| **HIGH density** | Urban conflagration risk | Community-wide participation **necessary** | One ignition can destroy entire community via cascade |
| **MEDIUM density** | Limited cascade | Structure hardening has **greatest impact** | Fire spread limited by increased SSD |
| **LOW density** | Low conflagration risk | Individual mitigation **most effective** | Structures face wildland exposure, not cascade |

**Quantitative density findings:**
- Housing density explained **31.0-36.68% of deviance** in structure loss models -- highest single variable at landscape scale (Syphard et al. 2012, Santa Monica Mountains + San Diego County)
- Property loss was more likely in **smaller, more isolated housing clusters with low-to-intermediate density** -- a paradoxical non-linear relationship (Syphard 2012)
- Explanation: low-to-intermediate density areas have enough structures for cascade but insufficient density for suppression resource allocation

**PNAS finding (Calkin et al. 2023):**
- "Community fire growth can accelerate quickly, resulting in urban conflagration that's exacerbated in higher-density development due to structure-to-structure fire spread"
- "High-density communities must not have ANY structures ignite as risk of entire community loss is very high"

### 4.4 How Cascade Works (Physics)

1. **A fully involved residential structure produces far more sustained heat and ember output than wildland fuels** -- this is what makes cascade more dangerous than wildland fire
2. **Structure density determines cascade speed** -- closer buildings = faster spread. A 20-dwelling settlement burned in 5 minutes under 15-25 km/h winds (Walls et al. 2020)
3. **Building materials determine whether cascade propagates or stops** -- a fire-hardened home in a row of combustible homes acts as a firebreak
4. **Structure-to-structure ember ignitions observed 60-90m (200-300 ft) downwind** from burning structures (NIST field observations)
5. **Burning structures generate embers, radiant heat, AND convective plumes** -- all three mechanisms combine for devastating exposure to neighbors

### 4.5 Position in Community

| Position | Risk Profile | Source |
|----------|-------------|--------|
| Edge of development (wildland-facing) | Direct wildland fire exposure + cascade from wildland-ignited neighbors | Syphard 2012: 24-31% deviance explained |
| Interior of development | Cascade-only risk; shielded from direct wildland exposure | Lower wildland exposure but cascade can penetrate deep |
| Edge of housing cluster (isolated) | Higher suppression delays; direct wildland exposure | Isolation = less firefighter presence |
| Near roads/access points | Better suppression coverage; roads can act as fuel breaks | Road length: 11-20% deviance explained (Syphard 2012) |

---

## 5. Factor Importance Ranking

### Consensus ranking across all reviewed studies

Ordered by convergent evidence from Rao et al. 2025 (SHAP), Syphard & Keeley 2019 (40,000+ structures), Knapp et al. 2021 (Camp Fire decision tree), NIST investigations, IBHS experiments, Papathoma-Kohle 2022 (PVI), and Godinho 2022 (WRI):

| Rank | Factor | Evidence | Predictive Power | Available Free? |
|------|--------|----------|-----------------|-----------------|
| **1** | Structure Separation Distance | #1 SHAP in 4/5 fires, SHAP +0.090 | **Strongest building-level predictor** | YES (building footprints) |
| **2** | Exterior Siding Material | #2 SHAP (Rao), strongest correlation (Godinho) | Very high; differentiates ignition resistance | NO (requires inspection) |
| **3** | Year Built / Code Era | #3 SHAP (-0.058), 3x survival improvement | Very high; proxy for cumulative hardening | YES (assessor records) |
| **4** | Fire Exposure (Flame Length) | #4 SHAP (+0.051), #1 for wind-driven fires | High; event-specific | MODELED (fire behavior sim) |
| **5** | Ember Deposition | #5 SHAP, 39% less exposure for survivors | High; event-specific | MODELED (ember transport sim) |
| **6** | Roof Material | In every model; 33% PVI weight; #6 SHAP | High (differentiation declining as Class A prevalent) | NO (requires inspection) |
| **7** | Vent Screens | Top 3 (Syphard), #7 SHAP, highest corr. (Godinho) | High; ember entry prevention | NO (requires inspection) |
| **8** | Defensible Space (Zone 0, 0-5ft) | 78% vs 39% destruction (IBHS n=71,000) | High; 2x survival improvement | PARTIALLY (high-res imagery + CV) |
| **9** | Multi-Pane Windows | Top 3 (Syphard), #9 SHAP, 2-4x protection | Moderate-high | NO (requires inspection) |
| **10** | Enclosed Eaves | Top 3 (Syphard), #10 SHAP, 75% survival advantage | Moderate-high | NO (requires inspection) |
| **11** | Housing Density | 31-37% deviance (Syphard 2012), highest landscape var | High at landscape scale | YES (building footprints) |
| **12** | Distance to Fire Perimeter Edge | Strongest in current geoai-triage model | High; event-specific | YES (fire perimeters) |
| **13** | Vegetation Separation Distance | #8 SHAP (Rao) | Moderate | PARTIALLY (NDVI, NAIP) |
| **14** | Slope | 14% PVI weight, 20% deviance | Moderate | YES (DEM) |
| **15** | Canopy Cover (30-100m) | 53% threshold (Knapp 2021) | Moderate | YES (LANDFIRE, NLCD) |
| **16** | Deck Material | Highest corr. tied w/ vents (Godinho) | Moderate | NO (requires inspection) |
| **17** | Distance to Cluster Edge | 24-31% deviance (Syphard 2012) | Moderate | YES (derived from footprints) |
| **18** | Distance to Nearest Destroyed Structure | 18m threshold (Knapp 2021), 3rd predictor (Price 2021) | Very high POST-event; not available pre-event | POST-EVENT ONLY |
| **19** | Active Defense / Firefighter Presence | #1 in Australia (Price 2021), #1 in N. CA (Syphard) | Very high but NOT predictable pre-event | NOT AVAILABLE |
| **20** | Aspect (slope orientation) | 10x risk difference worst vs best (Price 2021) | Low-moderate | YES (DEM) |

### The "Available Free" Problem

The highest-ranking structural features (siding, roof, vents, windows, eaves) are NOT available from free remote sensing data. This creates a strategic choice:

**Option A: Use year_built as proxy** for all structural features (available from assessor records). Rao et al. 2025 showed year_built is #3 in SHAP and encodes cumulative hardening.

**Option B: Use building footprint geometry** to derive structure separation distance (#1 predictor) and housing density (#11), which ARE free. Combined with terrain (slope, aspect, canopy cover) and fire exposure modeling, this captures the non-structural predictors.

**Option C: Invest in building attribute data** from commercial providers (Zesty.ai, Cape Analytics, CoreLogic) to get roof material, siding, and other structural features at scale.

The geoai-triage prototype currently operates in Option B territory. Moving to Option A (adding year_built) would be the highest-impact single data addition.

---

## 6. Data Requirements by Factor

### Factor-by-Factor Data Specifications

| Factor | Data Source | Resolution Needed | Free/Commercial | Coverage |
|--------|-----------|-------------------|----------------|----------|
| Structure Separation Distance | Microsoft/Google/Overture building footprints | Sub-meter polygons | FREE | National/Global |
| Year Built | County assessor records | Per-parcel | FREE (most counties) | County-level |
| Fire Exposure (Flame Length) | Fire behavior simulation (FlamMap, FARSITE) + LANDFIRE + weather | 30m fuel models + 4km weather | FREE inputs, modeling needed | National |
| Ember Deposition | Ember transport simulation + wind data | 30m fuel + weather grids | FREE inputs, modeling needed | National |
| Slope, Aspect | USGS 3DEP DEM | **10m national, 1m LiDAR where available** | FREE | National |
| Canopy Cover | LANDFIRE canopy cover, NLCD tree canopy | 30m | FREE | National |
| Housing Density | Building footprints + census | Per-block or derived | FREE | National |
| Distance to Fire Perimeter | NIFC, MTBS fire perimeters | 30m | FREE | National |
| Vegetation (NDVI) | Sentinel-2, Landsat | 10-30m | FREE | Global |
| Fuel Type | LANDFIRE FBFM40 | 30m | FREE | National |
| Road Network | OpenStreetMap, TIGER | Exact geometry | FREE | National |
| Weather (wind, RH, temp) | RAWS stations, NOAA, gridded products | Station/4km | FREE | National |
| Fire Weather Index | NFDRS, USFS | Variable | FREE | National |
| Damage Ground Truth | CAL FIRE DINS | Point (per-structure) | FREE | California 2013+ |
| Roof Material | Assessor records or commercial (Zesty, Cape) | Per-building | MIXED | Varies |
| Siding Material | Inspection or commercial | Per-building | COMMERCIAL | Limited |
| Window Pane Count | Inspection only | Per-building | NOT AVAILABLE at scale | Very limited |
| Eave Configuration | Inspection or high-res oblique imagery | Per-building | NOT AVAILABLE at scale | Very limited |
| Vent Screen Quality | Inspection only | Per-building | NOT AVAILABLE at scale | Very limited |
| Defensible Space (Zone 0) | High-res aerial imagery + computer vision | <1m imagery | PARTIALLY FREE (NAIP ~1m) | National (NAIP cycle ~3yr) |

### CAL FIRE DINS Dataset Details

The primary ground truth for building-level wildfire damage in California:
- **URL:** https://data.ca.gov/dataset/cal-fire-damage-inspection-dins-data
- **Coverage:** California, 2013-present, 90,000+ structures
- **Format:** GeoJSON, CSV, Shapefile, GeoPackage
- **Fields:** Damage level, structure type, roof material, exterior walls, eave geometry, vent screens, deck material, window panes, defensible space compliance
- **Critical limitation:** Up to **69% missing data per building feature variable** -- inspectors cannot always determine pre-fire attributes from destroyed structures
- **Implication:** Models trained on DINS must handle massive missing data; this favors tree-based models (XGBoost, Random Forest) that handle missingness natively

---

## 7. Key Statistics Reference Table

### Survival Rates

| Condition | Survival Rate | Source |
|-----------|--------------|--------|
| Baseline (no mitigation), inside fire perimeter | ~25% | Rao 2025 |
| Home hardening only | ~25% (no improvement without defensible space) | Rao 2025 |
| Hardening + Zone 0 clearing | 40% | Rao 2025 |
| Hardening + Zone 0 + Zone 1 clearing | 48% | Rao 2025 |
| Pre-1997 homes (Camp Fire) | 11.5% | Knapp 2021 |
| Post-1997 homes (Camp Fire) | 38.5% | Knapp 2021 |
| Post-2008 Chapter 7A homes (Camp Fire) | ~44% (56% still destroyed) | Knapp 2021 |
| Post-1972 + >18m from burning struct + <53% canopy | **61%** (best observed) | Knapp 2021 |
| High perimeter vegetation (Zone 0) | 22% (78% destroyed) | IBHS/Zesty 2021 |
| Minimal perimeter vegetation (Zone 0) | ~61% (39% destroyed) | IBHS/Zesty 2021 |
| Metal/tile roof vs wood shake | ~3x more likely to survive | UC ANR 2020 |
| Enclosed vs open eaves | 75% greater survival | Mockrin 2023 |

### Fire Exposure Thresholds

| Threshold | Value | Source |
|-----------|-------|--------|
| Piloted ignition of wood (minimum) | 12.5 kW/m² | McGuire 1965, Cohen 2004 |
| Auto-ignition of wood | 25-46 kW/m² | Various; depends on species |
| Single-pane window failure | 9-11 kW/m² | Fire Technology 2024 |
| Dual-pane window failure (both panes crack) | 21.4 kW/m² (avg) | Fire Technology 2024 |
| Dual-pane tempered glass survival | 29.2 kW/m² (avg peak) | Fire Technology 2024 |
| Tempered glass extreme survival | 43 kW/m² (20 min exposure) | Lab experiments |
| Interior ignition through intact window | 7-13 kW/m² | IBHS/NIST |
| Safe separation from crown fire (firefighter) | 50 m | Rossi et al. 2023 |
| Crown fire max distance for wall ignition (radiant only) | 30 m | Cohen 2004 |
| Heat flux at 30 ft from crown fire | >35 kW/m² | NIST |

### Separation Distances

| Metric | Value | Source |
|--------|-------|--------|
| SSD threshold for Camp Fire survival | 18 m (59 ft) | Knapp 2021 |
| Moving fire source 10ft to 15ft | >3x heat flux reduction | NIST NOSSE |
| Structure ember transport range | 60-90 m (200-300 ft) | NIST field obs |
| Maximum documented ember transport | 17 km | Extreme cases |
| Camp Fire ember spotting into Paradise | 6.3 km | NIST TN 2135 |
| T1-11 siding ignition from burning structure | 4.3 m (14 ft) | FSRI 2025 |
| Fiber cement siding ignition | 1.8 m (6 ft) | FSRI 2025 |
| Informal settlement: 97% ignition probability | 1 m | De Koker 2021 |
| Informal settlement: 52% ignition probability | 2 m | De Koker 2021 |
| Informal settlement: 5% ignition probability | 3 m | De Koker 2021 |

### Model Performance Benchmarks

| Study | Model | N Structures | AUC | Accuracy | F1 |
|-------|-------|-------------|-----|----------|-----|
| Rao 2025 | XGBoost | 47,742 (5 fires) | 0.833 | 82% | 0.88 |
| Rao 2025 | Random Forest | 47,742 | 0.83 | 81% | -- |
| Rao 2025 | CatBoost | 47,742 | 0.80 | 80% | -- |
| Rao 2025 | Logistic Regression | 47,742 | 0.65 | 78% | -- |
| Rao 2025 (full DINS) | XGBoost | >90,000 | 0.84 | 77% | -- |
| Syphard 2012 | GAM | SM Mountains | 0.82 | 65.7% dev | -- |
| Syphard 2012 | GAM | San Diego | 0.87 | 45.5% dev | -- |
| geoai-triage (current) | Logistic Regression | 22,635 (Camp Fire) | 0.739 | -- | -- |
| geoai-triage edge | Logistic Regression | Edge buildings | 0.827 | -- | -- |

**Per-fire accuracy (Rao 2025 XGBoost):**

| Fire | Accuracy | Notes |
|------|----------|-------|
| 2017 Tubbs | 94% | Wind-driven; flame length was #1 predictor |
| 2017 Thomas | 79% | Mixed terrain |
| 2018 Camp | 82% | Urban conflagration dominant |
| 2019 Kincade | 63% | Lowest accuracy; different fire behavior pattern |
| 2020 Glass | 79% | Wine country |

---

## 8. Surprising Findings

Things that contradict common assumptions, backed by peer-reviewed research:

### 1. Home hardening alone provides ZERO survival improvement
**Common assumption:** Building a fire-resistant house protects it.
**Reality:** Rao et al. 2025 found that home hardening WITHOUT defensible space showed no improvement over baseline (25% survival either way). You MUST combine hardening with at least Zone 0 clearing to see benefit. "A home is only as strong as its weakest link" (NIST). "Structure hardening in the absence of parcel hardening does not work" (Maranghides, NIST).

### 2. Defensible space beyond 30 feet provides no additional protection
**Common assumption:** The further you clear, the safer you are.
**Reality:** Syphard et al. 2014 found the optimal defensible space distance was 5-22 meters. Beyond 30 meters, no additional significant protection was observed. California's 100-ft rule is conservative; the real benefit is concentrated in the first 5-30 feet.

### 3. Structural features matter MORE than defensible space
**Common assumption:** Clearing vegetation is the most important thing.
**Reality:** Syphard & Keeley 2019 (40,000+ structures) found "structural characteristics explained more of a difference between survived and destroyed structures than defensible space distance." The key features -- enclosed eaves, vent screens, multi-pane windows -- prevent ember entry, which is the actual ignition mechanism.

### 4. LANDFIRE fuel models HURT WUI building damage prediction
**Common assumption:** Wildland fuel models should improve building damage prediction.
**Reality:** The geoai-triage prototype found that LANDFIRE FBFM40 fuel models degraded prediction accuracy for building damage in WUI areas. These models are designed for wildland fire behavior, not urban conflagration. NLCD canopy cover was a better substitute.

### 5. Grass fires destroy as many buildings as forest fires
**Common assumption:** Big trees = big fires = more destruction.
**Reality:** Syphard et al. 2012 found herbaceous (grass) fuels showed "equal or greater property loss" than woody types. The Marshall Fire (2021) spread through grass into suburban Louisville, CO, destroying 1,084 structures. Grass fires spread faster, reaching communities before suppression responds.

### 6. Low-density areas lose MORE buildings per exposure than high-density areas
**Common assumption:** Dense neighborhoods are more vulnerable.
**Reality:** Syphard et al. 2012 found a paradoxical non-linear relationship: "Property loss was more likely in smaller, more isolated housing clusters with low-to-intermediate density." These areas have enough structures for cascade but insufficient density for suppression resource allocation. Very high density areas often have better fire department coverage.

### 7. Structure-to-structure cascade, not wildfire, destroys most buildings
**Common assumption:** Wildfire burns buildings.
**Reality:** Calkin et al. 2023 (PNAS): "Wildland-urban fire disasters aren't actually a wildfire problem." They are urban conflagrations initiated by wildfires. A burning structure is a far more intense heat and ember source than wildland vegetation. Structure Separation Distance is the #1 predictor (SHAP +0.090), ahead of all building construction features.

### 8. Post-2008 code-compliant homes still have a 56% destruction rate
**Common assumption:** Building to code makes you safe.
**Reality:** In the Camp Fire, homes built to Chapter 7A WUI standards after 2008 still had a 56% destruction rate (Knapp 2021). Code compliance is necessary but far from sufficient, especially when surrounded by non-compliant structures (cascade effect).

### 9. Active firefighter defense may be the single most important factor
**Common assumption:** It's about the building and vegetation.
**Reality:** Price et al. 2021 (Australia) found active defense was the #1 most important variable. Syphard & Keeley 2019 found it was #1 in Northern Interior California. Undefended houses were ~3x more likely to be impacted. Problem: this factor is not predictable in advance.

### 10. A 5-ft increase in separation distance can reduce heat flux by 3x
**Common assumption:** You need large separation distances for safety.
**Reality:** NIST's Structure Separation Experiments showed that moving a fire source from 10 ft to 15 ft reduced measured heat flux at the target by more than 3x. Small changes in structure spacing have enormous nonlinear effects on fire spread potential.

---

## 9. Data Resolution Requirements

### Can 10m DEM Capture Relevant Terrain?

**Answer: Yes, with caveats.**

| Application | 10m DEM Sufficient? | Notes |
|------------|---------------------|-------|
| Slope calculation for fire spread | **YES** | Rothermel slope correction operates at landscape scale; 10m captures terrain adequately |
| Aspect calculation | **YES** | 10m captures slope orientation for fuel moisture effects |
| Canyon/chimney identification | **MOSTLY** | Narrow canyons (<20m wide) may be poorly resolved; 10m captures most terrain features |
| Ridgeline identification | **YES** | Well-captured at 10m |
| Micro-terrain (building-adjacent gullies) | **NO** | Need 1-3m LiDAR-derived DEM for parcel-level micro-terrain |

**USGS 3DEP provides:**
- 10m DEM: National coverage, free, adequate for most fire behavior modeling
- 1m LiDAR DEM: Available for ~80% of US, free, best for building-level analysis
- Recommendation: Use 10m for landscape-scale fire behavior; use 1m LiDAR where available for building-level slope/aspect

### Vegetation Data Resolution for Defensible Space

| Zone | Resolution Needed | Available Data | Adequate? |
|------|-------------------|---------------|-----------|
| Zone 0 (0-5 ft / 0-1.5m) | **Sub-meter** | NAIP (~1m), commercial (<0.5m) | NAIP: marginal. Commercial: yes |
| Zone 1 (5-30 ft / 1.5-9m) | **1-5 m** | NAIP, Sentinel-2 (10m), commercial | NAIP: yes. Sentinel-2: too coarse |
| Zone 2 (30-100 ft / 9-30m) | **10-30 m** | LANDFIRE (30m), Sentinel-2 (10m) | YES -- adequate |
| Canopy cover (30-100m) | **30 m** | LANDFIRE canopy cover | YES -- adequate |
| Fuel type (landscape) | **30 m** | LANDFIRE FBFM40 | YES -- standard for fire behavior |

**Practical recommendation:**
- LANDFIRE 30m is sufficient for Zone 2 and landscape-level fuel assessment
- Sentinel-2 10m NDVI is sufficient for Zone 1 vegetation density
- Zone 0 assessment requires either high-res aerial imagery (NAIP or commercial) with computer vision, or ground inspection
- Zesty.ai demonstrates that computer vision on high-res imagery can characterize defensible space at scale (trained on 1,200+ fire events)

### Building Attribute Data: What Matters Most vs Least

**Highest-impact attributes (must-have for meaningful prediction):**
1. Building footprint geometry (for SSD calculation) -- FREE
2. Year built -- FREE (assessor records)
3. Structure type (SFR vs mobile home) -- FREE (assessor records)

**High-impact attributes (significant improvement):**
4. Roof material -- MIXED (some assessor records, some commercial)
5. Exterior siding -- COMMERCIAL or inspection-only
6. Number of stories / building footprint area -- FREE (some footprint datasets include height)

**Moderate-impact attributes (diminishing returns):**
7. Eave configuration -- inspection-only
8. Vent screen quality -- inspection-only
9. Window pane count -- inspection-only
10. Deck material -- inspection-only

**The 80/20 insight:** Building footprint geometry (for SSD and density) + year built + basic structure type captures the #1, #3, and #8 ranked factors. These are all freely available. Adding fire exposure modeling (flame length, ember flux from fire behavior simulation) captures #4 and #5. This combination -- all from free data -- covers 5 of the top 8 predictive factors.

---

## 10. References

### Landmark Studies

1. **Rao et al. (2025)** "Fire risk to structures in California's Wildland-Urban Interface." *Nature Communications*, 16, Article 63386. [DOI: 10.1038/s41467-025-63386-2](https://www.nature.com/articles/s41467-025-63386-2). XGBoost, 47,742 structures, 5 fires, AUC 0.833, 82% accuracy. The benchmark study.

2. **Syphard & Keeley (2019)** "Factors Associated with Structure Loss in the 2013-2018 California Wildfires." *Fire*, 2(3), 49. [DOI: 10.3390/fire2030049](https://www.mdpi.com/2571-6255/2/3/49). 40,000+ structures. Structural characteristics > defensible space.

3. **Knapp et al. (2021)** "Housing arrangement and vegetation factors associated with single-family home survival in the 2018 Camp Fire, California." *Fire Ecology*, 17(25). [DOI: 10.1186/s42408-021-00117-0](https://link.springer.com/article/10.1186/s42408-021-00117-0). 18m threshold. Pre-1997: 11.5% survival.

4. **Calkin et al. (2023)** "Wildland-urban fire disasters aren't actually a wildfire problem." *PNAS*, 120(52). [DOI: 10.1073/pnas.2315797120](https://www.pnas.org/doi/10.1073/pnas.2315797120). Reframes WUI fire as urban conflagration.

### Building Vulnerability

5. **Syphard, Brennan & Keeley (2017)** "The importance of building construction materials relative to other factors affecting structure survival during wildfire." *International Journal of Disaster Risk Reduction*, 21, 140-147.

6. **Gibbons et al. (2022)** "An analysis of factors influencing structure loss resulting from the 2018 Camp Fire." *International Journal of Wildland Fire*. 14,518 destroyed + 622 damaged structures.

7. **Godinho et al. (2022)** "Relationships between building features and wildfire damage in California, USA and Pedrogao Grande, Portugal." *International Journal of Wildland Fire*, 32(2), 296. Wildfire Resistance Index (WRI).

8. **Papathoma-Kohle et al. (2022)** "A wildfire vulnerability index for buildings." *Scientific Reports*, 12, 6378. Boruta feature selection. Roof 33%, structure type 23%, slope 14%.

9. **Mitchell et al. (2025)** "Modeling Neighborhoods as Fuel for Wildfire: A Review." *Fire Technology*. Comprehensive review. Roof in every model.

10. **Mockrin et al. (2023)** "Using high-resolution land cover data to assess structure loss in the 2018 Woolsey Fire." *Journal of Environmental Management*. Enclosed eaves: 75% survival advantage.

### Defensible Space

11. **IBHS/Zesty.ai (2021)** "Nearly Doubling a Property's Wildfire Survival Rate." IBHS Press Release. [Link](https://ibhs.org/ibhs-news-releases/nearly-doubling-a-propertys-wildfire-survival-rate/). 71,000 properties, 2016-2019.

12. **Syphard et al. (2014)** "The role of defensible space for residential structure protection during wildfires." *PLOS One*. Optimal distance 5-22m; >30m no additional benefit.

13. **Sjorstrom et al. (2023)** "Garden structure is critical for building survival in northern forest fires." *Safety Science*. 187 buildings, 4 Swedish fires. Maintained lawn = #1 factor.

### Structure-to-Structure Fire Spread

14. **De Koker et al. (2021)** "Determination of Critical Separation Distance Between Dwellings." *Fire Technology*. Ignition probability: 97% at 1m, 52% at 2m, 5% at 3m.

15. **Walls et al. (2020)** "20 Dwelling Large-Scale Experiment of Fire Spread in Informal Settlements." *Fire Technology*. 15-25 km/h winds: entire settlement in 5 minutes.

16. **Syphard, Keeley & Brennan (2012)** "Housing Arrangement and Location Determine the Likelihood of Housing Loss Due to Wildfire." *PLOS One*. Housing density: 31-37% deviance.

### NIST Technical Notes

17. **NIST TN 2105** Camp Fire Preliminary Reconnaissance.
18. **NIST TN 2135** A Case Study of the Camp Fire -- Fire Progression Timeline. 2,200+ fire behavior observations.
19. **NIST TN 2199** NIST Outdoor Structure Separation Experiments (NOSSE). [Link](https://nvlpubs.nist.gov/nistpubs/TechnicalNotes/NIST.TN.2199.pdf).
20. **NIST TN 2228** Wind-Driven Fire Spread to a Structure from Fences and Mulch. 187 experiments.
21. **NIST TN 2253** Residential Structure Separation Fire Experiments.
22. **NIST TN 2288** Eave and Vent Experiments (EaVE).
23. **NIST IR 8436** Bounding the Structure Separation Distance: A Modeling Study. [Link](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=935082).

### Fire Behavior

24. **Albini (1979)** "Spot Fire Distance from Burning Trees: A Predictive Model." USDA Forest Service Research Paper INT-56.
25. **Albini (1983)** "Potential Spotting Distance from Wind-Driven Surface Fires." USDA Forest Service Research Paper INT-RP-309. [Link](https://www.frames.gov/documents/behaveplus/publications/Albini_1983_INT-RP-309_ocr.pdf).
26. **Rothermel (1972)** "A mathematical model for predicting fire spread in wildland fuels." USDA Forest Service Research Paper INT-115.
27. **Scott & Burgan (2005)** "Standard fire behavior fuel models: a comprehensive set for use with Rothermel's surface fire spread model." USDA RMRS-GTR-153.
28. **Cohen (2004)** "Relating flame radiation to home ignition using modeling and experimental crown fires." *Canadian Journal of Forest Research*, 34(8), 1616-1626.

### Ember/Firebrand Research

29. **Manzello et al. (NIST)** Firebrand research program. Multiple publications on ember flux measurement, ignition thresholds, and building component vulnerability. [Link](https://www.nist.gov/publications/summary-full-scale-experiments-determine-vulnerabilities-building-components-ignition-0).
30. **Extreme firebrand transport by atmospheric waves (2024)** UC Irvine. [arXiv:2411.13275](https://arxiv.org/html/2411.13275).

### Building Codes and Standards

31. **California Building Code Chapter 7A** (2008, updated 2022, 2025). [UpCodes Reference](https://up.codes/viewer/california/ca-building-code-2025/chapter/7A/materials-and-construction-methods-for-exterior-wildfire-exposure).
32. **IBHS Wildfire Prepared Home Standard** (2022). [Link](https://wildfireprepared.org/wildfire-prepared-home-overview/).

### Additional Studies

33. **Price et al. (2021)** "Comprehensive Examination of the Determinants of Damage to Houses in Two Wildfires in Eastern Australia in 2013." *Fire*, 4(3), 44. Active defense = #1 factor.
34. **Viegas et al. (2023)** "Understanding Building Resistance to Wildfires: A Multi-Factor Approach." *Fire*, 6(1), 32. Portuguese wildfires.
35. **Kramer et al. (2020)** "Building Loss in WUI Disasters: Evaluating the Core Components of the WUI Definition." *Fire*, 3(4), 73. 95% of losses within 100m of wildland.
36. **Carlson et al. (2022)** "The wildland-urban interface in the United States based on 125 million building locations." *Ecological Applications*. WUI mapping.
37. **Headwaters Economics (2022)** Wildfire retrofit cost analysis. 1.2M buildings with combustible roofs.
38. **Baylis & Boomhower (2022)** Building code impact on wildfire survival. Post-code homes 40% more likely to survive.

### FSRI Structure Separation Research

39. **FSRI (2025)** "Structure-to-Structure Fire Spread Experiments." [Link](https://fsri.org/research-update/fsri-completes-initial-structure-structure-fire-spread-experiments). T1-11 ignites at 4.3m, fiber cement at 1.8m.
40. **FSRI (2025)** "Role of Residential Siding Materials in Spread of Exterior Fire." [Link](https://fsri.org/research-update/journal-article-investigates-role-residential-siding-materials-spread-exterior).

---

## Related Documents

- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] -- Detailed feature-by-feature analysis with quantified effects and data sources
- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] -- NIST experiments quantifying ignition thresholds, ember transport, and structure separation
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] -- Agent-per-building architecture design using these research findings
- [[WILDFIRE_SCIENCE_DOMAIN_MASTERY]] -- Fire physics fundamentals (fire triangle, spread mechanisms, weather effects)
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] -- Complete inventory of data sources for each feature
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] -- How competitors implement subsets of these features
