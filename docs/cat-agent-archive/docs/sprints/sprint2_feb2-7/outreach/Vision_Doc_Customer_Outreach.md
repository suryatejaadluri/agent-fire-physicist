# Rethinking CAT Claims Triage: A Conversation Starter

*A perspective on wildfire claims processing — seeking input from claims leaders*

---

## The Problem I'm Exploring

After a major wildfire, claims teams face an impossible task: **thousands of claims hit simultaneously**, but the data to prioritize them arrives slowly — sometimes weeks after policyholders need answers.

From what I've learned talking to adjusters and studying recent CAT events:

- **LA Wildfires (Jan 2025):** 31,000+ claims filed in days. Adjusters couldn't physically reach properties for weeks.
- **Camp Fire (2018):** 244,000 claims. One year later, 161,000 Ida claims still open industry-wide.
- **The human cost:** Displaced families waiting for answers. Adjusters working 16-hour days. One claims director told me about adjusters having heart attacks during CAT surges.

The current process: wait for satellite imagery vendors, wait for field inspections, manually cross-reference data, then decide who to call first.

**My question:** What if the triage decision — *who to call first* — could happen within hours, not weeks?

---

## What I'm Building

A **decision layer** that turns available data into prioritized action — before the smoke clears.

The idea:
1. **Ingest** fire perimeter data (available within hours from NIFC/CAL FIRE)
2. **Overlay** policyholder locations + building data
3. **Output** a ranked list: which claims to process first, with evidence for each

Not damage detection (ICEYE and Cape do that well). **Prioritization logic** — helping your team decide *who needs attention first* based on:
- Proximity to fire perimeter
- Structure characteristics
- Policy type and exposure
- Historical patterns

Output goes directly into your workflow — not another PDF or dashboard to check.

---

## What I've Validated So Far

I've been stress-testing this with real data:

| Data Point | Finding |
|------------|---------|
| **Camp Fire 2018** | Downloaded 23,653 structures with damage outcomes, addresses, parcel data |
| **Fire perimeters** | Available within 6 hours of ignition from public sources |
| **Building footprints** | 125M+ US buildings with characteristics (Microsoft open data) |
| **Damage correlation** | Early analysis shows perimeter distance + structure type predicts ~70% of total loss outcomes |

The technical piece seems feasible. What I don't know yet: **Does this actually fit how your team works during a CAT event?**

---

## What I'd Like to Learn From You

I'm not here to sell anything — I'm trying to understand if this problem is worth solving, and if so, how.

Questions I'm wrestling with:

1. **During a CAT surge, what's the actual bottleneck?** Is it data availability, adjuster capacity, decision-making, or something else?

2. **What would "good enough" prioritization look like?** Would 70% accuracy be useful, or does it need to be higher to trust it?

3. **How do you currently decide who to call first?** Is there a system, or is it mostly first-in-first-out?

4. **What tools do you already use?** (ICEYE, Cape, Nearmap, Verisk?) What's working and what's not?

5. **If this existed, where would it fit?** Direct feed to Guidewire/Duck Creek? Adjuster mobile app? Something else?

---

## A Bit About Me

I'm a solo founder exploring the intersection of geospatial data and decision automation. My background is in [your background].

I'm not building a company yet — I'm validating whether this is a real problem worth years of my life. Your perspective would genuinely help me decide whether to go deeper or pivot to something else.

---

## Next Step

If any of this resonates (or sounds completely off-base), I'd love 20-30 minutes of your time. Not a demo — just a conversation.

Happy to share what I've learned from my research in return.

[Your Name]
[Email]
[LinkedIn]

---

*This is a working document. If you'd like to see the technical details or data I've gathered, happy to share.*
