# Next Steps: Honest Assessment
## CAT Ops Autopilot - Based on All Evidence

**Created:** 2026-01-23

---

# WHAT WE KNOW NOW

## Validated ✅
| Finding | Confidence | Evidence |
|---------|------------|----------|
| Data delays cause real suffering | HIGH | 7/10 LA survivors still displaced, State Farm investigation |
| Insurers are overwhelmed during CAT | HIGH | 161K Ida claims open after 1 year, adjuster heart attacks |
| Speed + accuracy both matter | HIGH | Industry consensus: can't sacrifice one for other |
| Market for "before smoke clears" exists | HIGH | ICEYE raised $300M+, Cape acquired by Moody's |

## Risky/Uncertain ⚠️
| Assumption | Risk | Evidence |
|------------|------|----------|
| We can triage without satellite | HIGH | ICEYE already does this; accuracy unproven for rule-based |
| Buyers will actually pay us | HIGH | Only 4% scale AI; industry buys "safe" options |
| We can compete with ICEYE/Cape | HIGH | They have partnerships, funding, track record |
| Regulatory path is clear | MEDIUM | 17+ state AI bills; human review requirements |

## Critical Gap We Haven't Answered
**What accuracy can we actually achieve with rule-based fire perimeter + building footprint approach?**

Without this answer, everything else is speculation.

---

# HONEST NEXT STEPS

## STEP 1: Validate Technical Feasibility (Before Goa - This Week)
**Question:** Can rule-based GIS operations achieve >70% accuracy on damage classification?

**Action:**
- Find 1-2 historical wildfires with known claim outcomes (e.g., Camp Fire 2018, LA Palisades 2025)
- Gather available data: fire perimeters (NIFC), building footprints (Microsoft/OSM), property records
- Build simple rule-based scoring: perimeter overlap + distance + building density
- Compare predictions to actual outcomes

**Success Criteria:** >70% accuracy on damage classification
**Failure Mode:** If <50% accuracy, rule-based approach may not work → need to pivot

---

## STEP 2: Customer Discovery (Sprint 2 - After Goa)
**Question:** What would VP Claims actually pay for, and what are ICEYE's weaknesses?

**Target:** 5 conversations with VP Claims / CAT Directors

**Key Questions:**
1. "What accuracy threshold would you need to act without manual review?"
2. "What do you currently pay for CAT response tools? (ICEYE, Cape, Nearmap?)"
3. "What's broken about your current tools?"
4. "How long does vendor approval take at your company?"
5. "Would you pay for PRIORITIZATION (who to call first) or just DAMAGE DETECTION?"

**Success Criteria:** 3+ say they'd consider paying; identify clear gap vs ICEYE
**Failure Mode:** All say ICEYE is good enough → pivot needed

---

## STEP 3: Find Our Narrow Wedge
Based on technical validation + customer discovery, identify ONE differentiation:

| Possible Wedge | Requirement |
|----------------|-------------|
| **Faster than ICEYE** (< 24 hours) | Prove rule-based can work in < 6 hours |
| **More granular than binary** | 4-tier classification (total/major/minor/none) vs ICEYE's 2-tier |
| **Cheaper** | Price at 50% of ICEYE for SMB insurers |
| **Better CMS integration** | Direct Guidewire/Duck Creek feed |
| **Prioritization logic** | Not just "damaged" but "call this person first because..." |

**Most promising based on evidence:** Prioritization logic + CMS integration
- ICEYE does damage detection, not triage logic
- No one outputs directly to CMS - everyone does PDFs/maps

---

## STEP 4: Regulatory Check (Sprint 2)
**Action:** 30-minute research on:
- Colorado AI Act requirements for claims tools
- NAIC Model Bulletin adoption status in CA
- What would compliance actually require?

**If bad:** May need to position as "decision support" not "automated decisions"

---

## STEP 5: Go/No-Go Decision (End of Sprint 2)
Based on Steps 1-4, decide:

| Outcome | Action |
|---------|--------|
| Technical works + customers want it + wedge is clear | **GO** - Build MVP |
| Technical works but no customer interest | **PIVOT** - Different buyer (reinsurers? public adjusters?) |
| Technical doesn't work | **PIVOT** - Partner with ICEYE or different approach |
| Regulatory blockers | **PIVOT** - Different product angle |

---

# RECOMMENDED PRIORITY ORDER

| Priority | Task | When | Effort |
|----------|------|------|--------|
| **1** | Technical prototype on historical fire | Today + Tomorrow | 2 blocks |
| **2** | Identify 10 VP Claims for outreach | After Goa | 1 block |
| **3** | 5 customer discovery calls | Sprint 2 | 5 calls |
| **4** | Regulatory quick check | Sprint 2 | 30 min |
| **5** | Go/No-Go decision | End Sprint 2 | 1 meeting |

---

# THE HARD TRUTH

**Before today's research, we assumed:**
- "No one does triage without satellite" → Wrong. ICEYE does.
- "Speed is the killer feature" → Partial. Accuracy matters equally.
- "Buyers will pay for faster" → Uncertain. Only 4% scale new tech.

**Our real hypothesis now should be:**
> "We can provide PRIORITIZATION LOGIC + CMS-READY OUTPUT faster and cheaper than ICEYE's binary damage detection, helping insurers decide WHO TO CALL FIRST, not just WHAT'S DAMAGED."

This is a narrower but more defensible wedge.

---

# WHAT NOT TO DO

1. ❌ Don't build a full product before validating technical accuracy
2. ❌ Don't assume buyers will pay - talk to them first
3. ❌ Don't compete head-on with ICEYE on damage detection
4. ❌ Don't ignore regulatory risk
5. ❌ Don't spend 6 months building before customer feedback

---

*This assessment is honest, not optimistic. Better to know now than after 6 months of building.*
