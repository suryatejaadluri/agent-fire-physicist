# CAT Triage Orchestrator - Agent Architecture Vision

**Created:** Feb 4, 2026
**Status:** North Star Vision (not MVP)

---

## Core Thesis

We're not building a GIS analytics tool. We're building a **decision automation engine** that:
- **Watches** for events (fires, floods, storms)
- **Reasons** over real-world data (not just displays it)
- **Delivers actions + evidence** (not dashboards)
- **Learns** from outcomes (calibration loop)

---

## Three-Phase Value Delivery

```
PHASE 1 (IMMEDIATE)          PHASE 2 (POST-IMAGERY)       PHASE 3 (GROUND TRUTH)
───────────────────          ────────────────────────     ──────────────────────
Fire starts                  Satellite clears smoke       Response teams report
     │                              │                            │
     ▼                              ▼                            ▼
┌─────────────────┐          ┌─────────────────┐          ┌─────────────────┐
│ Physics-Based   │          │ EO + Imagery    │          │ Calibration     │
│ GIS Triage      │    →     │ Fusion          │    →     │ Loop            │
│                 │          │                 │          │                 │
│ Evidence Pack v1│          │ Evidence Pack v2│          │ Model Update    │
└─────────────────┘          └─────────────────┘          └─────────────────┘
```

---

## Full Agent Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     CAT TRIAGE ORCHESTRATOR AGENT                       │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐     │
│  │  EVENT WATCHER  │───▶│  DATA PULLER    │───▶│  REASONER       │     │
│  │                 │    │                 │    │                 │     │
│  │  • NIFC feed    │    │  • Fire perim   │    │  • Physics model│     │
│  │  • FIRMS hotspot│    │  • Buildings    │    │  • Exposure calc│     │
│  │  • Weather alert│    │  • Terrain      │    │  • Time-to-arrival│   │
│  │                 │    │  • Policy data  │    │  • Priority rank│     │
│  └─────────────────┘    └─────────────────┘    └────────┬────────┘     │
│                                                          │              │
│                                                          ▼              │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    EVIDENCE PACK GENERATOR                       │   │
│  │                                                                  │   │
│  │  For each affected property, generate:                          │   │
│  │  • Structured impact summary (what, when, where)                │   │
│  │  • Annotated map (property + fire perimeter + timeline)         │   │
│  │  • Data provenance (sources, versions, timestamps)              │   │
│  │  • Confidence score + uncertainty bounds                        │   │
│  │  • Recommended action (fast-track / inspect / desk review)      │   │
│  │  • Draft claim note for adjuster                                │   │
│  │                                                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                   │                                     │
│                                   ▼                                     │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    ACTION DISPATCHER                             │   │
│  │                                                                  │   │
│  │  • Push to claims queue (API/webhook)                           │   │
│  │  • Trigger vendor dispatch (if confidence low)                  │   │
│  │  • Schedule follow-up tasks                                     │   │
│  │  • Alert human reviewer (if edge case)                          │   │
│  │                                                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                   │                                     │
│                                   ▼                                     │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │                    CALIBRATION LOOP                              │   │
│  │                                                                  │   │
│  │  After event closes:                                            │   │
│  │  • Compare predictions to actual claims                         │   │
│  │  • Update model weights (if ML) or flag physics model gaps      │   │
│  │  • Store event as training data for future                      │   │
│  │  • Generate accuracy report                                     │   │
│  │                                                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Key Differentiators (vs ICEYE/Cape)

| Competitor Approach | Our Approach |
|---------------------|--------------|
| Data/imagery vendor | Decision automation engine |
| "Here's damage assessment" | "Here's prioritized queue + evidence + recommended action" |
| Manual integration | Pushes to claims systems |
| Static model | Calibration loop improves with each event |
| Single data source | Orchestrates multiple sources based on event type |

---

## Platform Primitives (Reusable Across Verticals)

| Primitive | Wildfire | Flood | Hail | Earthquake |
|-----------|----------|-------|------|------------|
| **Event Watcher** | NIFC/FIRMS | USGS gauges, NWS | Radar/NWS | USGS ShakeMap |
| **Spatial Reasoner** | Fire perimeter + buildings | Flood depth + buildings | Hail path + buildings | Shaking intensity + buildings |
| **Evidence Generator** | Fire exposure pack | Flood depth pack | Hail damage pack | Shaking exposure pack |
| **Action Dispatcher** | Same across all | Same | Same | Same |
| **Calibration Loop** | Same across all | Same | Same | Same |

**The platform:** Event Watcher + Reasoner + Evidence + Actions + Calibration
**The vertical:** Which data sources and physics models plug in

---

## Evidence Pack Structure (Per Property)

```json
{
  "property_id": "123-main-st-paradise-ca",
  "event_id": "camp-fire-2018",
  "generated_at": "2018-11-08T14:32:00Z",
  "data_sources": {
    "fire_perimeter": {"source": "NIFC", "version": "v3.2", "timestamp": "..."},
    "buildings": {"source": "Microsoft", "version": "2018-Q3"},
    "terrain": {"source": "USGS 3DEP", "resolution": "10m"},
    "weather": {"source": "NOAA", "timestamp": "..."}
  },
  "exposure_analysis": {
    "in_perimeter": true,
    "distance_to_edge_m": -450,
    "time_in_perimeter": "2018-11-08T11:00 to 2018-11-12T18:00",
    "radiant_heat_exposure_kw_m2": 28.5,
    "ember_probability": 0.85,
    "flame_length_estimate_m": 15,
    "terrain_risk": "uphill_from_origin"
  },
  "risk_score": 92,
  "confidence": 0.78,
  "recommended_action": "FAST_TRACK_TOTAL_LOSS",
  "reasoning": "Property was 450m inside perimeter for 4+ days. Estimated radiant heat (28 kW/m²) exceeds wood ignition threshold. High ember probability due to downwind position. Recommend fast-track for total loss review without field inspection.",
  "adjuster_note_draft": "Property at 123 Main St, Paradise CA was within the Camp Fire perimeter from Nov 8-12, 2018. Based on fire behavior analysis, exposure levels indicate high probability of total loss. Recommend desk settlement pending policyholder documentation.",
  "map_url": "https://..."
}
```

---

## Long Arc: Sense → Reason → Simulate → Act

```
Phase 1 (Now)         Phase 2              Phase 3              Phase 4
─────────────         ─────────────        ─────────────        ─────────────
SENSE + REASON        EXPAND DOMAINS       WORLD MODELS         ROBOTICS

Ingest real-          Same engine,         Simulate the         Close the loop:
world data →          new verticals        real world →         physical action
decision +            (flood, hail,        predict outcomes     in the real
evidence              wind, earthquake)    before acting        world
```

---

## Why This Wins

1. **Not competing on data** — We orchestrate data, not sell it
2. **Not competing on models** — We deliver decisions, not scores
3. **Workflow integration** — Actions, not insights
4. **Continuous improvement** — Calibration loop compounds value
5. **Platform economics** — Same engine, multiple perils, multiple industries

---

## Build Sequence

1. **Validate core value** — Does physics-based GIS add value over simple overlay?
2. **Build evidence generator** — Can we produce adjuster-ready outputs?
3. **Build event watcher** — Can we trigger automatically on fire detection?
4. **Build action dispatcher** — Can we push to external systems?
5. **Build calibration loop** — Can we learn from outcomes?

---

*"We're not building an insurance tool. We're building the decision layer for the physical world."*
