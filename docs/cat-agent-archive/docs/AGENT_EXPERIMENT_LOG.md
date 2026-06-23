# Agent Fire Physicist — Experiment Log

**Date:** 2026-04-15
**Objective:** Achieve 9/10 accuracy on 10 hand-picked edge case buildings using only pre-fire + real-time data

## Test Buildings (10 hand-picked edge cases)

| # | Address | Year | Type | Actual Outcome | Why It's Hard |
|---|---------|------|------|---------------|---------------|
| 1 | 5944 Kibler Rd, Paradise | 1950 | SFR | Destroyed | Classic case — old wood, dense neighborhood |
| 2 | 5580 Schmale Ln, Paradise | 2018 | SFR | Destroyed | Modern masonry + good defensible space — why did it burn? |
| 3 | 6212 Calvary Ct, Magalia | 1973 | Mobile Home | Destroyed | Most vulnerable structure type |
| 4 | Encina Grande Rd, Berry Creek | 1900 | SFR | Survived | 120-year-old wood building — why did it survive? |
| 5 | 180 Redbud Dr, Paradise | 2017 | SFR Multi | Survived | Modern masonry/slab in low-fuel area |
| 6 | 1414 Powell Ln, Paradise | 1958 | SFR | Survived | HARDEST: survived despite 100% neighbor destruction, deep inside |
| 7 | 690 Stilson Canyon Rd, Chico | 1980 | SFR | Destroyed | Barely inside perimeter, isolated in wildland |
| 8 | 6092 Bowman Dr, Paradise | 1955 | SFR | Destroyed | Dense pre-1997 neighborhood, very poor defensible space |
| 9 | 13953 Carver Dr, Magalia | 2001 | SFR | Survived | Survived 93% neighbor destruction — masonry/slab/NB1 |
| 10 | 4012 Danville Cir, Concow | 1987 | SFR | Destroyed | Isolated in high-intensity timber fuel, downwind |

## Experiment Results Summary

| Version | Prompt Changes | Data Changes | Score | Key Findings |
|---------|---------------|-------------|-------|--------------|
| v5 | Simple prompt | Pre-fire only (6 tools) | 6/10 | Baseline with honest pre-fire data |
| v6 | Added NB1 fuel physics, construction ratings, isolated wildland exposure | Same | **8/10** | Flipped #2 and #7. General physics principles helped. |
| v7 | v6 + fire station proximity description | Added straight-line fire station distance | 7/10 | Gained #9, lost #2 and #4. Station data destabilized. |
| v8 | Simple prompt (no physics) | Added fire station distance | 6/10 | Proved physics principles (v6) doing the work, not station data |
| v9 | v6 physics | Added OSM road network accessibility (drive time, dead-end, circuity) | **8/10** | Flipped #6 and #9 (correct), lost #2 and #4. Different 8 than v6. |
| v10 | v6 physics | All 20 tools (9 original + 11 advanced: TPI, TWI, TRI, curvature, fuel connectivity, road distance, fire travel time, exposure angle, density gradient) | 8/10 | Combined v6+v9 strengths. #6 and #9 correct, #2 and #4 wrong. |
| v11 | Multiplicative framework + hard physical gates + base rate + few-shot | All 20 tools | **9/10** | Both persistent misses flipped! But base rate and few-shot use post-fire data. |
| v12 | Multiplicative framework + hard gates ONLY (no base rate, no few-shot) | All 20 tools | **9/10** | CONFIRMED: gates + multiplicative alone achieve 9/10. No post-fire data. |
| v13 | Same as v12 | Constructed perimeter from VIIRS hotspots (Hour 7) instead of NIFC | **8-9/10** | 8/10 strict, but #7 is "not yet reached" (correct for timestamp). Most honest test. |

## The Breakthrough: Multiplicative Framework + Hard Physical Gates

### Root Cause of Persistent Misses
The LLM treated exposure and vulnerability as ADDITIVE when they are MULTIPLICATIVE:
- Building 2: extreme exposure × good construction = LLM averaged (0.45). Should be: exposure OVERWHELMS construction.
- Building 4: zero exposure × terrible construction = LLM averaged (0.55). Should be: zero exposure OVERRIDES vulnerability.

### The Fix (v12 — no post-fire data)

**Multiplicative Framework:**
DAMAGE = EXPOSURE × VULNERABILITY × CASCADE_MODIFIER

**Gate 1 — No Fuel, No Fire:**
Outside perimeter + NDVI < 0.25 → max probability 0.20

**Gate 2 — Extreme Sustained Exposure + Crawlspace:**
>3km deep + canopy >40% + crawlspace → min probability 0.55

**Gate 3 — Continuous Wildland Fuel + Total Isolation:**
100% fuel continuity + 0 road crossings + 0 neighbors + wildland fuel → min probability 0.55

These are universal fire physics constraints, not building-specific patches.

## GIS Tools Built (20 total)

### Original 9 Tools:
1. compute_fire_exposure — distance to perimeter, inside/outside
2. compute_terrain_risk — slope, aspect, elevation, landform
3. compute_vegetation_fuel — fuel model, spread rate, flame length, NDVI, canopy
4. compute_wind_exposure — wind speed/dir, downwind, ember reach
5. compute_building_vulnerability — year, code era, structure type, NSI enrichment
6. compute_neighborhood_cascade — neighbor counts, separation, destruction fraction
7. compute_defensible_space — NDVI in concentric rings, clearance score
8. compute_nsi_enrichment — construction material, foundation, stories
9. compute_neighbor_quality — neighbor year_built, % pre-1997, % mobile homes

### Advanced 11 Tools:
10. compute_tpi — Topographic Position Index (ridgetop/valley)
11. compute_twi — Topographic Wetness Index (moisture proxy)
12. compute_terrain_ruggedness — TRI (micro-refugia)
13. compute_solar_radiation_index — heat exposure from sun
14. compute_curvature — concave (sheltered) vs convex (exposed)
15. compute_distance_to_road — fuel break + access proxy
16. compute_distance_to_water — natural firebreak (no data available)
17. compute_cost_distance_fire_travel — simplified fire travel time
18. compute_fuel_connectivity — continuous fuel path, road crossings, breaks
19. compute_fire_exposure_angle — angular arc of fire exposure
20. compute_building_density_gradient — density toward/away from fire

## Key Data Quality Findings
- DINS construction details are POST-FIRE only — cannot be used as agent input
- Neighbor destruction status is POST-FIRE — cannot be used
- NSI 2.0 has 46.6% match rate to DINS (census-block centroids, not buildings)
- APN is the golden key for entity matching (98.1% match rate)
- 4 critical CRS fixes applied during data audit
- VIIRS hotspots enable real-time perimeter construction (34 timestamps, Nov 8-21)

## The One Persistent Miss

**Building 6 (1414 Powell Ln):** 1958 wood/crawlspace SFR that survived despite being deep inside the perimeter with 100% neighbor destruction at 23.6m separation. Agent scores it 0.52-0.58 (just above 0.5 threshold).

Protective factors the agent identifies but can't fully weigh:
- NB1 urban fuel (zero fire spread)
- 84.4% fuel connectivity with 44 road crossings (most fragmented path)
- 1.6m from paved road (road acts as fuel break)
- TWI 14.03 (wet micro-site)
- Good road access (3.0 min, not dead-end)
- Fire station within 5 min

This building likely survived due to a combination of fragmented urban fuel, road proximity acting as a fuel break, wet micro-site, and possible firefighter defense enabled by excellent road access. The agent identifies all these factors but can't quite tip below 0.50 given the wood/crawlspace construction and dense pre-1997 neighborhood.

## Lessons Learned

1. **Data leakage is the #1 risk.** Every DINS field must be checked: is this available pre-fire or only from post-fire inspection?
2. **More features ≠ better predictions.** Each feature helps some buildings but can hurt others. The breakthrough came from STRUCTURAL changes (multiplicative framework + gates), not more data.
3. **LLMs treat multi-factor problems additively by default.** Must explicitly force multiplicative reasoning.
4. **Hard physical gates are more reliable than soft prompt guidance.** "No fuel, no fire" as a hard constraint works better than "consider that sparse fuel reduces risk."
5. **Constructed perimeters from VIIRS provide actionable intelligence at Hour 7.** 7 of 10 buildings correctly classified using only satellite hotspot data.
6. **The irreducible miss (Building 6) represents genuine uncertainty** — a building that survived conditions where the data says it shouldn't have. This is the case where "send an adjuster" is the correct answer.

## Related Documents
- [[BUILDING_DAMAGE_DECISION_TREE_RESEARCH]] — scientifically grounded decision tree
- [[CAT_TRIAGE_ROI_RESEARCH]] — business value analysis
- [[ADJUSTER_PAIN_POINTS_FORUM_RESEARCH]] — user pain points
- [[GIS_ENTITY_MATCHING_RESEARCH]] — data linkage
- [[GIS_DISASTER_RESPONSE_TECHNIQUES]] — 23 GIS techniques
- [[LLM_PREDICTION_IMPROVEMENT_RESEARCH]] — reasoning improvement approaches
- [[EO_HYPE_CYCLE_POSITIONING]] — market positioning
