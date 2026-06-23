# Session Insights — March 25, 2026
## "The Agent-Per-Building Architecture"

Captured from /office-hours + brainstorming session. These insights reframe the product vision.

---

## Insight 1: The Insurer's Data Solves the Recall Problem

The 35% building footprint coverage gap (Overture/Microsoft only covers 35.5% of parcels in Camp Fire zone) disappears when the insurer provides their own property list. They already have every insured property's lat/lon in their policy database.

**Old framing:** "We detect buildings and score them" → recall problem
**New framing:** "Give us your property list, we score them" → 100% recall by definition, precision is the only metric

## Insight 2: Agent-Per-Building Architecture (The Moat)

Instead of one fixed scoring formula applied to all buildings, deploy an **LLM agent that reasons per-building:**

```
For each building:
  Agent receives: lat/lon + fire event context
  Agent REASONS: "This is a hillside urban canyon, cascade matters more than fireline intensity"
  Agent GENERATES: structured config (weights, data sources, adjustments)
  Physics engine EXECUTES: deterministic score from config
  Output: score + confidence + plain-English reasoning
```

**Why this is defensible:** Anyone can build a fixed formula. An agent that adapts its reasoning per-building, pulls the right data, and explains its logic — that's the moat.

**Consistency solution:** Agent generates a CONFIG, not a score. Config → deterministic physics execution. Same config = same score every time. Configs are stored and reproducible.

## Insight 3: The Pitch Is "AI Fire Physicist On-Demand"

We're deploying an intelligent fire physicist + GIS expert at the hands of insurance companies. The agent thinks like a domain expert:
- Considers terrain, wind, vegetation, building density per property
- Adapts its reasoning to the local context (coastal chaparral ≠ Sierra pine)
- Produces evidence-grade output with reasoning an adjuster can read and act on

Palantir uses AI + satellite data for military targeting (life and death decisions). Insurance triage is lower stakes — we're deciding the ORDER of the queue, not making claims decisions.

## Insight 4: Multi-Modal Future

The agent architecture naturally extends to additional inputs:
- Customer-submitted photos/videos (from Raj's idea about smartphone documentation)
- Satellite imagery from remote sensing foundation models (Alpha Earth, etc.)
- Public reports, news, social media signals
- Real-time weather and sensor data

Each new data source becomes a new TOOL the agent can call when relevant.

## Insight 5: Validation Flywheel = Customer Loop

```
Insurer shares property list → Agent scores → Insurer compares to actual outcomes
→ Calibration data feeds back into agent knowledge → Agent improves per fire event
```

Each carrier engagement is simultaneously: validation, training data, and product delivery.
No customers = no validation = no moat. The customer IS the validation mechanism.

## Insight 6: Liability Is Manageable

- Position as "decision support, not automated decisions" (NAIC-compliant)
- Always show confidence scores + reasoning
- Adjuster retains final authority — tool informs, doesn't decide
- Standard contractual limits + E&O insurance
- Disclaimer on every output: "This is decision support — not a claims determination"

## Insight 7: Three-Layer Improvement Path

1. **Better prompts (today):** Rich structured context per building → better reasoning
2. **Tool use + retrieval (weeks):** Agent calls physics tools with real data → grounded in measurements
3. **Calibration from outcomes (months):** Past fire outcomes feed back into agent knowledge base → improves over time. THIS is the moat — nobody else has the calibration data.

---

## Existing Physics Engine (geoai-triage repo)

What's already built:
- 4-layer physics: Rothermel spread, radiant heat, ember transport, cascade potential
- Real data: USGS 3DEP DEM, LANDFIRE FBFM40, NLCD canopy, Sentinel-2 NDVI
- Overture buildings (22,635 — 4.9x OSM)
- Performance: AUC 0.739, edge AUC 0.827, P@10% 72.5%
- 117/117 tests passing, zero outcome leakage

Key finding: Distance + Canopy + Cascade are the triad. LANDFIRE fuel models hurt WUI prediction.

## Updated Pitch

> "After a fire, give me your policy lat/lons. My AI agent reasons about each property individually — pulling terrain, wind, vegetation, building density — and returns a ranked triage list with plain-English evidence within hours. 94.7% precision in the highest-priority tier on Camp Fire 2018. No satellite imagery needed. The agent improves with every fire event as we calibrate against your actual outcomes."

---

## What This Changes About the Sprint Plan

- Demo should showcase the AGENT reasoning, not just the physics output
- The "anonymous lat/lon list" ask is the narrowest possible wedge for getting in the door
- Customer conversations validate BOTH the product AND the technical approach
- Every conversation is simultaneously sales and R&D

## Next: Run /plan-ceo-review to stress-test this vision

After LinkedIn profiles are found.
