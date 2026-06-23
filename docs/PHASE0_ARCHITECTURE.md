# Phase 0: Agent-Per-Building Experiment — Engineering Architecture

**Author:** Atlas (CTO Agent)
**Date:** 2026-04-01
**Status:** PROPOSAL — awaiting Sir's approval

---

## Objective

Prove that an LLM agent reasoning per-building outperforms the fixed physics formula (AUC 0.739) by correctly identifying failure causes in 7+/10 Camp Fire edge cases.

---

## Current System Analysis

### What the fixed formula does well
- Distance-to-perimeter is the dominant predictor (35-40% weight) — physically sound
- Canopy cover at 20% captures ember interception + crown fire risk
- Cascade potential at 15% reflects NIST structure-to-structure findings
- AUC 0.739 overall, 0.827 in edge zones — solid baseline

### Where the fixed formula fails (known issues from CLAUDE.md)
1. **Ember exposure underweighted**: 5% in formula vs 90% of actual WUI ignitions (IBHS research)
2. **LANDFIRE fuel models hurt WUI**: Urban = "non-burnable" (code 91) but 79.5% of urban parcels were destroyed
3. **Structure separation missing as direct feature**: #1 predictor per NIST studies, only captured indirectly via cascade_potential
4. **No context adaptation**: Same weights for hillside canyon (cascade-dominated) vs open flat (ember-dominated)
5. **Fixed inside/outside split**: Binary perimeter classification loses nuance at edges

### Why an agent can do better
The agent adapts weight allocation per-building based on local context:
- Downwind + high canopy → boost ember weight from 5% to 30-40%
- Dense urban + close spacing → boost cascade from 15% to 30-40%
- Hillside canyon + upslope → boost terrain/wind interaction
- Edge zone with mixed signals → synthesize multiple weak signals

---

## Architecture

### Data Flow

```
DINS Ground Truth CSV
       │
       ▼
select_edge_cases.py ─────────────────────────────┐
  │ 1. Load ground truth                           │
  │ 2. Run fixed formula scorer on all buildings   │
  │ 3. Rank by score, compare to actual outcome    │
  │ 4. Select 5 false negatives + 5 false positives│
  │                                                │
  ▼                                                │
10 edge-case buildings                             │
  (lat/lon, ground truth, fixed score, features)   │
       │                                           │
       ▼                                           │
run_phase0.py                                      │
  │ For each building:                             │
  │   ┌────────────────────────────────┐           │
  │   │ LLM Agent (Claude Sonnet 4.6) │           │
  │   │                                │           │
  │   │ System: fire physicist persona │           │
  │   │ Context: fire event params     │           │
  │   │                                │           │
  │   │ Calls tools ──────────────┐    │           │
  │   │   get_distance()          │    │           │
  │   │   get_terrain()           │    │           │
  │   │   get_canopy()            │    │           │
  │   │   get_ember_exposure()    │    │           │
  │   │   get_wind_exposure()     │    │           │
  │   │   get_neighborhood()      │    │           │
  │   │   get_cascade()           │    │           │
  │   │   get_fire_zone()         │    │           │
  │   │                           │    │           │
  │   │ Returns structured JSON:  │    │           │
  │   │   - risk_score            │    │           │
  │   │   - confidence            │    │           │
  │   │   - top_risk_factors      │    │           │
  │   │   - reasoning             │    │           │
  │   │   - formula_critique      │    │           │
  │   │   - predicted_outcome     │    │           │
  │   └────────────────────────────┘   │           │
  │                                    │           │
  ▼                                    │           │
evaluator.py ◄─────────────────────────┘           │
  │ Compare:                                       │
  │   - Agent prediction vs ground truth           │
  │   - Agent reasoning vs known formula weakness  │
  │   - Agent score vs fixed formula score         │
  │                                                │
  ▼                                                │
Experiment Report ◄────────────────────────────────┘
  • Per-building breakdown
  • X/10 correct identification score
  • Agent vs formula comparison table
  • Failure analysis
```

### File Structure

```
src/agent/                          # NEW — agent experiment code
├── __init__.py
├── tools.py                        # Physics tool wrappers for Anthropic tool calling
├── prompt.py                       # System prompt + per-building context builder
├── runner.py                       # Execute agent on single building
├── evaluator.py                    # Score agent reasoning vs ground truth
└── schemas.py                      # JSON schemas for structured output

scripts/
├── select_edge_cases.py            # NEW — find 10 misclassified buildings
└── run_phase0.py                   # NEW — orchestrate full experiment
```

### Tool Definitions

Each tool wraps an existing engine function. **Only computed features go to the LLM — never raw coordinates.**

| Tool Name | Wraps | Input | Returns |
|-----------|-------|-------|---------|
| `get_distance_to_perimeter` | `signed_distance_to_perimeter()` | building_id | `{distance_m, inside_perimeter, depth_or_buffer}` |
| `get_terrain_features` | `get_terrain_features_at_point()` | building_id | `{slope_deg, aspect_deg, terrain_class, wind_multiplier}` |
| `get_canopy_cover` | `get_canopy_at()` | building_id | `{canopy_pct, canopy_interpretation}` |
| `get_vegetation_dryness` | `vegetation_dryness_score()` + `get_ndvi_at()` | building_id | `{ndvi, dryness_score}` |
| `get_ember_exposure` | `ember_probability_zones()` | building_id | `{ember_prob, zone, is_downwind}` |
| `get_wind_exposure` | `compute_wind_exposure_perimeter()` | building_id | `{wind_score, alignment, effective_wind_kmh}` |
| `get_neighborhood` | pre-computed from `compute_neighborhood_features()` | building_id | `{n_10m, n_30m, n_100m, mean_dist_5nn, spacing_score, cluster_density}` |
| `get_cascade_potential` | `compute_cascade_potential()` | building_id | `{cascade_score, ignitable_fraction}` |
| `get_fire_zone` | `classify_fire_zone()` | building_id | `{zone_number, zone_name, zone_description}` |
| `get_fixed_formula_score` | existing scorer | building_id | `{score, weight_breakdown}` — so agent can see exactly how the formula scored this building |

**Design decision:** Tools take `building_id` not lat/lon. A lookup dict maps IDs to coordinates. The LLM never sees raw coordinates — only physics-derived features.

### Agent Prompt (key elements)

```
SYSTEM PROMPT:
You are a wildfire physicist analyzing a specific building's exposure
during the Camp Fire (2018). You have access to physics tools that 
compute real measurements for this building's location.

YOUR APPROACH:
1. Call ALL available tools to gather complete data
2. Identify the 2-3 factors that MOST determine this building's fate
3. Consider factor INTERACTIONS (e.g., high canopy + dense spacing 
   creates cascade amplification that neither factor alone predicts)
4. The fixed formula uses static weights for ALL buildings:
   Inside: distance 35%, canopy 20%, cascade 15%, fireline 15%, 
           heat 10%, ember 5%
   Outside: distance 40%, canopy 20%, ember 15%, heat 10%, 
            wind 10%, cascade 5%
5. Decide whether these weights are APPROPRIATE for this specific 
   building, or if the local context demands different weighting

OUTPUT: Structured JSON with risk_score, reasoning, formula_critique,
        predicted_outcome (destroyed/survived), and why_formula_failed
```

### Building Selection Criteria

**False Negatives** (formula said safe, actually destroyed):
- Fixed formula score in bottom 30% of all buildings
- Ground truth = "Destroyed (>50%)"
- Priority: edge-zone buildings (near perimeter) where formula had data but still missed

**False Positives** (formula said destroyed, actually survived):
- Fixed formula score in top 30% of all buildings
- Ground truth = "No Damage"
- Priority: buildings inside perimeter that survived (interesting physics)

**Selection diversity** (aim for 5 FN + 5 FP):
- Mix of fire zones (1-5)
- Mix of building densities (urban core vs rural fringe)
- Mix of terrain (flat vs hillside)

### Evaluation Rubric

For each building, score on two dimensions:

**Dimension 1: Outcome Prediction**
- Correct: Agent predicts the right outcome (destroyed/survived) = 1 point
- Incorrect: Agent predicts wrong = 0 points

**Dimension 2: Failure Cause Identification**
- Correct: Agent identifies the specific factor(s) the formula got wrong = 1 point
- Partial: Right direction, wrong specifics = 0.5 points
- Incorrect: Agent's critique doesn't match actual failure mode = 0 points

**Success criteria:** 7+/10 on Dimension 2 (failure cause identification)
**Stretch:** Agent AUC > 0.739 on full DINS dataset

### Cost Estimate

| Item | Count | Unit Cost | Total |
|------|-------|-----------|-------|
| Phase 0 (10 buildings) | 10 calls | ~$0.02/call (Sonnet) | ~$0.20 |
| Stretch: full DINS | ~18K calls | ~$0.02/call | ~$360 |
| Stretch with zone caching | ~200 unique configs | ~$0.02/call | ~$4.00 |

Zone caching insight: buildings in the same neighborhood share terrain, canopy, fuel model. Agent reasons once per "zone config" (~50-200 unique zones), applies config to all buildings in that zone. Reduces 18K calls to ~200.

---

## Blockers (MUST RESOLVE BEFORE CODING)

### B1: No data files on this machine [CRITICAL]
- Ground truth CSV (`data/raw/camp_fire_full_with_addresses.csv`) — missing
- Fire perimeter (`data/processed/camp_fire_final.geojson`) — missing
- Raster data (DEM, canopy, NDVI, fuel model) — missing
- Building footprints — missing

**Resolution options:**
1. Download from original sources (NIFC, USGS, NLCD, LANDFIRE)
2. Copy from wherever Sprint 1-3 ran (Mac Mini?)
3. Use synthetic test data for architecture validation, real data for experiment

### B2: Python environment not configured [CRITICAL]
- System Python is 3.9.6, project requires 3.10+
- No virtual environment exists
- No dependencies installed (geopandas, shapely, etc.)

**Resolution:** Install Python 3.10+ via Homebrew, create venv, pip install -e ".[dev]"

### B3: No Anthropic API key [CRITICAL]
- `ANTHROPIC_API_KEY` not set in environment
- `anthropic` Python package not installed

**Resolution:** Sir provides API key. Add to `.env` (gitignored). Install `anthropic` as dependency.

---

## Implementation Order (after blockers resolved)

| Step | Task | Effort | Dependency |
|------|------|--------|-----------|
| 1 | Resolve blockers B1-B3 | 1-2 hours | None |
| 2 | `select_edge_cases.py` — identify 10 buildings | 1 hour | B1 |
| 3 | `src/agent/tools.py` — tool wrappers | 1 hour | None |
| 4 | `src/agent/prompt.py` — agent prompt | 30 min | None |
| 5 | `src/agent/schemas.py` — output JSON schema | 30 min | None |
| 6 | `src/agent/runner.py` — single-building agent | 1 hour | Steps 3-5, B3 |
| 7 | `src/agent/evaluator.py` — scoring logic | 30 min | None |
| 8 | `run_phase0.py` — full experiment | 30 min | Steps 2, 6-7 |
| 9 | Run experiment + write report | 1 hour | All above |
| **Total** | | **~6-7 hours** | |

Steps 3-5 and 7 have no data dependency — can be built in parallel with step 1.

---

## Risk Mitigation

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|-----------|
| Agent hallucinates physics | Medium | High | All data from tool calls only. Prompt: "NEVER guess values." Validate tool call sequence. |
| Agent agrees with formula on edge cases | Medium | Medium | Select buildings with MAXIMUM formula error. If agent still agrees, formula failures may be data-driven not weight-driven. |
| Data download fails | Low | Blocks experiment | Alternative: use 10 hardcoded buildings with pre-computed features as test fixtures |
| LLM cost overrun | Very Low | Low | Phase 0 = 10 calls ≈ $0.20. Hard cap at $5. |
| Agent reasoning is shallow/generic | Medium | Medium | Iterate on prompt. Add few-shot examples of good/bad reasoning. |

---

## Definition of Done

- [ ] 10 edge-case buildings selected with documented criteria
- [ ] Agent successfully reasons about each building using tools
- [ ] Structured output captured for all 10 buildings
- [ ] Evaluation score: 7+/10 on failure cause identification
- [ ] Experiment report posted to #experiments channel
- [ ] If 7+/10 achieved: green light for Phase 1 (full DINS run)
