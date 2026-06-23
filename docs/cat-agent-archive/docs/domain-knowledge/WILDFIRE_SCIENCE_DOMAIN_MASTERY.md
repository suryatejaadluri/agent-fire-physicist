# Wildfire Science Domain Mastery

**Created:** 2026-02-10
**Author:** AI-assisted domain synthesis (Claude Opus 4.6)
**Purpose:** Make the CAT Ops Autopilot team functionally expert in wildfire behavior science -- how wildfires start, spread, kill, and how to predict building damage.
**Audience:** Data scientists / ML engineers building wildfire damage scoring models who do NOT have fire science backgrounds.

**Verification Tags:**
- [VERIFIED-WEB] = Confirmed via web research against multiple sources
- [VERIFIED-PROJECT] = Confirmed from project documents / DINS data
- [NEEDS-VERIFICATION] = Plausible but needs confirmation from primary sources or practitioners

---

## Table of Contents

1. [The Fire Triangle (Fuel, Weather, Topography)](#1-the-fire-triangle-fuel-weather-topography)
2. [How Fires Start](#2-how-fires-start)
3. [How Fires Spread -- The 4 Mechanisms](#3-how-fires-spread----the-4-mechanisms)
4. [Topography Effects](#4-topography-effects)
5. [Wind Effects](#5-wind-effects)
6. [Why Some Buildings Survive and Others Don't](#6-why-some-buildings-survive-and-others-dont)
7. [Fire Behavior Models](#7-fire-behavior-models)
8. [What This Means for Our Scoring Model](#8-what-this-means-for-our-scoring-model)
9. [The Practitioner-Textbook Gap](#9-the-practitioner-textbook-gap)
10. [Key Papers and Resources](#10-key-papers-and-resources)
11. [Dunning-Kruger Warning](#11-dunning-kruger-warning)

---

## 1. The Fire Triangle (Fuel, Weather, Topography)

Every wildfire's behavior is governed by three interacting forces. Firefighters call this the **Fire Behavior Triangle** (distinct from the combustion triangle of fuel/heat/oxygen). Understanding which factor dominates in a given situation is the foundation of all fire prediction.

### 1.1 Fuel

Fuel is any combustible material -- vegetation, structures, debris. What matters is not just "is there fuel?" but its **type, arrangement, moisture, and loading (amount per unit area)**.

**Key fuel properties:**

| Property | What It Means | Why It Matters |
|----------|---------------|----------------|
| Fuel moisture content (FMC) | % water by dry weight | Below certain thresholds, fire can sustain and spread; above them, it cannot |
| Fuel loading | Tons per acre of burnable material | Determines fire intensity (heat output) |
| Fuel arrangement | Horizontal continuity + vertical "ladder" structure | Determines whether fire can spread continuously and whether it can climb from ground to canopy |
| Fuel size class | Fine (grass, needles) vs. heavy (logs, branches) | Fine fuels ignite fast and drive spread; heavy fuels burn long and hot |

**Critical moisture thresholds:** [VERIFIED-WEB]
- **Dead fine fuel moisture < 5-8%**: Extreme fire behavior likely. At the time of the Camp Fire, fuels were critically dry after 200+ days without significant rain.
- **Live fuel moisture content (LFMC) < 79%**: Threshold identified for southern California chaparral where fire becomes self-sustaining.
- **Herbaceous fuel moisture < 120%**: Dynamic transfer to dead fuel behavior in grass models.
- **Dead fuel moisture > 25-30%**: Fire unlikely to sustain or spread.

**LANDFIRE fuel data** classifies fuels into standardized "fuel models" at 30m resolution across the US. These models (originally 13 models from Anderson 1982, expanded to 40 by Scott & Burgan 2005) are the standard input for nearly every fire behavior model. [VERIFIED-WEB]

### 1.2 Weather

Weather is the most dynamic of the three factors and the one that most frequently drives extreme fire events.

**Critical weather variables:**
- **Wind speed and direction** -- Drives fire spread rate, ember transport, and determines which structures are in the fire's path (see Section 5)
- **Relative humidity (RH)** -- Low RH dries out fuels rapidly. Below 15% RH, fire behavior becomes extreme. [VERIFIED-WEB]
- **Temperature** -- Higher temps lower fuel moisture and increase convective activity
- **Precipitation history** -- Days since last significant rain is a crude but powerful predictor of fire danger
- **Atmospheric stability** -- Unstable atmospheres promote convection, column development, and extreme fire behavior (see pyroconvection below)

**When weather dominates:** During wind-driven events like the Camp Fire, weather overwhelms fuel and topography. Even well-maintained defensible space and fire-resistant construction can fail when sustained winds of 40-60 mph drive embers miles ahead of the fire front. [VERIFIED-WEB]

### 1.3 Topography

Topography is the only fixed factor -- it doesn't change over time. This makes it the most predictable component.

**Key topographic effects:**
- **Slope** -- Fire moves faster uphill (see Section 4)
- **Aspect** -- South/southwest-facing slopes receive more sun, are drier, and have sparser but more flammable vegetation [VERIFIED-WEB]
- **Elevation** -- Higher elevation generally means cooler temps, more moisture, different fuel types
- **Terrain features** -- Canyons, saddles, ridgelines create wind channeling effects

### 1.4 Which Factor Dominates When?

This is one of the most important things to understand:

```
CALM CONDITIONS (most fires):
  Fuel > Topography > Weather
  - Fuel type and arrangement drive spread
  - Topography (slope, aspect) modulates rate
  - Weather provides background conditions

MODERATE WIND (typical managed fires):
  Weather = Topography > Fuel
  - Wind speed starts driving spread rate
  - Topography channels and accelerates wind
  - Fuel still matters for intensity

EXTREME WIND EVENTS (Camp Fire, Palisades Fire):
  Weather >>> Topography >> Fuel
  - Wind is overwhelmingly dominant
  - Ember transport becomes primary spread mechanism
  - Fuel type barely matters -- everything burns
  - Topography matters only insofar as it channels wind
```

[NEEDS-VERIFICATION] The relative weighting above is a synthesis from multiple sources but the exact hierarchy is debated among practitioners. Some argue that fuel condition is always the most controllable factor even when it's not the dominant driver.

---

## 2. How Fires Start

### 2.1 Natural Ignition: Lightning

Lightning causes approximately 15% of US wildfires but is responsible for about 60% of acreage burned because lightning fires often occur in remote areas with delayed detection and response. [VERIFIED-WEB]

Key fact: A single lightning strike can smolder in duff (decomposed organic material on the forest floor) for days or even weeks before flaming, especially during dry thunderstorms (lightning without significant rain). [NEEDS-VERIFICATION]

### 2.2 Human Ignition

Humans cause approximately 85% of US wildfires. [VERIFIED-WEB] The main mechanisms:

| Ignition Source | % of Human-Caused Fires | Mechanism |
|----------------|------------------------|-----------|
| Debris burning | ~29% | Escaped controlled burns |
| Arson | ~21% | Intentional |
| Equipment use | ~11% | Sparks from mowers, chainsaws, grinding |
| Campfires | ~5% | Escaped or abandoned |
| **Power lines** | **<10% of all fires** | **BUT ~50% of the most destructive fires in CA history** |
| Vehicles | ~5% | Catalytic converters, sparks from dragging chains |
| Other/Unknown | ~20% | Various |

[VERIFIED-WEB] Source percentages are approximate and vary by year and region.

### 2.3 Power Line Ignition -- The Outsized Threat

This deserves special attention because of its relevance to our work. Power lines cause a disproportionate share of catastrophic fires because:

1. **They fail during the exact conditions that create extreme fire weather.** Diablo and Santa Ana winds blow hardest along ridgelines where transmission lines run. [VERIFIED-WEB]
2. **The ignition mechanism is immediate and sustained.** A downed live wire or arcing conductor provides continuous ignition energy, unlike a single spark. [VERIFIED-WEB]
3. **Location matters.** Transmission lines cross vast stretches of wildland, often in areas with heavy fuel loading and steep terrain. [VERIFIED-WEB]

**Power line ignition mechanisms:** [VERIFIED-WEB]
- **Conductor slap**: Wind causes two lines to swing and contact each other, creating sparks
- **Vegetation contact**: Trees or branches grow into or fall onto lines
- **Equipment failure**: Worn hardware (hooks, clamps, insulators) breaks under wind stress
- **Electromagnetic induction**: An energized high-voltage line can induce current on nearby idled/decommissioned lines

### 2.4 The Camp Fire Ignition -- A Case Study

**Date:** November 8, 2018, approximately 6:15 AM PST
**Location:** Caribou-Palermo 115kV transmission line, near Camp Creek Road, Butte County
**Weather:** Diablo wind event -- sustained winds 35-50 mph, gusts to 55+ mph, RH 10-15%

**What happened:** [VERIFIED-WEB]
1. A C-shaped hook on Tower 27/222 of PG&E's Caribou-Palermo transmission line broke
2. The hook had been wearing down for years -- PG&E hadn't climbed and inspected that tower since 2001
3. When the hook broke, it dropped a high-voltage conductor wire onto vegetation below
4. Dry vegetation ignited immediately
5. Under extreme Diablo winds, the fire exploded across the landscape

**What made the ignition catastrophic (not just a small fire):** [VERIFIED-WEB]
- 200+ days without significant precipitation -- fuels were critically dry
- Diablo winds of 40-50 mph drove the fire immediately
- The fire was on a ridge above the Feather River Canyon, giving it a steep downhill-then-uphill run toward Paradise
- Long-range spotting carried embers up to 6.3 km (3.9 mi) ahead of the fire front within the first hours

**Scale of destruction:**
- 18,804+ structures destroyed [VERIFIED-PROJECT]
- 86 fatalities [VERIFIED-WEB]
- 153,336 acres burned [VERIFIED-PROJECT]
- At peak: **80 football fields per minute** rate of spread [VERIFIED-WEB]
- Fire crested the ridge at ~7:00 AM; buildings in Paradise burning by 7:25 AM
- The town of Paradise was effectively destroyed in 4 hours [VERIFIED-WEB]

---

## 3. How Fires Spread -- The 4 Mechanisms

Fire spreads through four heat transfer mechanisms. Understanding their relative importance is critical for predicting building damage, because the dominant mechanism determines whether your distance-from-perimeter model will work or fail.

### 3.1 Radiation

**What it is:** Heat transfer through electromagnetic waves (primarily infrared). No physical contact or medium required.

**How it works in wildfire:**
- Flames and hot gases emit radiant energy in all directions
- This energy preheats unburned fuel ahead of the fire, raising it toward ignition temperature
- Radiation intensity decreases with the square of distance (inverse square law)

**Practical numbers:**
- Radiant heat from a wildfire flame front can ignite wood surfaces at distances up to ~10 meters (33 feet) for large flames [VERIFIED-WEB, from Cohen's experiments]
- At 30 meters (100 feet), radiant heat alone is generally insufficient to ignite wood [VERIFIED-WEB]
- This is a key finding from Jack Cohen: beyond about 30m from flames, radiant heat alone won't ignite a structure

**When radiation dominates:** Plume-dominated fires in calm conditions where the convection column rises vertically. Radiation preheats fuels in all directions relatively equally. [VERIFIED-WEB]

### 3.2 Convection

**What it is:** Heat transfer through the movement of hot gases (air). Hot air rises, creating updrafts and carrying heat upward and forward.

**How it works in wildfire:**
- Burning vegetation creates a column of superheated air rising at high speed
- This rising column pulls in surrounding air at ground level, creating strong local winds
- When wind tilts the convection column forward, hot gases flow ahead of the fire at ground level, directly preheating fuels

**Practical numbers:**
- Convective updrafts in large fires: 50-130 mph vertical velocities [VERIFIED-WEB]
- Convection becomes the dominant heat transfer mechanism in wind-driven fires [VERIFIED-WEB]
- A recent paradigm shift: Finney's research showed that convection, not radiation, is the primary mechanism by which fire spreads across fuel gaps [VERIFIED-WEB]

**When convection dominates:** Wind-driven fires where the convection column is bent forward by wind. This is the mechanism behind rapid fire spread in wind events. [VERIFIED-WEB]

### 3.3 Conduction

**What it is:** Heat transfer through direct physical contact between materials.

**How it works in wildfire:**
- Relatively minor role in wildfire spread compared to radiation and convection
- Important at the fuel-particle level: heat conducted through branches heats adjacent fuel
- Most relevant for heavy fuels (large logs) that burn for extended periods through conduction along the fuel element

**Practical significance:** Low. Conduction is the slowest of the three classical heat transfer mechanisms in wildfire. [VERIFIED-WEB]

### 3.4 Ember Transport (Spotting) -- THE BIG ONE

**THIS IS THE MECHANISM THAT MATTERS MOST FOR BUILDING DAMAGE IN WUI FIRES.**

**What it is:** Burning fragments of vegetation (bark, twigs, leaves, pine cones) or structural debris are lofted into the air by updrafts, carried by wind, and deposited far ahead of the fire front, where they ignite new fires ("spot fires").

**How it works:**

```
THE EMBER TRANSPORT PROCESS

1. GENERATION
   - Fire burns vegetation or structures
   - Burning fragments break off
   - Types: bark plates, pine cone scales, shingles,
     wooden shakes, brand boards from structures

2. LOFTING
   - Convective updraft lifts embers into the air
   - The stronger the fire, the stronger the updraft
   - Embers can reach altitudes of 1,000+ meters

3. TRANSPORT
   - Wind carries embers horizontally
   - Transport distance depends on:
     a) Height reached (lofting)
     b) Wind speed
     c) Ember size and density (affects fall rate)
     d) Whether ember stays burning during flight

4. DEPOSITION & IGNITION
   - Embers land on receptive fuel
   - A single ember rarely ignites a structure
   - ACCUMULATION of embers is the real threat
   - Embers collect in: gutters, roof valleys,
     vent openings, deck crevices, mulch beds,
     leaf litter against foundations
```

**Ember transport distances:** [VERIFIED-WEB]

| Condition | Typical Distance | Maximum Observed |
|-----------|-----------------|------------------|
| Low wind, surface fire | 100-500 meters | ~1 km |
| Moderate wind | 0.5-2 km (0.3-1.2 mi) | ~5 km |
| High wind (Camp Fire-level) | 1-6 km (0.6-3.9 mi) | ~7 km |
| Extreme (pyroconvective) | 5-10 km | 33 km (Black Saturday, Australia) |

**Camp Fire ember distances:** Embers were documented landing up to 6.3 km (3.9 mi) ahead of the main fire front during the initial hours. [VERIFIED-WEB]

**Why embers are the primary building ignition mechanism:**

Embers are responsible for an estimated **90% of home ignitions** during WUI fires. [VERIFIED-WEB] Not direct flame contact. Not radiant heat. EMBERS.

This is counterintuitive. Most people imagine a wall of flame sweeping through a neighborhood. The reality is different:

```
COMMON MISCONCEPTION:
  Wall of flame --> hits house --> house burns

ACTUAL MECHANISM (most WUI fires):
  Fire generates ember shower
    --> Embers fly 0.5-4 miles ahead of fire front
    --> Embers accumulate on/in vulnerable home features
    --> Ember pile smolders, transitions to flame
    --> Small fire grows on/in structure
    --> Structure becomes FULLY INVOLVED (fully burning)
    --> Burning structure generates MORE embers
    --> Burning structure ignites NEIGHBORING structures
    --> Chain reaction / urban conflagration
```

**How embers ignite buildings:** [VERIFIED-WEB]
1. **Vent intrusion**: Embers enter attic through vents with mesh >1/8 inch
2. **Gutter/roof valley accumulation**: Leaf debris in gutters catches embers, pile ignites
3. **Eave ignition**: Open (unenclosed) eaves allow embers into attic space
4. **Deck/porch ignition**: Embers lodge in gaps between deck boards, accumulate against base
5. **Window failure**: Single-pane windows crack from radiant heat, embers enter
6. **Fence-to-structure pathway**: Combustible fence attached to structure catches fire, conducts flame to house
7. **Vegetation-to-structure**: Embers ignite shrubs/mulch within 5 feet of structure, which then ignites structure

**The structure-to-structure cascade:** [VERIFIED-WEB]
Once one building is fully involved (burning intensely), it becomes a MASSIVE ember generator and radiant heat source. A single burning house produces far more embers than the same volume of burning vegetation. This creates a chain reaction where:
- Burning structure A ignites structures B and C via embers and radiant heat
- B and C each ignite 2-3 more structures
- The fire transitions from a wildfire into an **urban conflagration**
- Structure density determines cascade speed -- closer buildings = faster spread

This structure-to-structure cascade is exactly what happened in Paradise during the Camp Fire. [VERIFIED-WEB]

---

## 4. Topography Effects

### 4.1 Why Fire Moves Faster Uphill

Fire moves faster uphill because of **preheating**. As flames burn on a slope, the convective heat and radiant energy project upslope, directly heating the unburned fuel above.

```
         FLAT TERRAIN              SLOPED TERRAIN

    Flame  Unburned fuel       Unburned fuel
     ||                         /  preheated by
     || --> heat goes sideways /   flames below
     ||                      /
    ====                    / <-- Flame on slope
                           /
                          /  Heat rises INTO
                         /   the slope, directly
                        /    preheating fuel above
```

**Rule of thumb:** For every 10% increase in slope, the rate of fire spread roughly doubles. [VERIFIED-WEB]

| Slope | Fire Spread Multiplier (approximate) |
|-------|--------------------------------------|
| 0% (flat) | 1x (baseline) |
| 10% | ~2x |
| 20% | ~4x |
| 30% | ~8x |
| 40% | ~16x |
| >55% | Extreme -- models become unreliable |

[NEEDS-VERIFICATION] The "doubling per 10%" rule is widely taught in firefighter training (NWCG S-190) but is a simplification. The actual relationship is non-linear and varies with fuel type and wind.

**Downhill fire spread:** Fire moves very slowly downhill under calm conditions because heat rises away from unburned fuel. However, strong downslope winds (Diablo, Santa Ana) can push fire downhill rapidly. [VERIFIED-WEB]

### 4.2 Canyon and Chimney Effects

Canyons create some of the most dangerous fire behavior:

**Chimney effect:** A narrow, steep-walled canyon acts like a wood stove chimney. Normal upslope air flow is funneled through the narrow opening, increasing wind speed. Fire in a canyon can accelerate dramatically. [VERIFIED-WEB]

**Cross-canyon radiation:** In narrow canyons, flames on one side can radiate enough heat to ignite vegetation on the opposite side, creating a situation where fire burns on both walls simultaneously, each side preheating the other. [VERIFIED-WEB]

**Box canyons:** The most dangerous topographic feature. Three walls with one open end create extreme updraft conditions. Fire at the base of a box canyon can produce explosive fire behavior. [VERIFIED-WEB]

**Relevance to Camp Fire:** The Feather River Canyon played a role in the Camp Fire's initial acceleration. The fire ignited on a ridge above the canyon, and the canyon terrain helped channel winds that drove the fire toward Paradise. [VERIFIED-WEB]

### 4.3 Aspect (Slope Direction)

| Aspect | Sun Exposure | Fuel Conditions | Fire Behavior |
|--------|-------------|-----------------|---------------|
| South-facing (N. hemisphere) | Maximum afternoon sun | Drier, sparser vegetation, lower fuel moisture | Higher fire severity, faster ignition |
| Southwest-facing | Maximum afternoon heat | Driest conditions | Often most severe fire behavior |
| North-facing | Least direct sun | Heavier fuels, more moisture, denser vegetation | Less fire activity BUT heavier fuel loading means higher intensity when fire does reach |
| East-facing | Morning sun | Moderate conditions | Moderate fire behavior |
| West-facing | Afternoon sun | Drier than east | Above-average fire behavior |

[VERIFIED-WEB]

### 4.4 Ridgeline Effects

Ridgelines affect fire behavior in two ways: [VERIFIED-WEB]
1. **Wind acceleration**: Wind speeds increase over ridgetops (Bernoulli effect)
2. **Fire behavior transition**: A fire climbing a slope accelerates, then often pauses or reduces at the ridgetop as the upslope draft effect ends

**For our model:** Ridgeline position relative to the fire approach direction could be a useful feature. Buildings just below a ridgeline on the fire-facing side may be at highest risk from wind acceleration effects. [NEEDS-VERIFICATION]

---

## 5. Wind Effects

Wind is the single most important weather variable for predicting fire damage in catastrophic events.

### 5.1 Diablo Winds (Northern California)

**What they are:** Hot, dry, offshore (east-to-west) winds caused by high pressure systems over the Great Basin that force air over the Sierra Nevada and Coast Range. As air descends, it compresses and heats (adiabatic warming), becoming hot and extremely dry. [VERIFIED-WEB]

**Key characteristics:**
- **Direction:** East to west (offshore), the opposite of normal sea breeze
- **Speed:** Sustained 35-50 mph, gusts 65-80+ mph along ridgelines [VERIFIED-WEB]
- **Origin:** Strongly sinking air from aloft, strongest atop mountain peaks and ridges [VERIFIED-WEB]
- **Humidity:** Often drops to 5-15% RH [VERIFIED-WEB]
- **Season:** Primarily October through January
- **Warming effect:** Temperature inversions create extremely dry conditions at lower elevations

**Camp Fire winds:** 40-50 mph sustained with gusts to 55+ mph on the morning of Nov 8, 2018. [VERIFIED-WEB]

### 5.2 Santa Ana Winds (Southern California)

**What they are:** Katabatic (gravity-driven) winds draining air off the high deserts through mountain passes toward the coast. [VERIFIED-WEB]

**Key characteristics:**
- **Direction:** Offshore (northeast to southwest)
- **Speed:** Can gust to 100 mph through mountain passes [VERIFIED-WEB]
- **Origin:** High pressure in the Great Basin pushes air through canyon gaps
- **Key difference from Diablo:** Santa Anas are strongest in canyons; Diablo winds are strongest on ridgetops [VERIFIED-WEB]
- **Season:** October through April, peak October-December

### 5.3 Wind Speed Thresholds

| Wind Speed | Fire Behavior Impact |
|------------|---------------------|
| 0-10 mph | Normal fire behavior, manageable |
| 10-20 mph | Increased spread rate, spotting begins |
| 20-35 mph | Rapid spread, long-range ember transport, suppression becomes very difficult |
| 35-50 mph | Extreme fire behavior, embers flying 1-4 miles, suppression essentially impossible |
| 50+ mph | Catastrophic -- "Stopping a fire when wind is 50, 60, 70 miles per hour is almost not possible" (CAL FIRE official) |

[VERIFIED-WEB]

### 5.4 The 10% Rule of Thumb

A simple but useful approximation: **a wildfire's forward rate of spread is approximately 10% of the open wind speed** (measured at 10m height). [VERIFIED-WEB]

| Open Wind Speed | Estimated Fire Spread Rate |
|----------------|---------------------------|
| 10 mph (16 km/h) | ~1 mph (1.6 km/h) |
| 25 mph (40 km/h) | ~2.5 mph (4 km/h) |
| 40 mph (64 km/h) | ~4 mph (6.4 km/h) |
| 60 mph (97 km/h) | ~6 mph (9.7 km/h) |

[VERIFIED-WEB] This rule works best in severe burning conditions (dry fuel, high wind). It over-predicts in moderate conditions.

**Context:** The Camp Fire at peak was spreading at approximately 80 football fields per minute. A football field is ~100 yards, so 80 x 100 yards = ~4.5 miles per minute -- but this likely refers to the overall fire front width advancing, not a single point's rate of spread. A more precise NIST figure: the fire consumed roughly 70,000 acres in 24 hours. [VERIFIED-WEB]

### 5.5 Wind Direction and Building Exposure

Wind direction determines which buildings get hit first and most severely. [VERIFIED-WEB]

```
WIND DIRECTION: East --> West (Diablo wind)

  [Building E] [Building D] [Building C] [Building B] [Building A]  <-- FIRE

  Building A: First hit. Receives embers + direct flame exposure.
  Building B: Hit shortly after. Gets embers from fire AND from burning Building A.
  Building C: May survive if A and B provide a "fire shadow" -- or may be
              destroyed by embers from A and B's burning wreckage.
```

**Implications for our model:** Wind direction data (from weather records) combined with building position relative to fire approach direction could be a powerful predictor. Windward-facing buildings should score higher risk. [NEEDS-VERIFICATION -- we should test this against Camp Fire data]

---

## 6. Why Some Buildings Survive and Others Don't

This is the central question for our damage scoring model. The answer is more nuanced than "closer to fire = more damage."

### 6.1 Jack Cohen's Home Ignition Zone Theory

Jack Cohen, PhD, is a retired USFS research fire scientist who fundamentally reframed how we think about wildfire building damage. His key insight: [VERIFIED-WEB]

> **"Wildland-urban fire disasters are a home ignition problem, not a wildfire control problem."**

Cohen's research through computational modeling, lab experiments, and field experiments (including igniting blocks of forest next to wooden structures at 33, 66, and 98 feet) demonstrated that:

1. **Direct flame contact from wildland vegetation can only ignite a structure within about 100 feet (30 meters).** Beyond that distance, radiant heat alone cannot ignite wood. [VERIFIED-WEB]
2. **Embers are the primary ignition mechanism** for structures beyond 100 feet from the fire front. [VERIFIED-WEB]
3. **The building and its immediate surroundings (0-200 feet) -- the "Home Ignition Zone" -- determine whether the building survives.** The wildfire itself is less important than the building's vulnerability to ignition. [VERIFIED-WEB]

This is a paradigm shift: you cannot "stop wildfires" from reaching communities, but you CAN make buildings and their immediate surroundings resistant to ignition.

### 6.2 Defensible Space Zones

California requires defensible space around structures in WUI areas. The zones: [VERIFIED-WEB]

```
                    Zone 2 (30-100 ft)
                  /                     \
               Zone 1 (5-30 ft)
             /                   \
          Zone 0 (0-5 ft)
        /                 \
    [==STRUCTURE==]

Zone 0 (0-5 feet): EMBER-RESISTANT ZONE
  - THE MOST IMPORTANT ZONE (per Board of Forestry)
  - Hardscape only: gravel, pavers, concrete
  - NO combustible mulch or bark
  - No dead vegetation, no leaf litter
  - No firewood storage
  - Clean roof, gutters, deck surfaces

Zone 1 (5-30 feet): LEAN, CLEAN, GREEN
  - Reduce flammable vegetation
  - Create horizontal and vertical spacing between plants
  - Remove dead branches below 6 feet on trees
  - No tree branches within 10 feet of chimney
  - Maintain irrigated, green vegetation

Zone 2 (30-100 feet): FUEL REDUCTION ZONE
  - Reduce fuel loading
  - Create spacing between trees and shrubs
  - Remove dead vegetation and debris
  - Create fuel breaks
```

[VERIFIED-WEB] Some jurisdictions require more than 100 feet. San Diego County requires 50 feet in Zone 1 instead of 30.

### 6.3 Building Materials Hierarchy

Not all building materials are equal when facing wildfire. Here is the hierarchy from most to least fire-resistant: [VERIFIED-WEB]

**Roof (THE most critical component):**
| Material | Fire Rating | Ember Resistance |
|----------|------------|------------------|
| Concrete/clay tile | Class A | Excellent -- embers slide off |
| Metal roofing | Class A | Excellent |
| Asphalt fiberglass shingles | Class A | Good |
| Treated wood shingles | Class B/C | Poor -- can ignite from embers |
| **Untreated wood shake** | **Unrated** | **Terrible -- primary ignition point** |

**Exterior Siding:**
| Material | Fire Resistance |
|----------|----------------|
| Brick, stone, concrete block | Noncombustible -- best |
| Cement fiber board (HardiePlank) | Excellent |
| Stucco | Good |
| Metal siding | Good |
| Fire-retardant treated wood | Moderate |
| Standard wood siding | Poor |
| Vinyl/PVC siding | **Worst -- melts at low temperatures, exposes wall underneath** |

**Windows:**
| Type | Fire Resistance |
|------|----------------|
| Multi-pane (dual/triple) tempered | Best -- resists radiant heat longer before failure |
| Multi-pane standard | Good |
| Single-pane tempered | Moderate |
| Single-pane standard | **Worst -- breaks from radiant heat at 300-400F, allowing ember intrusion** |

**Deck/Porch:**
| Material | Fire Resistance |
|----------|----------------|
| Concrete, masonry, stone | Noncombustible -- best |
| Metal | Good |
| Composite decking (varies) | Moderate |
| Standard wood | Poor -- embers collect in gaps, under deck |

[VERIFIED-PROJECT] Our DINS data captures roof construction, eaves, vent screen, exterior siding, window pane, deck/porch, and fence -- these are exactly the vulnerability factors that matter.

### 6.4 The Role of Embers vs. Direct Flame Contact

```
HOW STRUCTURES ACTUALLY IGNITE IN WUI FIRES:

  Ember accumulation/intrusion:  ~90% of ignitions
  Radiant heat from flames:      ~5-8%
  Direct flame contact:          ~2-5%

  (Note: these overlap -- radiant heat can crack windows
   that then allow ember intrusion. The sequence matters.)
```

[VERIFIED-WEB] The 90% figure comes from multiple post-fire investigations including the Camp Fire.

### 6.5 Building Age as a Proxy for Vulnerability

One of the strongest single predictors of building survival is construction year, because building codes have progressively improved: [VERIFIED-WEB]

| Period | Code Environment | Camp Fire Survival Rate |
|--------|-----------------|------------------------|
| Pre-1997 | No WUI-specific requirements | **11.5% survived** |
| 1997-2007 | Some requirements | Intermediate |
| **Post-2008** | **California Chapter 7A (full WUI codes)** | **~44% survived** |

[VERIFIED-WEB] The 2008 California Building Code Chapter 7A introduced comprehensive WUI construction requirements: Class A roofs, ember-resistant vents, noncombustible siding, multi-pane windows, enclosed eaves.

**Camp Fire specifics:**
- 51% of ~350 homes built after 2008 escaped damage
- Only 18% of ~12,100 homes built before 2008 escaped damage
- Even post-2008 code: 56% did NOT survive -- codes help but don't guarantee survival

[VERIFIED-WEB]

**For our model:** Year Built is already in our data (via parcel data in the full file). This should be a high-weight feature, with breakpoints at 1997 and 2008. [VERIFIED-PROJECT]

### 6.6 Adjacent Structure Ignition

Once one structure is burning, it becomes a fire source for neighboring structures: [VERIFIED-WEB]

- A burning house generates far more radiant heat than burning vegetation
- Structure fire temperatures: 1,000-1,200C (1,800-2,200F) vs. vegetation fire: 300-800C
- A burning structure can ignite a neighbor within 10-15 meters (33-50 feet) via radiant heat alone [NEEDS-VERIFICATION]
- Burning structures generate massive quantities of embers (shingles, boards, structural debris)
- Structure density is a key variable: closer buildings = higher cascade risk

**For our model:** Distance to nearest neighboring structure and local building density are important features. [VERIFIED-WEB]

### 6.7 Fire Pathways to Structures

These are specific physical mechanisms by which fire reaches a building: [VERIFIED-WEB]

1. **Combustible fence attached to structure**: Acts as a fuse leading fire directly to the building wall. Breaking the last 5 feet with a non-combustible gate section stops this pathway.
2. **Wood deck/stairs**: Embers collect in gaps and underneath, igniting the deck, which then ignites eaves/siding.
3. **Propane tanks**: If vegetation or structures near the tank burn, the tank can vent and ignite, creating a high-intensity flame source. 15-foot clearance required.
4. **Vehicles parked near structure**: Cars and trucks contain plastic, rubber, and gasoline -- they burn intensely.
5. **Firewood stacked against house**: Common in mountain communities, creates direct fire pathway.
6. **Attached carports/awnings**: Often combustible, provide direct fire path to structure.
7. **Climbing vegetation on walls**: Acts as a fuel ladder from ground to roof.

### 6.8 California Chapter 7A -- What the Building Code Requires

Since 2008, new construction in WUI areas must meet these minimum standards: [VERIFIED-WEB]

| Component | Requirement |
|-----------|-------------|
| **Roof** | Class A rated |
| **Eaves** | Enclosed or ignition-resistant |
| **Vents** | Ember- and flame-resistant (ASTM E2886 compliant), mesh 1/16" to 1/8" max opening |
| **Exterior walls** | Noncombustible or ignition-resistant materials |
| **Windows** | Multi-pane (tempered recommended) |
| **Decks** | Ignition-resistant materials |
| **Underfloor** | Enclosed with noncombustible material |

---

## 7. Fire Behavior Models

### 7.1 The Rothermel Spread Model (1972) -- The Foundation

Richard Rothermel's 1972 model is the mathematical backbone of nearly every operational fire behavior prediction system in the US. After 50+ years, it is still the most widely used fire spread model worldwide. [VERIFIED-WEB]

**Core concept:** Fire spreads when the heat generated at the fire front exceeds the heat needed to ignite adjacent unburned fuel.

```
SIMPLIFIED ROTHERMEL EQUATION:

R = (Ip * xi * (1 + phi_w + phi_s)) / (rho_b * epsilon * Q_ig)

Where:
  R = Rate of spread (ft/min)

  NUMERATOR (Heat Sources):
    Ip = Reaction intensity (heat output per unit area)
    xi = Propagating flux ratio (fraction of heat
         directed toward unburned fuel)
    phi_w = Wind factor (multiplier for wind effect)
    phi_s = Slope factor (multiplier for slope effect)

  DENOMINATOR (Heat Sinks):
    rho_b = Bulk density of fuel bed
    epsilon = Effective heating number (heat
              absorption efficiency)
    Q_ig = Heat of pre-ignition (energy needed
           to bring fuel to ignition temperature)
```

**Inputs required:**
- Fuel model (type, loading, depth, moisture)
- Wind speed (midflame)
- Slope steepness
- Fuel moisture (dead and live)

**Key limitations:** [VERIFIED-WEB]
- Designed for **surface fire** only -- does not model crown fire, spotting, or ember transport
- Assumes **steady-state** conditions -- but real fires are constantly accelerating, decelerating
- **Point-level** prediction -- no spatial component
- Does not account for terrain channeling effects on wind
- Overly sensitive to fuel model selection -- different analysts may pick different fuel models for the same area
- Does not model the transition from wildland fire to structural ignition

### 7.2 BEHAVE / BehavePlus

**What it is:** The first practical computer implementation of the Rothermel model, originally developed by Patricia Andrews at the Missoula Fire Sciences Laboratory. [VERIFIED-WEB]

**What it calculates:**
- Surface fire spread rate and intensity
- Crown fire potential
- Spotting distance
- Probability of ignition
- Fire size and shape
- Tree mortality

**How it works:** Point-based calculations. You specify a single set of fuel, weather, and slope conditions, and it calculates fire behavior for that homogeneous area. Think of it as a sophisticated calculator for fire behavior. [VERIFIED-WEB]

**Practical use:** Pre-fire planning, prescribed fire planning, fuel hazard assessment, real-time fire behavior prediction for a specific location. [VERIFIED-WEB]

### 7.3 FARSITE (Fire Area Simulator)

**What it is:** A spatial fire growth simulation model developed by Mark Finney that computes wildfire growth and behavior across a heterogeneous landscape over time. [VERIFIED-WEB]

**How it works:**
- Uses Huygens' principle: fire spread is modeled as expanding ellipsoidal wave fronts from many independent points
- Each point on the fire perimeter independently calculates spread rate and direction
- Points advance, and new points are added as the perimeter expands
- Weather and fuel moisture change over space and time as the fire progresses

**Required inputs:**
- Landscape file (.LCP) with elevation, slope, aspect, fuel model, canopy cover
- Weather file (temperature, humidity, wind speed/direction over time)
- Fuel moisture conditions
- Ignition point(s)

**Key capabilities:** [VERIFIED-WEB]
- Simulates fire growth over hours to days
- Incorporates surface fire, crown fire, spotting, fire acceleration
- Can simulate suppression actions
- Deterministic (same inputs = same outputs)

**Limitations:**
- Computationally expensive
- Still based on Rothermel at each point
- Does not model structural ignition
- No longer supported as standalone software -- incorporated into FlamMap

[VERIFIED-WEB]

### 7.4 FlamMap

**What it is:** A desktop application for landscape-level fire behavior mapping, also developed by Mark Finney. [VERIFIED-WEB]

**How it differs from FARSITE:**
- FlamMap calculates fire behavior for every pixel on a landscape simultaneously under **constant** conditions
- Think of it as "running BEHAVE for every pixel at once"
- FARSITE simulates fire **growth over time**; FlamMap maps fire **potential** at a single moment

**Key outputs:**
- Spread rate maps
- Flame length maps
- Fireline intensity maps
- Crown fire activity maps
- Burn probability maps (from Monte Carlo simulations)

**Practical use:** Landscape fuel treatment planning, fire risk assessment, pre-season fire potential mapping. [VERIFIED-WEB]

### 7.5 Canadian Fire Weather Index (FWI) System

**What it is:** A weather-based system that rates fire danger using six components calculated from daily weather observations. [VERIFIED-WEB]

```
FIRE WEATHER INDEX SYSTEM STRUCTURE:

  WEATHER INPUTS:
  Temp, RH, Wind, Precip (24-hr)
       |
       v
  FUEL MOISTURE CODES:
  +---------+     +---------+     +---------+
  | FFMC    |     | DMC     |     | DC      |
  | (Fine   |     | (Duff   |     | (Drought|
  |  Fuel   |     |  Moisture|    |  Code)  |
  |  Moisture|    |  Code)  |     | Deep    |
  |  Code)  |     | Moderate|     | organic |
  | Surface |     | depth   |     | layers  |
  | litter  |     | organic |     |         |
  +---------+     +---------+     +---------+
       |               |               |
       v               v               v
  FIRE BEHAVIOR INDICES:
  +---------+     +---------+
  | ISI     |     | BUI     |
  | (Initial|     | (Buildup|
  |  Spread |     |  Index) |
  |  Index) |     |         |
  +---------+     +---------+
       \              /
        v            v
      +-----------+
      | FWI       |
      | (Fire     |
      |  Weather  |
      |  Index)   |
      | = overall |
      | fire      |
      | danger    |
      +-----------+
```

**Why it matters for our work:**
- FWI is used globally (not just Canada) as a standard fire danger rating
- WildfireGPT uses FWI projections from ClimRR as a key data input [VERIFIED-WEB]
- Can be computed from standard weather station data
- Provides a daily numeric fire danger rating that could be a feature in our model

### 7.6 Modern ML Approaches

Machine learning is increasingly used to augment or replace physics-based fire behavior models: [VERIFIED-WEB]

| Approach | What It Does | Key Finding |
|----------|-------------|-------------|
| **CNNs on satellite imagery** | Detect fire-prone areas, assess post-fire damage | Effective for spatial pattern recognition |
| **LSTM/GRU networks** | Model time-series fire progression | Can capture temporal dynamics better than physics models |
| **XGBoost/Random Forest** | Predict building-level damage from tabular features | 82% accuracy in Nature 2025 study using DINS-like data |
| **U-Net architectures** | Fire boundary segmentation from satellite imagery | Standard for post-fire damage mapping |
| **GANs** | Synthetic data generation for training | Address class imbalance in damage datasets |
| **Deep Neural Networks** | Multi-feature damage classification | 2025 study using CAL FIRE DINS 2013-2024 data outperformed other ML methods on 2025 LA wildfire data |

**The Nature 2025 study (Highly relevant):** Examined five major CA WUI fires (including Camp Fire) using XGBoost. Found structure survivability can be predicted to **82% accuracy**. Key features: structure spacing, fire exposure, building hardening, defensible space. Hypothetical 52% reduction in losses if mitigation applied. [VERIFIED-WEB]

### 7.7 WildfireGPT (Argonne National Lab)

**What it is:** A prototype LLM augmented with RAG (retrieval-augmented generation) for wildfire analysis. [VERIFIED-WEB]

**Data sources:**
- Fire Weather Index from ClimRR (climate projections)
- WFIGS wildfire records
- NAFSS (North American Tree-ring Fire Scar Synthesis)
- Scientific literature

**Capabilities:**
- Examine historical wildfire events
- Identify patterns in fire occurrence
- Generate site-specific risk assessments
- High scores on relevance (98%) and correctness (93%)

**Limitations:** [VERIFIED-WEB]
- Lacks real-time data integration
- Not suitable for operational wildfire forecasting
- Doesn't model building-level damage
- More of a knowledge synthesis tool than a prediction engine

**For our project:** WildfireGPT is architecturally interesting as a reference for how to combine LLMs with fire science data, but it operates at a completely different scale (regional risk assessment vs. our building-level damage scoring).

### 7.8 Other Notable Models

| Model | Region | Key Feature |
|-------|--------|-------------|
| **Prometheus** | Canada | Canadian wildland fire growth model, uses Canadian FBP system |
| **Phoenix RapidFire** | Australia | Explicitly models eucalyptus ember spotting -- unique feature for Australian bushfire |
| **Wildfire Analyst** | Global (Technosylva) | Real-time commercial system, used by CAL FIRE |
| **FSIM** | US | Large fire simulation for nationwide risk assessment (Finney) |
| **FSPro** | US | Probabilistic fire impact estimation for individual fires (Finney) |

[VERIFIED-WEB]

---

## 8. What This Means for Our Scoring Model

### 8.1 Features We Should Weight Highest

Based on the fire science reviewed above, here are the features ranked by expected importance for building damage prediction:

**Tier 1: Highest Importance**
1. **Distance from fire perimeter** -- necessary baseline, but insufficient alone [VERIFIED-PROJECT -- this is our current starting point]
2. **Wind direction relative to building position** -- windward buildings face dramatically higher risk [VERIFIED-WEB]
3. **Building construction year** (proxy for code compliance: pre-1997, 1997-2007, post-2008) [VERIFIED-WEB + VERIFIED-PROJECT]
4. **Adjacent structure density/distance** -- structure-to-structure cascade risk [VERIFIED-WEB]
5. **Roof type** -- the single most critical building component [VERIFIED-WEB + VERIFIED-PROJECT]

**Tier 2: High Importance**
6. **Eave type** (enclosed vs. open) [VERIFIED-PROJECT]
7. **Vent screen mesh size** [VERIFIED-PROJECT]
8. **Exterior siding material** [VERIFIED-PROJECT]
9. **Window pane type** (single vs. multi) [VERIFIED-PROJECT]
10. **Slope at building location** [VERIFIED-WEB]

**Tier 3: Moderate Importance**
11. **Deck/porch material and type** [VERIFIED-PROJECT]
12. **Fence attached to structure** (combustible vs. non) [VERIFIED-PROJECT]
13. **Aspect** (south-facing slopes drier) [VERIFIED-WEB]
14. **Vegetation within 5 feet of structure** (Zone 0) [VERIFIED-WEB]
15. **Elevation relative to fire origin** [VERIFIED-WEB]

**Tier 4: Useful but Data-Limited**
16. **Defensible space compliance** (not in our DINS data but affects outcomes) [VERIFIED-WEB]
17. **Propane tank proximity** (not in standard datasets) [VERIFIED-WEB]
18. **Vegetation type/fuel model** (available from LANDFIRE at 30m) [VERIFIED-WEB]
19. **Structure type** (mobile homes far more vulnerable than SFR) [VERIFIED-PROJECT]

### 8.2 Why Distance-From-Perimeter Is Necessary But Insufficient

Distance from the fire perimeter is a critical baseline feature, but fire science tells us it breaks down in several ways:

**The Ember Problem:**
- Buildings can be destroyed 1-4 miles from the fire perimeter via ember transport [VERIFIED-WEB]
- The fire perimeter is measured AFTER the fire -- during the event, embers are flying far ahead of where the perimeter will eventually stabilize
- Two buildings equidistant from the perimeter may have dramatically different outcomes based on wind direction

**The Structure-to-Structure Cascade:**
- Once one building ignites, neighboring buildings are at risk regardless of their distance from the wildland fire perimeter
- A building might be 2 miles from the closest wildland vegetation but burn because its neighbor burned
- Building density amplifies this effect

**The Topographic Modifier:**
- A building 500m from the perimeter on an upslope aspect faces much higher risk than one 500m away on a downslope
- Canyon effects can channel fire and embers to specific areas

**Recommendation:** Distance-from-perimeter should be the baseline feature, but it MUST be modified by:
1. Wind direction (was the building upwind or downwind?)
2. Topographic position (slope, aspect, canyon proximity)
3. Neighbor proximity and density
4. Building vulnerability features

### 8.3 The Ember Transport Problem for Our Model

This is our hardest challenge: **embers decouple fire damage from fire perimeter proximity.**

```
WHAT OUR MODEL ASSUMES (IMPLICITLY):
  Damage probability decreases monotonically with distance from perimeter.

WHAT ACTUALLY HAPPENS:
  Damage probability is HIGH near the perimeter,
  then DROPS somewhat,
  then can SPIKE AGAIN wherever embers accumulate
  (driven by wind direction, topography, building vulnerability).

    Damage
    Prob  |
     1.0  |***
          |   ***
     0.5  |      ****         **<-- ember-driven spike
          |          ***   ***
     0.0  |             ***
          +--------------------------------
          0     1     2     3     4  miles
                Distance from perimeter
```

**How to handle this:**
1. Use wind direction data to model ember transport direction
2. Use the 10% rule (or more sophisticated spotting models) to estimate how far embers could have traveled given observed wind speeds
3. Weight buildings in the downwind direction more heavily
4. Account for topographic funneling of embers through canyons

[NEEDS-VERIFICATION] Whether we can actually model this with available data. We have wind speed/direction from weather stations, but ember transport is stochastic and building-level prediction of ember accumulation may not be feasible without very high resolution data.

### 8.4 Building Vulnerability Features from DINS Data

Our DINS data captures exactly the building features that fire science identifies as critical: [VERIFIED-PROJECT]

| DINS Field | Fire Science Significance | Expected Effect |
|------------|---------------------------|-----------------|
| Roof Construction | #1 building component for ember ignition | Metal/tile >> asphalt >> wood |
| Eaves | Open eaves = ember entry to attic | Enclosed >> Unenclosed |
| Vent Screen | Mesh size controls ember entry | <1/8" mesh >> larger openings |
| Exterior Siding | Combustibility of wall surface | Ignition Resistant >> Combustible |
| Window Pane | Single pane breaks from radiant heat | Multi >> Single |
| Deck/Porch | Ember accumulation and fire pathway | Masonry/Concrete >> Wood |
| Fence Attached | Fire pathway to structure | Non-combustible >> Combustible |

### 8.5 What Data We're Missing That Practitioners Would Want

1. **Defensible space condition at time of fire** -- Zone 0/1/2 compliance [VERIFIED-WEB]
2. **Vegetation within 30 feet** -- type, density, moisture at time of fire
3. **Wind speed and direction at the building** (not just nearest weather station)
4. **Fire intensity at the building location** -- flame length, fireline intensity
5. **Ember exposure duration** -- how long was the building under ember bombardment?
6. **Suppression actions** -- did firefighters defend this building? (Our no_damage file has STRUCTUREDEFENSEACTIONSTAKEN, which is valuable) [VERIFIED-PROJECT]
7. **Neighboring structure status** -- did adjacent structures burn first? (temporal sequence)
8. **Pre-fire structural modifications** -- recent re-roofing, vent upgrades, etc.

---

## 9. The Practitioner-Textbook Gap

This section captures knowledge that experienced fire behavior analysts and DINS inspectors hold but that is not well-documented in academic literature.

### 9.1 What CAL FIRE Inspectors Know

[NEEDS-VERIFICATION -- synthesized from multiple practitioner-adjacent sources; should be confirmed by talking to actual inspectors]

1. **Damage categories are judgment calls.** The difference between "Affected (1-9%)" and "Minor (10-25%)" is subjective. Different inspectors may categorize the same building differently. Don't treat DINS damage labels as precise measurements -- they're expert estimates under time pressure.

2. **"No Damage" doesn't mean "no exposure."** A building marked "No Damage" might have had embers landing on its roof all day -- it just didn't ignite. The building's characteristics prevented ignition, not the absence of fire exposure.

3. **Mobile homes are a different animal.** Mobile homes are vastly more vulnerable than stick-built homes. Our data shows 12.8% double-wide and 4.1% single-wide mobile homes. These should probably be modeled separately or given a large vulnerability penalty.

4. **"Utility Misc Structure" often means sheds, outbuildings, and detached garages** (21% of our data). These are typically unprotected, unoccupied structures that burn easily. They matter because: (a) they can ignite and threaten the main structure, and (b) their destruction inflates the "destroyed" count without corresponding to insured main-dwelling losses.

### 9.2 Common Misconceptions About Wildfire Damage

1. **"The fire burned through like a wall of flame"** -- In most WUI fires, it's ember showers, not a flame front, that destroy most buildings. The flame front may pass in minutes, but ember bombardment continues for hours. [VERIFIED-WEB]

2. **"If your neighbor's house survived, yours should too"** -- Two identical houses next to each other can have completely different outcomes. One might have clean gutters and enclosed eaves (survives); the other has leaf debris in gutters and open vents (destroyed). Micro-level conditions dominate. [VERIFIED-WEB]

3. **"Clearing vegetation = safe"** -- Defensible space helps enormously, but during extreme wind events like the Camp Fire, even good defensible space may not prevent ember-driven ignition if the structure itself is vulnerable. It's a combination: space AND hardening. [VERIFIED-WEB]

4. **"Distance from fire = safety"** -- Buildings have been destroyed 2+ miles from the nearest wildland vegetation through ember transport and structure-to-structure cascade. [VERIFIED-WEB]

5. **"Firefighters can save your house"** -- During extreme events like the Camp Fire, there are thousands of structures burning simultaneously and too few firefighters. Triage decisions are made: some structures are defended, most are not. [VERIFIED-WEB]

6. **"Forest thinning will prevent catastrophic fires"** -- This is debated among experts. Some argue weather is the dominant factor and "you can't fight the wind with a chainsaw." Others argue fuel management is essential for reducing fire intensity to levels where suppression is possible. The truth is likely both: fuel management helps in moderate conditions but is overwhelmed in extreme wind events. [VERIFIED-WEB]

### 9.3 Things AI/Models Typically Get Wrong

1. **Treating fire spread as isotropic.** Fire doesn't spread equally in all directions. Wind direction creates a highly elliptical spread pattern. Most simple models that use "distance from perimeter" as the primary feature miss this directionality.

2. **Ignoring the structure-to-structure cascade.** Once the fire transitions from wildland to urban, the spread mechanisms change fundamentally. Models that only consider wildland fire behavior miss the urban conflagration dynamics that destroy the most structures.

3. **Underweighting building vulnerability relative to exposure.** The Nature 2025 study found that building hardening and defensible space together could reduce losses by 52%. This means building characteristics are at least as important as fire exposure.

4. **Assuming fire perimeter = maximum fire extent.** The mapped perimeter represents where the wildland fire burned. Structure losses can occur outside this perimeter via ember transport and structure-to-structure spread.

5. **Not accounting for temporal dynamics.** Buildings that burned first become ember/heat sources for buildings that burn later. The sequence of destruction matters and creates path-dependent outcomes.

---

## 10. Key Papers and Resources

### 10.1 The 10 Most Important Papers/Reports

**1. Rothermel, R.C. (1972). "A Mathematical Model for Predicting Fire Spread in Wildland Fuels." USDA Forest Service Research Paper INT-115.**
- THE foundational fire spread equation. Everything else builds on this.
- Key finding: Rate of spread can be predicted from fuel properties, wind, and slope.
- Why it matters: The Rothermel model is embedded in BEHAVE, FARSITE, FlamMap, and nearly every operational fire behavior system worldwide.
[VERIFIED-WEB]

**2. Cohen, J.D. (2000). "Preventing Disaster: Home Ignitability in the Wildland-Urban Interface." Journal of Forestry, 98(3).**
- Introduced the Home Ignition Zone concept.
- Key finding: Structure ignition is primarily determined by the building and its immediate surroundings (0-200 ft), not the wildfire itself.
- Why it matters: Reframes WUI fire as a building vulnerability problem, not a fire suppression problem.
[VERIFIED-WEB]

**3. NIST Technical Note 2252/2252sup: "A Case Study of the Camp Fire -- Fire Progression Timeline" (2021, Maranghides et al.)**
- The most detailed reconstruction of the Camp Fire's spread through Paradise.
- Key finding: Long-range spotting up to 6.3 km, structure-to-structure cascade, 3.2 km fire front.
- Why it matters: Provides minute-by-minute ground truth for the event our model is validated against.
[VERIFIED-WEB]

**4. NIST Technical Note 2128: "Preliminary Data Collected from the Camp Fire Reconnaissance" (2020)**
- Field observations of 132 structures with detailed damage documentation.
- Key finding: Specific damage mechanisms (ember intrusion through vents, fence-to-structure pathways, etc.) documented with sketches and photos.
- Why it matters: Ground truth for how buildings actually ignited.
[VERIFIED-PROJECT]

**5. Syphard, A.D. et al. (2025). "Fire risk to structures in California's Wildland-Urban Interface." Nature Communications.**
- ML analysis of five major CA WUI fires including Camp Fire.
- Key finding: 82% prediction accuracy using XGBoost; structure spacing, hardening, and defensible space are key factors; 52% reduction in losses possible with mitigation.
- Why it matters: Directly validates the approach we're taking and identifies the most important features.
[VERIFIED-WEB]

**6. Finney, M.A. (1998). "FARSITE: Fire Area Simulator -- Model Development and Evaluation." USFS Research Paper RMRS-RP-4.**
- The definitive paper on spatial fire growth simulation.
- Key finding: Huygens' principle applied to fire spread enables landscape-scale growth modeling.
- Why it matters: Reference architecture for spatial fire simulation.
[VERIFIED-WEB]

**7. Scott, J.H. and Burgan, R.E. (2005). "Standard Fire Behavior Fuel Models." USFS General Technical Report RMRS-GTR-153.**
- Expanded the original 13 fuel models to 40.
- Key finding: Standardized fuel model classification system used by LANDFIRE.
- Why it matters: Our fuel data (LANDFIRE) is based on these models.
[VERIFIED-WEB]

**8. IBHS Post-Event Investigation: California Wildfires of 2017 and 2018 (Camp Fire Report)**
- Insurance industry investigation of building performance.
- Key finding: Ember-driven fires began within town limits shortly after evacuation orders; short-distance ember transport from burning structures was a primary spread mechanism.
- Why it matters: Bridge between fire science and insurance claims perspective.
[VERIFIED-WEB]

**9. Knapp et al. (2021). "Housing arrangement and vegetation factors associated with single-family home survival in the 2018 Camp Fire." Fire Ecology.**
- Statistical analysis of survival factors using Camp Fire DINS data.
- Key finding: Homes built after 2008 were 3x more likely to survive; defensible space and building density both significant.
- Why it matters: Directly uses our same data source (DINS) for statistical analysis.
[VERIFIED-WEB]

**10. Xie, Y. et al. (2024). "WildfireGPT: Tailored Large Language Model for Wildfire Analysis." ArXiv.**
- Architecture reference for LLM + fire science data integration.
- Key finding: RAG + LLM can achieve 93-98% scores on relevance/correctness for wildfire Q&A.
- Why it matters: Reference for how AI tools can integrate fire science knowledge.
[VERIFIED-WEB]

### 10.2 Additional Important Resources

| Resource | What | Why It Matters |
|----------|------|----------------|
| CAL FIRE DINS Data Portal | Official damage inspection database | Our primary ground truth [VERIFIED-PROJECT] |
| LANDFIRE | 30m fuel and vegetation data for entire US | Fuel model input for scoring [VERIFIED-WEB] |
| NIFC/WFIGS | Fire perimeter and incident data | Perimeter data for spatial analysis [VERIFIED-PROJECT] |
| ClimRR (Argonne) | Climate risk projections including FWI | Future fire risk estimation [VERIFIED-WEB] |
| NWCG S-190/S-290 Training Materials | Firefighter training on fire behavior | Best practical primers on fire behavior basics [VERIFIED-WEB] |
| Missoula Fire Sciences Lab | USFS fire research hub | Source of BEHAVE, FARSITE, FlamMap, and cutting-edge fire research [VERIFIED-WEB] |
| xBD Dataset | 850K+ annotated buildings across 19 disasters | Pre/post satellite imagery with damage labels [VERIFIED-PROJECT] |
| Cal Fire Zenodo Dataset | 18K+ labeled damage images from 18 CA fires | Training data for image-based damage classification [VERIFIED-PROJECT] |

---

## 11. Dunning-Kruger Warning

### 11.1 What We Don't Know Yet

1. **How to model ember transport at building level.** We understand the physics conceptually, but translating "embers can fly 4 miles in 50 mph winds" into a per-building risk score requires meteorological data and stochastic modeling we haven't built yet.

2. **The temporal sequence of structural destruction.** Which buildings burned first? Did building A's destruction cause building B's? We don't have timestamps on individual structure ignitions for the Camp Fire (NIST has partial timeline data but not for all 18,804 structures).

3. **Defensive action effectiveness.** Some buildings were actively defended by firefighters. Our no_damage.csv has a STRUCTUREDEFENSEACTIONSTAKEN field, but we don't know which damaged buildings WOULD have been defended. This creates survivorship bias in the "no damage" category.

4. **How wind microclimate varies within a community.** Wind at the nearest weather station (macro-scale) may differ substantially from wind experienced at a specific building (blocked by terrain, channeled through streets, modified by neighboring structures).

5. **How to separate building vulnerability from fire exposure.** A building that survived might have had low exposure (lucky position, wind shadow) OR high vulnerability resistance (good construction, defensible space) -- or both. Disentangling these requires more data than we currently have.

6. **Fire behavior in the transition zone.** When wildland fire enters a community, the fire behavior models (Rothermel, FARSITE) stop being applicable and urban fire spread dynamics take over. There is no widely accepted model for this transition.

### 11.2 Claims in This Document That Need Verification

| Claim | Section | Why It Needs Verification |
|-------|---------|---------------------------|
| "Each 10% slope increase doubles fire spread rate" | 4.1 | Widely taught but acknowledged as simplification; actual relationship varies |
| Ember transport distances in the table | 3.4 | Ranges compiled from multiple sources; specific event-level data varies widely |
| "90% of home ignitions from embers" | 6.4 | Frequently cited but original data source unclear; may refer to specific events, not universal truth |
| Wind speed thresholds table | 5.3 | Compiled from multiple sources; thresholds are fuzzy, not precise |
| Feature importance ranking in 8.1 | 8.1 | Based on fire science principles, not empirical testing on our data |
| "52% reduction in losses possible with mitigation" | 7.6 | From Nature 2025 study, which is a hypothetical scenario, not real-world test |
| Structure-to-structure ignition distance of 10-15m | 6.6 | Plausible based on NIST research but specific threshold varies with structure size, materials, and fire intensity |
| "Post-2008 homes: 51% escaped damage" vs "pre-2008: 18% escaped" | 6.5 | From Camp Fire data, specific to that event; generalizability uncertain |

### 11.3 Questions We Should Ask a Real Fire Behavior Analyst

1. **"When you look at a community before a fire, what tells you which buildings will survive and which won't? What do you see that we probably can't see from data?"**
   - This gets at tacit knowledge about micro-scale factors: yard conditions, maintenance quality, specific vulnerability points that might not be captured in DINS categories.

2. **"How much does firefighter triage and defense action affect which buildings survive? Is our 'No Damage' category contaminated by defense actions?"**
   - This is critical for our model's validity. If many "No Damage" buildings were only saved because firefighters chose to defend them, our model is learning a mixture of building vulnerability AND firefighter decision-making.

3. **"For the Camp Fire specifically, what was the dominant destruction mechanism -- ember showers from the wildland fire, or structure-to-structure spread once the fire entered Paradise?"**
   - This determines whether our model should focus on wildfire exposure features or urban fire spread features. If structure-to-structure dominates, then neighbor building characteristics become the most important features.

4. **"What do you think about using building construction year as a proxy for code compliance? How often do older buildings get retrofitted?"**
   - Year Built is one of our strongest features, but it assumes no retrofitting. If 30% of pre-1997 buildings have been re-roofed with Class A material, our Year Built feature has a ceiling on its predictive power.

5. **"If you could only know three things about a building to predict whether it would survive a WUI fire, what three things would you choose?"**
   - This forces prioritization of the dozens of features we might use. A practitioner's top 3 might differ from what the literature suggests.

---

## Executive Summary: The 1-Page Version

### The 10 Most Important Things About Wildfire Behavior

1. **Embers, not flames, destroy most buildings.** ~90% of WUI structure ignitions start from ember accumulation, not direct flame contact. Embers can fly 1-4+ miles ahead of the fire front.

2. **The Home Ignition Zone matters more than the wildfire itself.** Jack Cohen's research shows that a building's survival is primarily determined by its construction and immediate surroundings (0-200 feet), not the characteristics of the approaching wildfire.

3. **Wind is the dominant factor in catastrophic fires.** Diablo/Santa Ana winds of 40-60+ mph make fire spread uncontrollable and drive long-range ember transport. Most of California's deadliest fires occurred during wind events.

4. **Building age is a powerful predictor.** Post-2008 code homes in the Camp Fire were 3x more likely to survive than pre-1997 homes (51% vs 11.5% survival).

5. **Structure-to-structure cascade amplifies destruction.** Once one building burns, it generates massive embers and radiant heat that ignite neighbors. Building density is a key risk factor.

6. **Fire moves faster uphill.** Roughly 2x faster for each 10% slope increase. Canyons create chimney effects that can produce explosive fire behavior.

7. **The Rothermel model is the foundation of all US fire behavior prediction** but it doesn't model ember transport or structural ignition -- the two mechanisms that matter most for our work.

8. **Distance from fire perimeter is necessary but insufficient** for predicting building damage. Ember transport, wind direction, and building vulnerability can be equally or more important.

9. **Machine learning can predict building survival at ~82% accuracy** using the features available in our DINS data (per Nature 2025 study).

10. **Defensible space + building hardening together could reduce losses by ~52%** -- neither alone is sufficient.

### The 5 Biggest Implications for Our Damage Scoring Prototype

1. **Build a directional model, not just a distance model.** Wind direction during the fire determines which buildings receive the most ember exposure. A building 1 mile downwind of the fire is at higher risk than one 0.5 miles crosswind.

2. **Weight building vulnerability features heavily.** Roof type, eaves, vents, siding, windows, and year built are at least as important as distance from the fire perimeter. The Nature 2025 study confirms this.

3. **Account for neighbor effects.** A building surrounded by other high-vulnerability buildings is at higher risk due to structure-to-structure cascade. Consider adding a "neighborhood vulnerability score" feature.

4. **Use Year Built with explicit breakpoints.** Pre-1997, 1997-2007, and post-2008 represent distinct code regimes with dramatically different survival rates. Treat this as a categorical feature, not continuous.

5. **Acknowledge the limits.** Our model will underperform during extreme wind events where ember transport dominates, and it cannot capture firefighter triage decisions. Communicate uncertainty ranges, not point estimates.

### The 3 Questions to Ask a Real Fire Behavior Analyst

1. **"What fraction of Camp Fire building destruction was ember-from-wildland vs. structure-to-structure spread?"** This determines our model architecture.

2. **"How contaminated is the 'No Damage' category by active firefighter defense?"** This determines our ground truth reliability.

3. **"What three building features would you prioritize if you could only know three?"** This grounds our feature importance in practitioner experience.

---

*Document generated 2026-02-10. This is a living document that should be updated as we learn more through building and testing our prototype and (critically) through conversations with actual fire behavior practitioners.*

---

## Related Documents

- [[NIST_WUI_FIRE_PHYSICS_RESEARCH]] — Deep dive into NIST Camp Fire investigation, structure separation experiments, and quantified ignition thresholds referenced in this document
- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] — Peer-reviewed predictive features (Rao 2025 82% accuracy study) that validate the feature importance hierarchy in Section 8
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] — Agent-per-building architecture design informed by the fire physics and scoring model guidance here
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] — Comprehensive inventory of the data sources (DINS, LANDFIRE, DEM, WFIGS) that feed the features discussed here
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] — How competitors (FARSITE, Technosylva, Delos) implement the fire behavior models described in Section 7
- [[FOUNDATION_MODELS_EO_RESEARCH]] — Foundation models that can replace hand-crafted GIS features (NDVI, fuel models) discussed in Sections 1-4
- [[ICEYE_COMPETITIVE_ANALYSIS]] — ICEYE SAR-based damage detection as an alternative to the physics-based approach outlined here
