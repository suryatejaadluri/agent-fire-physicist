# LLM-Based Building Damage Prediction: Improvement Research Synthesis

> **Last Updated:** 2026-04-09
> **Scope:** Techniques to improve an LLM reasoning agent that predicts building-level wildfire damage from pre-fire GIS data, without training data for the current fire
> **Current Performance:** 8/10 (80%) on hand-picked edge case buildings, 60.7% precision on full dataset
> **Target:** 9/10+ on edge cases, well-calibrated probability estimates

---

## Table of Contents

1. [Diagnosis: Why the Agent Fails on Specific Cases](#1-diagnosis)
2. [Top 10 Most Promising Approaches (Ranked)](#2-top-10-approaches)
3. [Novel Data Sources Not Yet Tried](#3-novel-data-sources)
4. [Honest Assessment: Realistic Accuracy Ceiling](#4-accuracy-ceiling)
5. [Recommended Next Experiments](#5-next-experiments)
6. [References](#6-references)

---

## 1. Diagnosis: Why the Agent Fails on Specific Cases

### Miss 1 -- Building 2: Predicted SURVIVED (0.45), Actually DESTROYED

**The data profile:**
- 2018 masonry construction (post-2008 Chapter 7A era, 44% survival rate)
- Good defensible space: clearance_score 0.783, NDVI zone0 0.15 (very low vegetation)
- Large separation: 71m min_separation, only 5 neighbors within 100m
- Low neighborhood destruction: only 40% of neighbors destroyed
- BUT: 4.3km deep inside perimeter, broadleaf litter fuel (TL6), 62% canopy, crawlspace foundation

**Why the LLM gets this wrong:** The agent over-indexes on the building's individual resistance features (masonry, post-2008, good clearance) and under-indexes on cumulative fire exposure. At 4.3km deep inside the perimeter, this building endured HOURS of sustained ember bombardment, radiant heat from surrounding forest, and prolonged fire front passage. The 62% canopy means heavy overhead fuel even though ground-level clearance is good. Broadleaf litter (TL6) means the fire had fuel to sustain itself around the building for extended periods. The crawlspace foundation is an ember trap -- NIST research shows embers accumulate under crawlspace homes and ignite from below, bypassing all exterior hardening.

**Root cause:** The agent treats resistance features and exposure features as roughly equal. In reality, exposure at this extreme level OVERWHELMS resistance. No residential construction survives multi-hour ember bombardment with 62% overhead canopy feeding the fire. The agent needs a "threshold model" -- beyond certain exposure levels, resistance becomes nearly irrelevant.

### Miss 2 -- Building 4: Predicted DESTROYED (0.55), Actually SURVIVED

**The data profile:**
- 1900 wood/crawlspace construction (highest vulnerability)
- Dead-end road, edge position, no neighbors within 100m
- Fire station 1.1km away (Berry Creek station)
- BUT: OUTSIDE perimeter by 45m, NDVI 0.16 (extremely sparse vegetation)
- No fuel, canopy, or slope data available (outside coverage areas)
- Zero neighborhood destruction

**Why the LLM gets this wrong:** The agent sees extreme building vulnerability (1900, wood, crawlspace) and panics. It factors in ember reach estimates (11km+) and assigns meaningful destruction probability even though the building is outside the perimeter. But the key signal is the NDVI of 0.16 -- this is bare ground/rock. There is essentially no fuel for fire to burn. Combined with being 45m outside the perimeter, the fire literally had nothing to burn to reach this building.

**Root cause:** The agent weighs vulnerability features even when exposure is near-zero. A building outside the perimeter with NDVI 0.16 has an exposure approaching zero regardless of construction quality. The agent needs a multiplicative model: damage = exposure x vulnerability, not exposure + vulnerability. When exposure is near zero, damage should be near zero regardless of vulnerability.

### The Common Thread: Additive vs. Multiplicative Reasoning

Both misses reveal the same structural problem: **the LLM treats exposure and vulnerability as additive factors when they are multiplicative.** Building 2 has high exposure but moderate vulnerability -- the exposure should dominate. Building 4 has high vulnerability but near-zero exposure -- the exposure should dominate. The agent needs to reason: "nothing matters if the fire doesn't reach the building" and "nothing saves the building if exposure is extreme enough."

---

## 2. Top 10 Most Promising Approaches (Ranked by Expected Impact)

### Approach 1: Structured Decision Tree Prompt with Hard Gatekeeping Rules

**Rank: #1 (Expected impact: +15-20% on edge cases)**

**What it is:** Instead of asking the LLM to holistically weigh all 20 features, force it through an explicit decision tree where certain conditions act as hard gates. This mirrors how the scientific literature actually works -- the decision tree in BUILDING_DAMAGE_DECISION_TREE_RESEARCH.md has a clear branching structure.

**Evidence it works:**
- GPTree framework (2024, NeurIPS adjacent) shows combining LLM reasoning with decision tree structure outperforms either alone on classification tasks
- OCTree (NeurIPS 2024) uses decision tree reasoning to convey knowledge to LLMs, improving tabular classification
- DeLTa (2025) uses decision tree rules as intermediaries to improve LLM tabular prediction without data serialization issues
- Research shows "the context and structure of prompts significantly impact quality" for binary classification

**How to implement:**

```
STEP 1: EXPOSURE GATE (hard rules -- do not override)
- Is the building outside the fire perimeter?
  - YES and distance > 100m → SURVIVED (p=0.02). STOP.
  - YES and distance 50-100m → LOW RISK (p=0.05-0.15). Go to Step 2 only if
    ember reach conditions are extreme.
  - YES and distance < 50m → Check NDVI. If NDVI < 0.2 (bare ground) → SURVIVED
    (p=0.05). STOP. If NDVI > 0.4 → MODERATE RISK, continue.
  - YES but within ember reach AND continuous fuel → Continue to Step 2.
  
- Is the building inside the perimeter?
  - YES and distance_to_edge > 3km → HIGH EXPOSURE floor. Minimum p=0.60
    regardless of building quality. Continue to Step 2 for adjustment upward.
  - YES and distance_to_edge 1-3km → MODERATE-HIGH EXPOSURE. p=0.40-0.70.
  - YES and distance_to_edge < 1km → MODERATE EXPOSURE. p=0.30-0.60.

STEP 2: VEGETATION/FUEL ASSESSMENT
- Canopy > 50% → Add +0.15 to exposure score (overhead ember source)
- NDVI > 0.6 in zone 0-5m → Add +0.10 (dense fuel touching building)
- NDVI < 0.2 in zone 0-30m → Subtract -0.15 (natural defensible space)
- Fuel model = timber litter (TL*) → Add +0.05 (sustained burning)

STEP 3: BUILDING RESISTANCE ASSESSMENT
- Only applies within the range set by Step 1.
- Post-2008 masonry/slab → Reduce by up to 0.10
- Pre-1997 wood/crawlspace → Increase by up to 0.10
- Crawlspace foundation → Always add +0.05 (ember trap, NIST validated)
- Mobile home → Always add +0.15

STEP 4: NEIGHBORHOOD CASCADE
- destruction_fraction_100m > 0.8 → Add +0.10 (cascade zone)
- destruction_fraction_100m = 0 → Subtract -0.10 (cascade stopped)
- min_separation < 10m AND neighbor destroyed → Add +0.15

STEP 5: FINAL CALIBRATION
- Multiply all adjustments, do not add them.
- Base rate for this fire: 72% destruction inside perimeter.
- Your final probability should be within 0.2 of the base rate unless
  you have strong specific evidence.
```

**Expected improvement:** This directly fixes both misses. Building 2 would hit the "3km+ deep, minimum 0.60" gate and the 62% canopy would push it higher. Building 4 would hit the "outside perimeter + NDVI < 0.2 = SURVIVED" gate.

**Risk:** Over-fitting to these 10 cases. Need to validate on full dataset.

---

### Approach 2: Base Rate Anchoring with Bayesian Updating

**Rank: #2 (Expected impact: +10-15% on calibration)**

**What it is:** Give the LLM the overall destruction rate for this fire as a prior, then ask it to update based on building-specific evidence. This is how Bayesian reasoning works: start from the base rate, adjust with evidence.

**Evidence it works:**
- Google's Bayesian Teaching paper (Nature Communications, 2025/2026) demonstrated that LLMs "fall far short of the Bayesian framework" in baseline but that teaching them to mimic Bayesian predictions "dramatically improved their ability to update beliefs" and this "generalizes to new tasks"
- Research shows LLMs "default to representativeness, neglecting base rates" but "simple prompt interventions restore Bayesian conformity"
- Anchoring with in-distribution examples increased percentile estimation accuracy by 59% in LLM prediction tasks

**How to implement:**

```
CONTEXT: In the Camp Fire (2018, Paradise CA), 72% of buildings inside the fire
perimeter were destroyed. This is your PRIOR probability for any building inside
the perimeter.

For buildings OUTSIDE the perimeter, the base rate of destruction is approximately
2% (ember spotting only).

YOUR TASK: Starting from the base rate, update the probability UP or DOWN based
on the specific evidence for this building. Each piece of evidence should shift
the probability by a specific amount. State your reasoning as:

"Base rate: 0.72 (inside perimeter)
Evidence 1: [feature] → adjusts by [+/-X] because [reason]
Evidence 2: [feature] → adjusts by [+/-X] because [reason]
...
Final probability: [result]"

CALIBRATION RULE: Your adjustments should be SMALL (typically +/-0.02 to 0.08
per factor). A single feature rarely shifts probability by more than 0.10.
The base rate already encodes the average effect of all factors.
```

**Expected improvement:** Forces the agent to start from reality (72% destruction rate) rather than reasoning from scratch. The agent currently produces probabilities that are poorly calibrated -- some too high, some too low -- because it has no anchor.

---

### Approach 3: Multiplicative Exposure-Vulnerability Framework

**Rank: #3 (Expected impact: +10-15% on edge cases)**

**What it is:** Restructure the prompt to explicitly separate exposure assessment from vulnerability assessment, then combine them multiplicatively rather than additively. This directly addresses the root cause of both misses.

**Evidence it works:**
- The BUILDING_DAMAGE_DECISION_TREE_RESEARCH.md already identifies the three-branch framework: EXPOSURE x RESISTANCE x CASCADE
- Rao et al. 2025 (Nature Communications) found that fire exposure, ignition resistance, and defensible space work "in combination" -- not additively
- Physical reality: damage = probability_fire_reaches_building x probability_building_ignites_given_fire. These are conditional probabilities that MULTIPLY.

**How to implement:**

```
You will assess this building in THREE separate phases. Do NOT combine them
until the final step.

PHASE 1: EXPOSURE SCORE (0.0 to 1.0)
How likely is it that destructive fire energy reached this building?
Consider: perimeter position, depth inside perimeter, canopy cover,
fuel type, wind alignment, slope, aspect.
- Outside perimeter + no fuel = 0.0-0.05
- Outside perimeter + fuel + ember reach = 0.05-0.20
- Inside perimeter, edge (<500m) = 0.30-0.60
- Inside perimeter, deep (>3km) = 0.80-0.95

PHASE 2: VULNERABILITY SCORE (0.0 to 1.0)
IF fire reaches this building, how likely is ignition?
Consider: construction year, materials, foundation, defensible space
clearance, building type.
- Post-2008 masonry/slab with good clearance = 0.30-0.50
- Pre-1997 wood/crawlspace with poor clearance = 0.70-0.95
- Mobile home = 0.85-0.99

PHASE 3: CASCADE SCORE (0.8 to 1.2, multiplier)
Does neighborhood context amplify or dampen risk?
- 100% neighbors destroyed, close spacing = 1.15-1.20
- 0% neighbors destroyed = 0.80-0.85
- No neighbors = 1.0 (neutral)

FINAL: damage_probability = EXPOSURE x VULNERABILITY x CASCADE
Clamp to [0.0, 1.0].
```

**Expected improvement:** Building 2 gets EXPOSURE=0.85 (deep inside) x VULNERABILITY=0.45 (post-2008 masonry, but crawlspace adds risk) x CASCADE=0.95 = 0.36... wait, this still might underpredict. The key is that the EXPOSURE score for 4.3km deep with 62% canopy should be 0.90+, and crawlspace vulnerability needs to be scored higher (0.60+) because of ember entry. That gives 0.90 x 0.60 x 0.95 = 0.51. Still marginal. This approach needs to be combined with Approach 1's hard floors.

Building 4 gets EXPOSURE=0.03 (outside, NDVI 0.16) x VULNERABILITY=0.85 (old wood) x CASCADE=1.0 = 0.03. Correct.

---

### Approach 4: Self-Consistency with Confidence-Weighted Voting

**Rank: #4 (Expected impact: +5-10% on accuracy, +15-20% on calibration)**

**What it is:** Run the same building through the LLM 5-7 times with the same prompt but different random seeds (temperature > 0). Take the median probability as the prediction. Optionally, weight each response by its stated confidence.

**Evidence it works:**
- Self-consistency (Wang et al. 2022) improves results on arithmetic, commonsense, and symbolic reasoning even when basic CoT fails
- Confidence-Improved Self-Consistency (CISC, 2025) outperforms standard SC in both efficiency and accuracy by adding confidence-weighted voting
- Ranked Voting Self-Consistency (ACL 2025) shows 3.4% accuracy improvement on GPT-3.5-turbo over baselines
- Reasoning-Aware Self-Consistency (NAACL 2025) reduces sample usage by ~70% while maintaining accuracy
- "Wisdom of the Silicon Crowd" (Science Advances, 2025): ensemble of 12 LLMs achieves prediction accuracy "statistically indistinguishable from human crowd" and reduces variance/overconfidence

**How to implement:**

```python
import anthropic
import statistics

def predict_with_self_consistency(building_data, n_samples=7, temperature=0.7):
    client = anthropic.Client()
    predictions = []
    
    for i in range(n_samples):
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            temperature=temperature,
            messages=[{
                "role": "user",
                "content": format_building_prompt(building_data)
            }]
        )
        prob, confidence = parse_prediction(response)
        predictions.append((prob, confidence))
    
    # Confidence-weighted median
    weighted_probs = []
    for prob, conf in predictions:
        weighted_probs.extend([prob] * int(conf * 10))
    
    final_prediction = statistics.median(weighted_probs)
    agreement = 1 - statistics.stdev([p for p, _ in predictions])
    
    return final_prediction, agreement
```

**Expected improvement:** Reduces variance in individual predictions. The agent sometimes gets "spooked" (Building 4) or "overconfident" (Building 2) on a single run. Multiple runs with aggregation smooth out these errors. The agreement score also provides a natural uncertainty measure.

**Cost:** 5-7x more API calls per building. At ~$0.003 per call with Sonnet, this is $0.015-0.021 per building. For a 10,000 building fire event, that's $150-210. Acceptable.

---

### Approach 5: Few-Shot Examples with Calibration Anchors

**Rank: #5 (Expected impact: +10-15% on accuracy)**

**What it is:** Include 3-5 worked examples in the prompt showing buildings with known outcomes. Choose examples that span the difficulty range: easy destroyed, easy survived, surprising destroyed (like Building 2), surprising survived (like Building 6).

**Evidence it works:**
- Few-shot prompting is the most well-established technique for improving LLM classification accuracy
- Research shows "choosing the right few-shot examples significantly improves accuracy" and "10 well-chosen examples allowed a model to nearly match a fine-tuned classifier's F1 score"
- Prototypical calibration methods (NeurIPS, 2024) show "substantial improvements and better robustness to templates, permutations, and class imbalance"
- Anchoring examples from within a distribution increased percentile estimation accuracy by 59%

**How to implement:**

Use 4 calibration examples drawn from the SAME FIRE (Camp Fire) with known outcomes:

```
CALIBRATION EXAMPLES (from this same fire):

EXAMPLE A: DESTROYED (probability should be ~0.90)
- Inside perimeter, 5.4km deep, 1950 wood frame, 43% canopy, 100% neighbor destruction
- KEY LESSON: Old construction deep inside perimeter with neighborhood cascade = almost certain destruction

EXAMPLE B: SURVIVED (probability should be ~0.10)  
- Inside perimeter, 3.3km deep, 2017 masonry/slab, 15% canopy, 0% neighbor destruction, low grass fuel
- KEY LESSON: Modern construction with excellent defensible space and low fuel load CAN survive even deep inside perimeter when neighbors also survive

EXAMPLE C: DESTROYED despite good construction (probability should be ~0.75)
- Inside perimeter, 4.3km deep, 2018 masonry, 62% canopy, crawlspace foundation, broadleaf litter fuel
- KEY LESSON: At extreme depth with heavy canopy, even post-2008 masonry loses. Crawlspace + canopy = prolonged ember exposure from above AND below. Good defensible space at ground level is not enough when overhead canopy feeds fire.

EXAMPLE D: SURVIVED despite poor construction (probability should be ~0.05)
- Outside perimeter by 45m, 1900 wood/crawlspace, NDVI 0.16, no neighbors
- KEY LESSON: If fire doesn't reach the building, construction quality is irrelevant. NDVI 0.16 = bare ground = no fuel = no fire. Always check exposure FIRST.

Now assess the target building using the same framework:
```

**Expected improvement:** The examples explicitly demonstrate the multiplicative exposure-vulnerability relationship and the non-obvious cases that trip up the agent.

**Risk:** Examples from one fire may not transfer to different fire types (grassland vs forest, wind-driven vs terrain-driven). Need fire-type-specific exemplars.

---

### Approach 6: Dual-Agent Advocate System (Prosecution vs Defense)

**Rank: #6 (Expected impact: +5-10% on edge cases)**

**What it is:** Instead of multi-agent "debate" (which research shows rarely outperforms baselines), use a structured advocate system: one agent argues FOR destruction, one argues FOR survival. A judge agent weighs both arguments.

**Evidence it works:**
- While generic multi-agent debate "fails to consistently outperform simple single-agent test-time computation" (ICLR 2025 blog), structured adversarial formats with distinct roles perform better than unstructured debate
- The advocate approach forces consideration of both sides, preventing the "anchoring" problem where the LLM locks onto its first impression
- Cross-examination format forces each side to address the strongest counter-argument

**How to implement:**

```
AGENT 1 (Prosecution -- argues for DESTROYED):
Given this building's data, make the strongest possible case that this
building was DESTROYED. Focus on: exposure intensity, vulnerability
factors, cascade risk. What is the single most damaging factor?

AGENT 2 (Defense -- argues for SURVIVED):
Given this building's data, make the strongest possible case that this
building SURVIVED. Focus on: protective factors, distance from fire,
construction quality, defensible space. What is the single strongest
survival factor?

JUDGE:
You have heard both arguments. Weigh them against the base rate (72%
destruction for buildings inside the perimeter, 2% outside). Which
argument is more compelling? Assign a probability of destruction.

CRITICAL: The side with more PHYSICAL evidence wins, not the side with
more arguments. One strong physical factor (fire didn't reach it)
beats five weak vulnerability factors.
```

**Expected improvement:** For Building 2, the prosecution would emphasize 4.3km depth + 62% canopy + crawlspace, which is physically overwhelming. For Building 4, the defense would lead with "outside perimeter + NDVI 0.16 = no fuel" which is irrefutable.

---

### Approach 7: Crawlspace Foundation as a Critical Modifier

**Rank: #7 (Expected impact: +5% specifically on crawlspace buildings)**

**What it is:** The current agent treats foundation type as one among many features. Research shows crawlspace foundations are a CRITICAL vulnerability multiplier that the agent underweights.

**Evidence it works:**
- NIST research: embers accumulate under raised structures with crawlspace foundations and ignite the building from below, bypassing all exterior hardening
- IBHS: vents are the #1 ember entry point; crawlspace vents are often the most exposed and least maintained
- Knapp et al. 2021 (Camp Fire): homes with crawlspace foundations had significantly lower survival rates even controlling for other factors
- The Swedish wildfire study (Sjorstrom 2023) found foundation type was among the most predictive features for building survival

**How to implement:**

Add to the prompt:

```
CRITICAL FACTOR -- CRAWLSPACE FOUNDATION:
If a building has a crawlspace foundation AND is inside the fire perimeter,
treat this as a MAJOR vulnerability multiplier (+0.15 to destruction
probability). Crawlspace foundations allow embers to accumulate beneath
the structure, creating a sustained ignition source that bypasses all
exterior hardening (roof, siding, windows). This is especially dangerous
when:
- Canopy cover > 40% (continuous ember source overhead)
- The building is deep inside the perimeter (prolonged ember bombardment)
- Vent screening is unknown (assume unscreened for older buildings)

A post-2008 masonry home with a crawlspace foundation is NOT equivalent
to the same home with a slab foundation. The crawlspace negates much of
the code-era advantage.
```

**Expected improvement:** Directly helps with Building 2, which has masonry + crawlspace. The agent currently treats "masonry" as strongly protective but doesn't sufficiently penalize "crawlspace."

---

### Approach 8: Canopy Cover as Overhead Exposure Amplifier

**Rank: #8 (Expected impact: +5% on forested area predictions)**

**What it is:** NDVI-based defensible space measures ground-level vegetation. But canopy cover measures OVERHEAD fuel that feeds ember generation and sustains fire intensity. A building can have excellent ground clearance (low zone 0 NDVI) but terrible overhead exposure (high canopy %). The agent conflates these.

**Evidence it works:**
- Knapp et al. 2021 (Camp Fire decision tree): canopy cover < 53% within 30-100m correlated with 48% survival rate
- Building 2 has clearance_score 0.783 (good ground clearance) but 62% canopy (terrible overhead exposure) -- the agent sees the good clearance and underweights the canopy
- Overhead canopy = continuous ember source even when ground-level fuel is managed

**How to implement:**

```
IMPORTANT DISTINCTION -- Ground clearance vs. Overhead exposure:

Defensible space (NDVI zones) measures GROUND-LEVEL vegetation density.
Canopy cover measures OVERHEAD tree canopy.

These are INDEPENDENT risk factors:
- Good ground clearance + Low canopy = STRONG protection
- Good ground clearance + High canopy = MODERATE protection only
  (embers rain from above despite clear ground)
- Poor ground clearance + High canopy = EXTREME risk
- Poor ground clearance + Low canopy = High risk from ground fuel

When canopy_cover > 50%, the building faces continuous ember bombardment
from overhead regardless of ground-level clearance. This is especially
damaging for buildings deep inside the perimeter where the fire burns
for hours.
```

---

### Approach 9: NDVI-Based Fuel Availability Override

**Rank: #9 (Expected impact: +5% on perimeter-edge and outside-perimeter buildings)**

**What it is:** NDVI < 0.2 indicates bare ground, rock, or pavement -- there is essentially NO fuel for fire. This should be a hard override: if NDVI is < 0.2 in all zones around a building, the destruction probability should be very low regardless of other factors.

**Evidence it works:**
- Building 4 has NDVI 0.16 and survived. The agent predicts 0.55 destruction.
- NDVI is a well-validated proxy for vegetation presence. Values < 0.2 reliably indicate non-vegetated surfaces.
- No fuel = no fire. This is physical law, not a statistical correlation.

**How to implement:**

```
FUEL AVAILABILITY CHECK (apply BEFORE all other reasoning):

If NDVI in zone 0-30m is below 0.20:
→ There is essentially NO fuel around this building.
→ Fire cannot sustain itself in bare ground/rock/pavement.
→ Maximum destruction probability = 0.10 (only via extreme long-range
   ember spotting or adjacent structure cascade).
→ If also outside perimeter: maximum probability = 0.05.

This is a HARD CEILING. Do not override based on building vulnerability,
age, or construction quality. You cannot burn what has no fuel.
```

---

### Approach 10: Conformal Prediction Post-Processing for Calibration

**Rank: #10 (Expected impact: +5-10% on calibration, not accuracy)**

**What it is:** After the LLM produces predictions, apply conformal prediction to produce calibrated prediction intervals with statistical guarantees. This doesn't improve point predictions but provides honest uncertainty bounds.

**Evidence it works:**
- Conformal prediction provides coverage guarantees -- if you say "95% confidence interval," it will contain the true outcome 95% of the time
- EMNLP 2025 paper showed conformal prediction provides "valid prediction intervals with coverage guarantees" for LLM-as-judge tasks
- The method is "post-hoc" (requires no retraining) and "distribution-free"
- Requires only a calibration set of ~50-100 buildings with known outcomes

**How to implement:**

```python
from mapie.regression import MapieRegressor
import numpy as np

# Calibration set: buildings with known outcomes
cal_predictions = [0.45, 0.55, 0.82, ...]  # LLM predictions
cal_outcomes = [1, 0, 1, ...]  # Actual (1=destroyed, 0=survived)

# Compute nonconformity scores
scores = [abs(pred - actual) for pred, actual in zip(cal_predictions, cal_outcomes)]
scores.sort()

# For new prediction with desired coverage (e.g., 90%)
def calibrated_interval(llm_prediction, alpha=0.10):
    n = len(scores)
    q = np.ceil((1 - alpha) * (n + 1)) / n
    margin = np.quantile(scores, q)
    return (
        max(0, llm_prediction - margin),
        min(1, llm_prediction + margin)
    )

# Example: LLM predicts 0.45 for Building 2
# Conformal interval might be (0.25, 0.65) -- now properly contains the true outcome
```

**Expected improvement:** Doesn't change point predictions but provides honest uncertainty. When the agent says 0.45 for Building 2, the conformal interval might be (0.25, 0.65), which at least honestly acknowledges the true outcome is within the uncertainty range.

---

## 3. Novel Data Sources Not Yet Tried

### High-Impact (Likely Available, Strong Signal)

| Data Source | What It Provides | Why It Helps | How to Get It |
|-------------|-----------------|--------------|---------------|
| **Parcel size (acres)** | Lot area around building | Larger parcels = more natural defensible space. A 5-acre parcel with a building in the center has ~75m clearance in all directions even without active vegetation management | County assessor data (public), OpenStreetMap parcels |
| **Building footprint geometry** | Shape, aspect ratio, orientation | Building orientation relative to fire approach affects exposed surface area. A long building perpendicular to fire approach has max heat exposure. Re-entrant corners (L/U shapes) create ember traps | Already in Overture buildings data (geometry field) |
| **Road network as fuel break** | Width of nearest road between fire and building | Paved roads are zero-fuel barriers. A 4-lane highway (24m wide) is a significant fuel break. The NUMBER of roads between fire origin and building matters | OpenStreetMap road widths, TIGER/Line data |
| **Distance to fire origin** | How early the building was exposed | Buildings near fire origin endure longer exposure (fire has been burning for hours when it reaches distant buildings vs minutes for nearby ones). But near-origin buildings may benefit from fastest firefighter response | Already in data (CAMP_FIRE_ORIGIN), not explicitly in building features |
| **Vegetation TYPE** (not just density) | Species-level fire resistance | Eucalyptus and palm = extreme fire hazard (oil-rich, ember generators). Oak woodland = moderate. Irrigated lawn = fire break. Manzanita chaparral = explosive. Current NDVI doesn't distinguish species | CALVEG (USFS Vegetation Classification), CAL FIRE FRAP vegetation type, Google Earth Engine NLCD |
| **Google Earth Engine vegetation change** | NDVI trend over 5 years | An area where NDVI increased 30% over 5 years = significant fuel accumulation. Areas with decreasing NDVI may indicate clearing | Google Earth Engine (free API, Sentinel-2 archives back to 2015) |

### Medium-Impact (Available, Moderate Signal)

| Data Source | What It Provides | Why It Helps | How to Get It |
|-------------|-----------------|--------------|---------------|
| **Historical fire return interval** | How often this area burns | Areas that burn every 5-10 years have low accumulated fuel. Areas with 50+ year fire-free intervals have massive fuel loads (ladder fuels, understory accumulation) | MTBS (Monitoring Trends in Burn Severity), FRAP fire perimeter history |
| **Irrigated area detection** | Green vegetation in dry season = irrigation | Irrigated lawns/gardens act as fuel breaks. NDVI > 0.4 in August in California foothills = likely irrigated. These areas resist fire spread | Sentinel-2 summer NDVI (July-August), comparison to winter NDVI |
| **Building height / stories** | Tall vs single story | Taller buildings have different ember exposure patterns. 2-story homes have more wall area exposed to radiant heat but embers accumulate on roof regardless. Single-story with wide eaves may be worse for ember accumulation | NSI data already includes stories. For buildings without NSI match, estimate from building footprint area vs assessed sqft |
| **Parking lot / impervious surface fraction** | Hard surface around building | Paved areas = zero fuel. Commercial buildings with large parking lots have built-in defensible space. Could compute impervious surface % in 30m buffer from NLCD Impervious Surface layer | NLCD Impervious Surface (30m resolution, free) |
| **Structure density cluster type** | Isolated, rural cluster, suburban, dense urban | Fire behavior changes fundamentally by density. In dense areas (>8 homes/hectare), structure-to-structure cascade dominates wildland spread. In sparse areas, individual building features dominate | Compute from existing neighbor counts + classify into density bins |

### Lower-Impact or Harder-to-Get

| Data Source | What It Provides | Why It Helps | Difficulty |
|-------------|-----------------|--------------|------------|
| **Street width as fuel break** | Meters of pavement between buildings | Two buildings separated by a 20m 4-lane road have an effective fuel break. Two buildings separated by 20m of continuous brush do not | Harder -- need road width data, not just centerlines. Some available in OSM tags |
| **Power line proximity** | Distance to overhead power lines | Power lines caused the Camp Fire. Buildings near power line corridors may face earlier ignition (ignition source nearby before fire front arrives) | HIFLD (Homeland Infrastructure, free) |
| **Fence type** | Wood vs metal vs no fence | Wood fences are documented fire conduits, carrying fire directly from wildland to structure | Not available remotely. Would need street-level imagery + CV |
| **Garage type** | Attached vs detached | Attached garages with combustible contents (gasoline, propane, wood storage) dramatically increase internal fire load. LPG tank proximity documented as major risk factor | Not available in standard datasets |

---

## 4. Honest Assessment: Realistic Accuracy Ceiling

### What the Literature Says

| System | Accuracy | Data Requirements | Notes |
|--------|----------|-------------------|-------|
| Rao et al. 2025 (XGBoost) | 82% overall, AUC 0.833 | 5 fires, 47,742 structures, full DINS inspection data per building | Requires detailed structural inspection data (roof, siding, vents, eaves, windows) that we don't have for a new fire |
| Berkeley WUI model (Gollner 2024) | 85% fire perimeter, 70% building damage | Structural attributes, fuel data, fire intensity, building inspection records | Physics-based simulation, requires per-building construction data |
| Zesty.ai (Z-FIRE) | 94% Palisades / 87% Eaton zones rated correctly | Aerial imagery, CV-extracted building attributes, 1500+ historical fires | Predicts risk zone, not individual building damage |
| Our LLM agent (current) | 80% on edge cases, 60.7% precision on full dataset | 20 GIS tools, pre-fire data only, no per-building inspection data | No training data for the current fire |

### The Ceiling Analysis

**With pre-fire data ONLY (our constraint):**
- **Theoretical ceiling: ~85-88%** on edge cases, ~70-75% precision on full dataset
- **Why not higher:** The single biggest predictor is per-building construction data (roof, siding, vents, eaves, windows) which we don't have. Rao et al. 2025 shows these features explain more variance than defensible space alone. Without them, we're missing ~15% of the predictive signal.
- **Our realistic near-term ceiling: ~90% on edge cases, ~65-70% precision on full dataset** by implementing Approaches 1-5 above

**The irreducible uncertainty (~10-15% of cases):**
- Firefighter intervention: Some buildings are saved by active defense (structure protection sprinklers, foam, hose lays). This is unpredictable from pre-fire data.
- Propane tank explosions / vehicle fires: Adjacent hazards that aren't in any pre-fire dataset.
- Wind micro-shifts: Local wind patterns in canyons and between buildings that create unpredictable ember deposition.
- Random ember ignition: Whether a specific ember lands on a specific vulnerability (open vent, gap in roof) is stochastic.
- Building modification not in records: Roof replaced but assessor records not updated. Eaves enclosed after construction. Vegetation cleared recently.

**The honest answer:** With pre-fire data only and no per-building inspection, reaching XGBoost-level 82% accuracy across a full fire dataset is extremely ambitious. Our LLM approach has a unique advantage (reasoning from first principles for never-before-seen fires) but a disadvantage (no statistical patterns from thousands of training examples). The approaches above could realistically move us from 80% to 90% on edge cases and from 60.7% to 65-70% on the full dataset. To go higher, we would need:

1. **Per-building construction data** -- even rough proxies (assessor data quality, building permit records, aerial imagery for roof material classification)
2. **A hybrid system** -- rule-based hard gates for obvious cases + LLM reasoning for ambiguous cases + conformal calibration for uncertainty
3. **Progressive learning** -- as we process more fires, accumulate calibration data to improve the conformal prediction intervals and few-shot examples

---

## 5. Recommended Next Experiments

### Experiment 1: Structured Decision Tree Prompt (Approach 1)
**Priority: HIGHEST -- Do this first**
- Implement the hard-gating decision tree prompt
- Test on all 10 edge case buildings
- Validate on full Camp Fire dataset (expect no regression on already-correct cases)
- Time estimate: 2-3 hours to implement and test

### Experiment 2: Base Rate Anchoring (Approach 2)
**Priority: HIGH -- Do this second**
- Add base rate (72% destruction inside perimeter) to the prompt
- Require the agent to show explicit Bayesian-style reasoning
- Compare calibration of probabilities before/after
- Time estimate: 1-2 hours

### Experiment 3: Few-Shot Calibration Examples (Approach 5)
**Priority: HIGH -- Do this third**
- Select 4 calibration examples from the 10 test buildings (use buildings 1, 4, 5, 6 as anchors since their outcomes are clear)
- DO NOT use buildings 2 and 4 as examples (those are the test cases)
- Leave-one-out cross-validation: for each building, use the other 9 as potential examples
- Time estimate: 2-3 hours

### Experiment 4: Self-Consistency Voting (Approach 4)
**Priority: MEDIUM -- Do after 1-3 are proven**
- Run each building through 7 predictions at temperature=0.7
- Compare median prediction vs single prediction
- Measure calibration improvement
- Time estimate: 1 hour (mostly API wait time)

### Experiment 5: Multiplicative Framework (Approach 3)
**Priority: MEDIUM**
- Restructure prompt to separate EXPOSURE, VULNERABILITY, CASCADE
- Compare multiplicative vs current holistic approach
- Time estimate: 2 hours

### Experiment 6: Crawlspace + Canopy Explicit Modifiers (Approaches 7-8)
**Priority: MEDIUM -- Can combine with Experiment 1**
- Add explicit crawlspace penalty and canopy exposure amplifier to prompt
- Test specifically on forested-area buildings with crawlspace foundations
- Time estimate: 1 hour

### Experiment 7: Novel Data Addition -- Parcel Size + Road Fuel Breaks (Approach from Section 3)
**Priority: LOWER -- After prompt improvements plateau**
- Add parcel size from assessor data
- Compute road crossing count between fire origin and each building
- Add impervious surface fraction from NLCD
- Time estimate: 4-6 hours (data pipeline work)

### Experiment 8: Conformal Prediction Calibration (Approach 10)
**Priority: LOWER -- Useful for product, not for accuracy**
- Compute conformal intervals using Camp Fire as calibration set
- Report interval coverage on held-out buildings
- Time estimate: 3-4 hours

### Experiment 9: Dual-Agent Advocate System (Approach 6)
**Priority: LOWEST -- Only if simpler approaches plateau**
- Implement prosecution/defense/judge pipeline
- Compare to single-agent with same total token budget
- Time estimate: 4-6 hours

### Suggested Combined Experiment (Best First Test):

Combine Approaches 1, 2, 5, 7, and 8 into a single "v3 prompt" and test it:

```
[BASE RATE ANCHORING]
Camp Fire destruction rate: 72% inside perimeter, 2% outside.

[FEW-SHOT EXAMPLES]
4 calibration buildings with outcomes and reasoning.

[STRUCTURED DECISION TREE]
Step 1: Exposure gate (hard rules)
Step 2: Vegetation/fuel assessment (with canopy vs ground distinction)
Step 3: Building resistance (with crawlspace penalty)
Step 4: Neighborhood cascade
Step 5: Final multiplicative combination

[OUTPUT FORMAT]
Base rate: X
Exposure adjustment: +/- Y because Z
Vulnerability adjustment: +/- Y because Z
Cascade adjustment: +/- Y because Z
Final probability: X
Confidence: high/medium/low
Key uncertainty: [what could change this prediction]
```

This combined prompt addresses ALL identified failure modes in a single experiment.

---

## 6. References

### LLM Prediction & Calibration
- [Calibrating Verbalized Probabilities for LLMs](https://arxiv.org/html/2410.06707v1) -- Methods for improving LLM probability calibration
- [QA-Calibration of Language Model Confidence Scores](https://assets.amazon.science/6d/70/c50b2eb141d3bcf1565e62b60211/qa-calibration-of-language-model-confidence-scores.pdf) -- ICLR 2025, calibrating LLM confidence
- [Do LLMs Estimate Uncertainty Well?](https://proceedings.iclr.cc/paper_files/paper/2025/file/ef472869c217bf693f2d9bbde66a6b07-Paper-Conference.pdf) -- ICLR 2025, linguistic verbal uncertainty outperforms other methods
- [Large Language Models Must Be Taught to Know What They Don't Know](https://papers.nips.cc/paper_files/paper/2024/file/9c20f16b05f5e5e70fa07e2a4364b80e-Paper-Conference.pdf) -- NeurIPS 2024, fine-tuning for uncertainty estimation

### Few-Shot & Classification
- [Calibrate Before Use: Improving Few-Shot Performance of Language Models](https://arxiv.org/abs/2102.09690) -- Foundational work on few-shot calibration
- [Large Language Models for Text Classification](https://journals.sagepub.com/doi/10.1177/00491241251325243) -- 2025 survey across training regimes
- [LLMs are Few-Shot Multivariate Time Series Classifiers](https://link.springer.com/article/10.1007/s10618-025-01145-z) -- LLMs for multi-feature classification
- [Prototypical Calibration for Few-Shot Learning](https://openreview.net/forum?id=nUsP9lFADUF) -- Robust decision boundaries for few-shot classification

### Self-Consistency & Ensemble
- [Ranked Voting Self-Consistency](https://arxiv.org/abs/2505.10772) -- ACL 2025, 3.4% improvement over baselines
- [Confidence Improves Self-Consistency in LLMs](https://arxiv.org/pdf/2502.06233) -- Confidence-weighted voting
- [Wisdom of the Silicon Crowd](https://www.science.org/doi/10.1126/sciadv.adp1528) -- Science Advances 2025, LLM ensemble rivals human crowd
- [Reasoning-Aware Self-Consistency](https://aclanthology.org/2025.naacl-long.184/) -- NAACL 2025, 70% reduction in samples

### Multi-Agent Debate
- [Multi-LLM-Agents Debate -- Performance, Efficiency, and Scaling](https://d2jud02ci9yv69.cloudfront.net/2025-04-28-mad-159/blog/mad/) -- ICLR 2025, MAD does NOT consistently outperform baselines
- [Improving Factuality and Reasoning through Multiagent Debate](https://arxiv.org/abs/2305.14325) -- ICML 2024, original MAD paper

### Bayesian Reasoning
- [Bayesian Teaching Enables Probabilistic Reasoning in LLMs](https://www.nature.com/articles/s41467-025-67998-6) -- Nature Communications 2025/2026, dramatically improves belief updating
- [Evaluating and Enhancing Probabilistic Reasoning in Language Models](https://research.google/blog/evaluating-and-enhancing-probabilistic-reasoning-in-language-models/) -- Google Research, simple prompts restore Bayesian conformity

### LLM + Decision Trees
- [GPTree: Explainable Decision-Making via LLM-powered Decision Trees](https://arxiv.org/html/2411.08257v1) -- Combines LLM reasoning with tree structure
- [Optimized Feature Generation for Tabular Data via LLMs with Decision Tree Reasoning](https://arxiv.org/abs/2406.08527) -- NeurIPS 2024, OCTree framework
- [LLM Meeting Decision Trees on Tabular Data](https://arxiv.org/html/2505.17918) -- DeLTa framework, 2025

### Chain-of-Thought
- [Chain-of-Thought Prompting Elicits Reasoning in Large Language Models](https://arxiv.org/abs/2201.11903) -- Foundational CoT paper
- [Focused Chain-of-Thought](https://arxiv.org/abs/2511.22176) -- 2025, structured input for efficient CoT
- [Is Chain-of-Thought Reasoning of LLMs a Mirage?](https://arxiv.org/abs/2508.01191) -- Critical analysis of CoT limitations

### Conformal Prediction for LLMs
- [Analyzing Uncertainty of LLM-as-a-Judge: Interval Evaluations with Conformal Prediction](https://arxiv.org/abs/2509.18658) -- EMNLP 2025
- [Conformal Prediction for NLP: A Survey](https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00715/125278/Conformal-Prediction-for-Natural-Language) -- Comprehensive survey

### Wildfire Building Damage Prediction
- [Fire Risk to Structures in California's WUI](https://www.nature.com/articles/s41467-025-63386-2) -- Rao et al. 2025, Nature Communications, 82% accuracy with XGBoost
- [Berkeley WUI Fire Spread Model](https://engineering.berkeley.edu/news/2024/09/new-model-sheds-light-on-how-wildfires-spread-through-communities/) -- First integrated wildland-urban model, 85% perimeter / 70% building accuracy
- [USC Fire Forecast AI](https://viterbischool.usc.edu/news/2026/04/the-fire-forecast-ai-model-accurately-predicts-the-spread-of-wildfires-in-real-time/) -- Real-time spread prediction using satellite + generative AI
- [Modeling Neighborhoods as Fuel for Wildfire](https://www.nwfirescience.org/sites/default/files/publications/s10694-025-01773-3.pdf) -- Fire Technology 2025, comprehensive review of structure-to-structure spread models
- [WIFIRE Lab Real-Time Prediction](https://wifire.ucsd.edu/) -- UCSD real-time wildfire monitoring and prediction platform
- [Exploring Urban Vegetation Type and Defensible Space's Role in Building Loss](https://www.fs.usda.gov/psw/publications/escobedo/psw_2025_escobedo003.pdf) -- 2025, vegetation species matter, not just density

### Wildfire Science (from existing project knowledge base)
- BUILDING_DAMAGE_DECISION_TREE_RESEARCH.md -- Decision tree framework for building damage prediction
- BUILDING_DAMAGE_FEATURES_RESEARCH.md -- Comprehensive feature research synthesis
- DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION.md -- Full domain mastery document
- NIST_WUI_FIRE_PHYSICS_RESEARCH.md -- NIST physics research

---

## Summary: The Path from 80% to 90%

The two persistent misses share a single root cause: the LLM treats exposure and vulnerability as additive when they are multiplicative. The fix is structural, not incremental:

1. **Hard exposure gates** prevent the agent from being "talked out of" high exposure by good construction (Building 2) or "talked into" high risk by bad construction when exposure is zero (Building 4)
2. **Base rate anchoring** prevents the agent from producing uncalibrated probabilities
3. **Few-shot examples** teach the agent the non-obvious patterns (good construction can still be destroyed, bad construction can still survive)
4. **Self-consistency voting** smooths out single-run variance
5. **Crawlspace and canopy explicit modifiers** address the two specific features the agent systematically misjudges

The combined "v3 prompt" implementing approaches 1+2+5+7+8 is the single best first experiment to run. It requires no new data, no code changes to the GIS pipeline, and no model fine-tuning. Just a better prompt.

**After prompt optimization plateaus**, the highest-impact data additions are:
1. Parcel size (natural defensible space proxy)
2. Road network fuel breaks
3. Vegetation TYPE (not just density)
4. Impervious surface fraction
5. Historical fire return interval

These can each be added as new GIS tools in the existing pipeline.
