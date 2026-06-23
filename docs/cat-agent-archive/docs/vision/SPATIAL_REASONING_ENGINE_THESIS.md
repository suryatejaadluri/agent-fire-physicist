# Spatial Reasoning Engine Thesis

**Created:** Feb 5, 2026
**Status:** Core long-term vision

---

## The Thesis

> **Domain-specific robotics will be a thing. World models alone can't produce AI that reasons well in specific physical domains. We need to start collecting real-world data NOW and improve the reasoning engine over time. By the time robotics hardware matures, we'll have the brain ready.**

---

## What We're Actually Building

```
NOT this:                          THIS:
──────────                         ─────
Insurance triage tool       →      Spatial reasoning engine
                                   (that starts with insurance triage)

One product                 →      Brain for disaster response robots
```

**Insurance is the data collection mechanism. The reasoning engine is the IP.**

---

## The Three-Layer Architecture

```
TODAY                    NEAR-TERM                 LONG-TERM
─────                    ─────────                 ─────────

┌──────────────┐        ┌──────────────┐         ┌──────────────┐
│ Insurance    │        │ Simulation   │         │ Robotics     │
│ Triage       │        │ Engine       │         │ Deployment   │
│              │        │              │         │              │
│ • Collect    │   ──►  │ • World model│   ──►   │ • Reasoning  │
│   real data  │        │   for "what  │         │   engine is  │
│ • Build v1   │        │   if" tests  │         │   the brain  │
│   reasoning  │        │ • Train on   │         │ • Robots are │
│ • Calibrate  │        │   simulated  │         │   the body   │
│   against    │        │   + real     │         │              │
│   outcomes   │        │              │         │              │
└──────────────┘        └──────────────┘         └──────────────┘
       │                       │                        │
       ▼                       ▼                        ▼
  Real-world data         Synthetic data           Embodied action
  (ground truth)          (scale training)         (physical world)
```

---

## Why This Sequence Matters

### Phase 1: Insurance Triage (Now)
- **Purpose**: Collect real-world disaster data with ground truth labels
- **Output**: Reasoning engine v1 that predicts damage from spatial data
- **Data**: Fire perimeters, building footprints, damage outcomes, terrain, weather
- **Revenue**: Yes - pays for the journey

### Phase 2: Simulation Engine (Year 2-3)
- **Purpose**: Scale training beyond real events
- **Output**: World model that generates realistic disaster scenarios
- **Data**: Synthetic disasters calibrated against real data
- **Revenue**: Maybe - simulation-as-a-service for insurers, planners

### Phase 3: Robotics Deployment (Year 4+)
- **Purpose**: Deploy reasoning engine as brain for physical actors
- **Output**: Autonomous disaster response (drones, ground robots)
- **Data**: Real-time sensor data, embodied feedback
- **Revenue**: Yes - defense, emergency services, infrastructure

---

## Why World Models Alone Aren't Enough

| World Models | Real-World Data |
|--------------|-----------------|
| Simulate physics | Capture edge cases physics misses |
| Fast to generate | Slow but ground truth |
| May hallucinate | Calibrates against reality |
| Good for pre-training | Essential for fine-tuning |
| "What should happen" | "What actually happened" |

**You need both**: World models for scale, real data for accuracy.

The company that has BOTH wins.

---

## The Flywheel

```
     ┌─────────────────────────────────────┐
     │                                     │
     ▼                                     │
┌─────────┐    ┌─────────┐    ┌─────────┐ │
│ Deploy  │───►│ Collect │───►│ Improve │─┘
│ engine  │    │ outcomes│    │ engine  │

Every deployment = more data = better reasoning = better deployment
```

Insurance gives you the flywheel NOW, before robots exist.

---

## The Reasoning Engine (Core IP)

```
Inputs:                    Engine:                   Outputs:
────────                   ───────                   ────────
• Spatial data (GIS)       • Physics models          • Decisions
• Sensor data              • Learned patterns        • Actions
• World state              • Domain rules            • Predictions
• Temporal data            • Calibrated weights      • Confidence
                           • Uncertainty bounds
```

This is the persistent artifact across all phases.

---

## Phase Evolution

| Phase | What You Build | Data You Collect | Reasoning Engine Learns |
|-------|---------------|------------------|------------------------|
| **1. Insurance triage** | GIS analysis + evidence packs | Fire perimeters, building damage, outcomes | "Which buildings burn given fire X?" |
| **2. Dispatch optimization** | Routing for adjusters/responders | Response times, route efficiency | "How to navigate disaster zones?" |
| **3. Drone integration** | Flight planning + inspection | Aerial imagery, damage correlation | "What does damage look like from above?" |
| **4. Simulation engine** | World model for disasters | Synthetic scenarios | "What if?" reasoning at scale |
| **5. Robot deployment** | Brain for autonomous responders | Real-time sensor data | "How to act in the physical world?" |

---

## Competitive Moat Over Time

| Year | Moat |
|------|------|
| 1 | Physics models + GIS integration |
| 2 | Calibrated weights from real outcomes |
| 3 | Multi-event dataset (fires, floods, etc.) |
| 4 | Simulation engine trained on real data |
| 5 | Battle-tested brain ready for robotics |

**By year 5, no one can catch up on data.**

---

## Strategic Implications

| Decision | Old Thinking | New Thinking |
|----------|--------------|--------------|
| Data architecture | Store for analytics | Store for training future models |
| Calibration loop | Nice to have | Core IP accumulation |
| World model integration | Future feature | Start experimenting now |
| Partnerships | Insurance companies | + Robotics companies, drone makers |
| Hiring | GIS + insurance | + ML engineers, simulation experts |

---

## Vision Statement

> **"We're building the spatial reasoning engine that will be the brain for domain-specific disaster response robots. We start with insurance triage to collect real-world data and calibrate the engine. We use world models to simulate scenarios at scale. By the time robotics hardware matures, our reasoning engine will be the most battle-tested brain for physical-world AI in disaster response."**

---

## Why This Wins

1. **Data flywheel starts now** - Every insurance deployment = more training data
2. **Revenue while building** - Insurance pays for the R&D
3. **World models multiply data** - Simulate what you can't wait for
4. **Hardware-agnostic brain** - Works with any robot platform
5. **Domain expertise compounds** - Disaster response is specialized, hard to replicate

---

## Open Questions

1. What's the right data architecture to enable future ML training?
2. When to start world model experiments?
3. Which robotics companies to build relationships with early?
4. How to structure data rights with insurance customers?
5. What's the minimum reasoning engine that's useful for robots?

---

*"Insurance is the wedge. The reasoning engine is the product. Robotics is the endgame."*
