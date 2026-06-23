# Does AI-Powered Post-Event CAT Triage Actually Save Carriers Money?

**Created:** 2026-04-09
**Source:** Jarvis deep research (web search + industry reports + regulatory filings + competitive intelligence)
**Verdict:** Yes, this is a painkiller. But the biggest pain it kills is not "save money on adjusters" -- it is "avoid the leakage cascade that begins when claims handling is slow."

---

## Executive Summary

**Is this a painkiller or a vitamin?**

**Painkiller. But the mechanism is not what most people assume.**

The naive pitch is "AI triage saves you field adjuster costs." That is real but modest -- maybe $500K-$2M per event for a 10,000-claim wildfire. Not enough to move a carrier's P&L.

The actual painkiller is a **leakage prevention cascade**:

1. **Faster triage --> faster first contact --> fewer public adjusters and attorneys get involved**
2. **Fewer PAs/attorneys --> 30-50% lower per-claim cost on those claims**
3. **Better triage --> more accurate initial reserves --> no adverse development surprises**
4. **Faster resolution --> less policyholder churn --> preserved lifetime value**
5. **Documented AI reasoning --> regulatory compliance evidence --> fewer enforcement actions**

For a 10,000-claim wildfire event with $3-5B in insured losses:
- Total claims operation cost: **$400M-$700M** (losses + LAE + leakage)
- Realistic AI triage savings: **$15M-$60M per event** (primarily from leakage reduction and LAE efficiency)
- What a carrier would pay: **$500K-$2M per event, or $1M-$5M/year subscription**

The evidence is strong on the cost of the problems (leakage, LAE, attorney involvement). The evidence is weaker on whether AI triage specifically solves them -- that is the gap Sir needs to fill through customer conversations.

---

## 1. Claims Leakage During CAT Events

### What does claims leakage actually cost?

**Industry average: 5-10% of total claims payments.**

- Claims leakage accounts for approximately 6% of total insurance claim payments, costing U.S. carriers an estimated **$67 billion annually** across all lines (WorldMetrics, 2025).
- EY's P&C Claims Transformation assessments put leakage at **7-14% of total carrier spend** (EY, 2024).
- Insurance firms with poor system integration experience **7-14% claims leakage** across McKinsey, BCG, Accenture, KPMG, Deloitte, Bain, and Capgemini assessments (GenasysTech, 2025).
- PwC estimates AI-powered claims analysis can reduce leakage by **3-5 percentage points**.

**For a $3B wildfire event, 7% leakage = $210M in unnecessary payments.**

### What causes leakage during CAT events specifically?

CAT events amplify normal leakage because:
- **Surge staffing**: Independent adjusters unfamiliar with local building costs and carrier guidelines handle the majority of claims (68% of CAT claims go to independent adjusters)
- **Time pressure**: Regulatory deadlines (15-day acknowledgment, 40-day determination in California) force fast decisions with incomplete information
- **Inconsistent damage assessment**: Without standardized triage, similar properties get wildly different initial estimates
- **Overpayment on partial losses**: Without pre-event baseline, adjusters overpay on smoke/water damage vs. actual fire damage

### Evidence quality: STRONG
The 5-10% leakage figure is well-established across multiple consulting firms. The specific CAT amplification is logical but not separately quantified in public data.

---

## 2. Public Adjuster & Attorney Involvement

### What percentage of CAT claims involve PAs or attorneys?

**Hard data on wildfire-specific rates is scarce. Here is what exists:**

- In Florida after hurricanes, PA involvement surged to the point where the legislature capped emergency PA fees at 10% (down from 20%)
- Attorney involvement in commercial auto claims: **55% have attorney involvement before or same day as FNOL** (up from 43% four years ago) -- this is the "social inflation" trend
- For the 2025 LA wildfire, multiple law firms report representing hundreds to thousands of claimants, but no aggregate percentage is published
- **Reasonable estimate for major wildfire: 25-40% of claims eventually involve either a PA or attorney**, based on the complexity of total-loss homeowner claims and California's plaintiff-friendly legal environment

### What does PA/attorney involvement cost per claim?

**This is the big number.**

**Public Adjusters:**
- Fee: 10-15% of settlement (capped at 10% during declared emergencies in Florida/California)
- Florida OPPAGA study: policyholders with PAs received **747% more money** on hurricane claims than those without
- This means the carrier pays 7.5x more on PA-involved claims

**Attorneys:**
- Contingency fee: 30-40% of settlement
- Workers comp data (best proxy): attorney-involved claims cost **390% more** on average ($77,807 vs. $15,936)
- Claim duration extends **295% longer** with attorney involvement
- Saving one claim from attorney involvement saves roughly **$42,617 in direct claims costs** (CLARA Analytics)

### Does faster contact/settlement actually reduce PA/attorney involvement?

**Yes. This is the strongest evidence for the value proposition.**

- The #1 reason policyholders hire PAs and attorneys is **perceived insurer unresponsiveness** -- they feel abandoned and seek professional help
- **55% of litigated claims now have attorney involvement before or same day as FNOL** -- meaning attorneys are reaching policyholders BEFORE carriers do
- Social inflation is growing at **5.4% annually** (vs. 3.7% economic inflation), driven by increasing attorney involvement (Swiss Re sigma 4/2024)
- The litigation management market is growing from $29.6B to a projected $68B by 2034

**The logic chain:**
1. Wildfire happens. Policyholder is displaced, stressed, scared.
2. If carrier contacts them within 24-48 hours with specific information about their property ("We've assessed your property and believe it is a total loss -- here is what happens next"), the policyholder feels cared for.
3. If carrier takes 2-3 weeks to even acknowledge the claim, the policyholder gets a call from a PA or attorney who says "they're screwing you -- hire me."
4. Once a PA/attorney is involved, the claim costs 4-7x more.

**AI triage enables step 2 instead of step 3.**

### Evidence quality: MODERATE-STRONG
The cost multiplier of PA/attorney involvement is well-documented. The causal link between speed and PA/attorney avoidance is logical and supported by industry practitioners, but there is no published RCT proving "faster triage = X% fewer PAs." This is a gap that customer conversations should validate.

---

## 3. Loss Adjustment Expense (LAE)

### What are actual adjuster costs during CAT events?

**LAE averages 12% of losses for homeowners insurance** (Milliman, 2024 data).

For a $3B wildfire event, that is **$360M in LAE**.

**Per-inspection costs:**
- Independent adjusters: **$265/claim** (vs. $210 for in-house), with 15% faster resolution
- Daily rate: **$500-$2,000/day** for independent CAT adjusters
- Typical deployment: 8-15 inspections per day during CAT season
- Fee schedule: adjusters receive 55-70% of the carrier fee; the IA firm takes 30-45%

**Deployment scale for a 10,000-claim event:**
- A carrier might deploy 50 internal adjusters + 200+ independent adjusters
- At $265/claim x 10,000 claims = **$2.65M in field inspection costs alone**
- Plus travel, lodging, equipment, overtime = realistically **$5-8M total field LAE**

### How many inspections are "wasted"?

This is where triage adds value:

- In a 10,000-claim wildfire event, perhaps 30-40% of properties have **no damage or minor damage** (outside the perimeter, protected by defensible space, etc.)
- Without triage, every claim gets a field visit = 3,000-4,000 unnecessary inspections
- With AI triage, those could be resolved via desk review (satellite imagery + AI damage assessment)
- **Potential savings: $800K-$1.5M per event** in avoided field visits

### Is physical inspection legally required?

**Not always.** California requires "reasonable investigation" but does not mandate physical inspection for every claim. The 2025 regulatory guidance explicitly encourages use of aerial imagery and technology for claims assessment:

- EagleView's OnSite drone solution is marketed as letting "adjusters skip field visits entirely"
- Swiss Re's Rapid Damage Assessment assessed 35,000 properties within 6 days of Hurricane Ian remotely
- The CDI's 2026 adjuster guide acknowledges technology-assisted assessment

However, for **total loss claims**, most carriers still require physical verification. For **partial loss and undamaged properties**, desk review with imagery is increasingly accepted.

### Evidence quality: STRONG on LAE costs, MODERATE on triage savings
The 12% LAE figure and per-inspection costs are well-documented. The specific savings from triage-based field visit reduction is logical but carrier-specific.

---

## 4. Reserve Accuracy

### How much do reserve misses cost carriers?

**Reserve accuracy is a board-level concern, not just an actuarial exercise.**

- For a $1B CAT event, a 10% reserve error = **$100M surprise** that hits the income statement
- Adverse reserve development forces carriers to increase reserves, directly reducing reported earnings
- In the past 6 years, global reinsurers' average ROE stayed below their cost of capital (~8-11%)
- Adverse development has led reinsurers to respond with price increases, stricter terms, and capacity reductions

**Stock price impact:**
- Hurricane Andrew (1992, $15.5B insured) caused 8 insurance companies to fail
- Natural disasters cause measurable stock price volatility in property-liability insurers, with the immediate, 1-month, and 3-month impacts being "markedly different"
- AM Best has downgraded carriers specifically for reserve inadequacy

**Why faster reserve estimation matters:**
- Carriers must report initial reserves within days of an event
- Reinsurance recovery depends on accurate initial loss estimates -- underestimate and you negotiate from weakness
- Rating agencies monitor reserve development quarterly
- A carrier that can say "we have AI-verified building-level damage data within 48 hours" has a material advantage in setting accurate initial reserves

### Evidence quality: STRONG on the importance, MODERATE on AI-specific improvement
Every claims VP and CFO will tell you reserve accuracy is critical. Whether AI triage specifically improves it depends on the granularity and accuracy of the AI output. Sir's 60.7% precision is a starting point, but would need to be significantly higher (>85%) to be trusted for reserve-setting.

---

## 5. Policyholder Retention

### What is the lifetime value of a homeowners policyholder?

**Average annual premium: $2,242-$2,490** (NerdWallet/Bankrate, 2026)

- California premiums are significantly higher: $3,000-$5,000+ in fire-prone areas
- Average retention rate: **84% industry-wide**, 93-95% for best-in-class carriers
- Average policyholder tenure: **8-12 years** at 84% retention
- **Lifetime value: $18,000-$50,000** per policyholder (premium only, not including cross-sell)
- Silent churn costs agencies $3K-$5K per lost customer

### Does claims experience actually affect retention?

**Absolutely. This is one of the strongest data points.**

- Merely making a claim increases switching likelihood from **22% to 41%** (EIS Group)
- Among those who rate their claims experience "poor": **52% likely to leave** (JD Power 2025)
- Among those who rate it "excellent": only **4% at risk** (JD Power 2025)
- **80% of auto insurance customers with poor claims experiences have already left or plan to leave** (JD Power 2024)
- **35% of customers switch insurers after poor claims experiences** (WorldMetrics)
- A 15% reduction in claims cycle time drives approximately **25% increase in renewal rates**
- Claims processing delays cost insurers **$12 billion annually** in lost customer value (WorldMetrics)

### Is this a real financial driver or a talking point?

**It is real, but it is a slow-burn financial impact, not an immediate P&L hit.**

For a 10,000-claim wildfire event:
- If claims experience is poor: 35% switch = 3,500 lost policyholders
- At $3,000/year premium x 10 year lifetime = **$105M in lost lifetime premium**
- If AI triage improves experience and reduces switching to 15%: saves 2,000 policyholders
- **Retained lifetime value: $60M**

The problem: this value accrues over 10 years and is hard to attribute to any single technology decision. A CFO will not write a check today for retained premium in 2035. But a Chief Claims Officer making a case to the board for technology investment will absolutely cite this number.

### Evidence quality: STRONG on the correlation, WEAK on attribution to AI triage specifically

---

## 6. Existing Solutions & Market Pricing

### What are carriers currently paying for post-event intelligence?

**The market is real and growing, but pricing is opaque.**

| Vendor | Product | Pricing Model | Estimated Annual Value |
|--------|---------|---------------|----------------------|
| **ICEYE** | Flood/Wildfire/Hurricane Insights | Multi-year subscription | $500K-$2M+/year (estimated from revenue/customer count) |
| **EagleView** | Post-event aerial imagery + Assess | Per-report ($15-$100) + enterprise license | $1M-$5M/year for large carriers |
| **Verisk/Xactimate** | Claims estimating + analytics | Per-adjuster license (~$270/mo) + enterprise | $5M-$20M/year for large carriers |
| **ZestyAI** | Z-FIRE wildfire risk scoring | Per-property or subscription | $500K-$2M/year (estimated) |
| **Cape Analytics** | Aerial imagery property analytics | Subscription | Revenue: $18.3M total (est. $200K-$1M/carrier) |
| **Tractable** | AI damage assessment (auto, expanding to property) | Per-claim or subscription | Revenue: $79.4M (2024), ~$1-3M/carrier |
| **Swiss Re RDA** | Rapid Damage Assessment | Bundled with reinsurance | Included in reinsurance pricing |

**Key benchmarks:**
- Tractable: $79.4M revenue, $1B valuation, 600% revenue growth in 24 months, 20+ of top 100 auto insurers
- Cape Analytics: $18.3M revenue, 131 employees
- ICEYE: EUR 250M+ total revenue (2025), insurance is a significant but not dominant segment
- Total InsurTech AI funding: $3.3B across ~230 deals in 2025 alone

### What do carriers spend on CAT response teams?

- Large carriers spend **$5-$8M per major CAT event** on independent adjuster deployment
- Total IT spending: **5-8% of premiums** (~$227.7B globally in 2025)
- 42% of insurers have integrated AI for claims automation
- Oliver Wyman: API integration and digital capabilities deliver **2-3 percentage points of combined ratio improvement** = **$20-30M for a $1B premium carrier**

### Total annual spend on CAT claims technology

**Estimated: $2-5B across the global P&C industry** for catastrophe-specific claims technology (derived from total InsurTech market of $25.97B in 2024, with CAT/claims being ~10-20% of that spend).

### Evidence quality: MODERATE
Revenue data for private companies is estimated. Pricing is not publicly disclosed. The market clearly exists and is growing fast.

---

## 7. Regulatory Penalties

### California-specific requirements

**California has the most aggressive claims handling regulations in the country, and they are getting stricter after the 2025 fires.**

**Current requirements (CCR Title 10, Section 2695):**
- **15 days**: Acknowledge receipt of claim
- **40 days**: Accept or deny claim after receiving proof of loss
- **30 days**: Provide written status updates until determination
- **30 days**: Issue payment after claim is resolved
- Every violation is separately finable

**Post-2025 fire legislative changes (SB 876 - Disaster Recovery Reform Act):**
- **Double penalties** during declared emergencies for fair claims settlement violations
- Insurers must submit **disaster recovery plans** to CDI for advance review
- **5-day notification** to policyholders when a new adjuster is assigned
- Additional living expense limits **double** during declared disasters
- Interest applied on late total-loss payments

**Enforcement examples:**
- CDI filed an Order to Show Cause against the FAIR Plan alleging **at least 418 violations** for misrepresenting coverage and failing to investigate smoke damage claims (2025)
- State Farm under **Market Conduct Examination** for wildfire claims handling (2025)
- California Supreme Court ruling opened the door for regulators to assess larger fines per violation, including one-time violations

### Other state requirements

Most states have similar (if less aggressive) timelines. The NAIC model unfair claims settlement practices act provides the baseline, with states varying on enforcement aggressiveness.

### How AI triage helps with compliance

- Automated triage creates a **timestamped audit trail** of when each property was assessed
- AI reasoning provides **documented evidence of "reasonable investigation"** -- the legal standard
- Batch processing enables carrier to demonstrate proactive outreach within regulatory timelines
- Risk: if the AI is wrong, the carrier now has documented evidence of a flawed assessment

### Evidence quality: STRONG
Regulatory requirements are law. Enforcement is increasing. The compliance angle is real.

---

## 8. The Real Economics: Putting It Together

### For a 10,000-claim wildfire event with $3-5B insured losses

| Cost Category | Amount | AI Triage Impact | Savings |
|---------------|--------|-------------------|---------|
| **Indemnity payments** | $3-5B | Better accuracy reduces overpayment by 1-3% | $30-150M |
| **LAE (12% of losses)** | $360-600M | Reduce unnecessary field visits (30-40%) | $5-15M |
| **Claims leakage (7%)** | $210-350M | Faster, more consistent handling reduces leakage by 2-3 points | $60-150M |
| **PA/attorney cost uplift** | $50-200M | Faster contact reduces involvement by 10-20% | $5-40M |
| **Regulatory penalties** | $1-10M | Compliance documentation | $1-5M |
| **Policyholder churn** | $60-105M (lifetime) | Better experience retains 5-15% more | $10-30M |
| **Reserve miss cost** | Unquantified but material | More accurate initial reserves | Material but hard to quantify |

**Total realistic savings per event: $15M-$60M**
**(Primarily driven by leakage reduction and indemnity accuracy)**

### What would a carrier realistically pay for this tool?

Using standard software pricing heuristics (buyer pays 10-20% of value delivered):

- **Per-event pricing**: $1.5M-$6M per activated event
- **Annual subscription**: $1M-$5M/year (covering all events in portfolio)
- **Per-property pricing**: $50-$200 per property assessed
- **Comparable anchor**: ICEYE charges estimated $500K-$2M/year; EagleView charges $15-$100/report

**The sweet spot for an early-stage startup:**
- Year 1: $100K-$500K pilots with 2-3 carriers (prove the value)
- Year 2-3: $500K-$2M/year contracts (expand scope)
- At scale: $2M-$5M/year per large carrier

### Is the value proposition "save money" or "avoid risk" or "speed" or something else?

**The value proposition depends on who you are selling to:**

| Buyer | What They Care About | Value Prop |
|-------|---------------------|------------|
| **Chief Claims Officer** | Operational efficiency, cycle time, policyholder satisfaction | "Triage 10,000 claims in 4 hours instead of 4 weeks" |
| **CFO** | Reserve accuracy, LAE ratio, combined ratio | "Set accurate initial reserves within 48 hours, reduce LAE by 2 points" |
| **Chief Underwriting Officer** | Portfolio risk selection | "Identify which properties survived and why -- feed back into underwriting" |
| **Chief Risk Officer** | Regulatory compliance, reinsurance negotiation | "Documented AI assessment trail for every property, faster reinsurance recovery" |
| **CEO/Board** | Stock price, rating agency perception | "We had the fastest, most accurate CAT response in the industry" |

**The strongest pitch combines speed + accuracy + compliance:**
"Within 24 hours of a wildfire, we deliver building-by-building damage triage with physics-based reasoning -- so your adjusters know who to call first, your actuaries can set accurate reserves, and your regulators see a documented investigation trail."

---

## 9. Honest Assessment: Where Is the Evidence Weak?

### Strong evidence (can cite confidently):
- Claims leakage is 5-10% of total claims payments ($67B/year industry-wide)
- LAE is 12% of homeowner losses
- Attorney-involved claims cost 390% more
- 52% of customers with poor claims experience leave (JD Power)
- California is doubling regulatory penalties during disasters
- Tractable ($79.4M revenue) and others prove carriers will pay for AI claims tools

### Moderate evidence (directionally correct, not precisely quantified):
- Faster first contact reduces PA/attorney involvement (logical, practitioner-confirmed, no RCT)
- AI triage can reduce field visits by 30-40% (depends on regulatory acceptance of desk review)
- AI can reduce leakage by 2-3 percentage points (PwC estimate, not CAT-specific)
- Reserve accuracy improves with building-level data (no published studies)

### Weak evidence (assumptions, not data):
- Specific dollar savings per event ($15-60M) -- this is our model, not an industry benchmark
- Per-carrier willingness to pay $1-5M/year -- no published pricing data for comparable tools
- The causal chain from "AI triage" to "reduced attorney involvement" -- no one has published a controlled study
- Whether Sir's current 60.7% precision is good enough to deliver any of these benefits (it is not -- needs to be >85% for carrier trust)

### The gap Sir must fill through customer conversations:
1. **"How many of your claims involve PAs or attorneys after a wildfire?"** -- No one publishes this. Carriers know their own numbers.
2. **"What does your CAT response operation actually cost per event?"** -- Internal data only.
3. **"Would you trust AI triage for desk review of no-damage/minor-damage claims?"** -- Regulatory comfort level varies.
4. **"What are you currently paying ICEYE/EagleView/other vendors?"** -- Competitive intelligence.
5. **"Is your #1 post-event pain speed, accuracy, cost, or compliance?"** -- Determines the pitch.

---

## 10. Bottom Line

**This is a painkiller, not a vitamin.** The evidence supports it across multiple dimensions:

1. **The pain is real**: $67B/year in leakage, 12% LAE ratios, 390% cost uplift from attorneys, 52% customer churn from poor claims experience, and regulators doubling fines.

2. **The market exists**: Tractable ($79.4M revenue, $1B valuation), ICEYE ($250M+ revenue), EagleView/Verisk partnership, Cape Analytics ($18.3M revenue) -- carriers are already paying for post-event intelligence.

3. **The timing is perfect**: The 2025 Palisades/Eaton fires ($28-35B insured losses, 40,000+ claims) have created unprecedented regulatory and public pressure on carriers to handle wildfire claims faster and better. California is literally doubling penalties.

4. **The differentiation is real**: ICEYE provides sensor data (what happened). Verisk/EagleView provide imagery and estimates. ZestyAI provides risk scores. **Nobody provides physics-based reasoning about WHY a specific building is at risk and WHAT to do about it** -- which is what adjusters actually need to prioritize their response.

**But the honest caveats:**
- Sir's 60.7% precision is a prototype, not a product. Carriers will not pay for accuracy below ~85%.
- The biggest value (leakage reduction, attorney avoidance) requires the carrier to change their operational workflow, not just buy a data feed. That is a harder sell.
- The market has well-funded competitors (ICEYE: $2.8B valuation, 62 satellites; Bellwether: backed by Alphabet/Google X). Sir is not competing on data -- he is competing on reasoning.
- The per-event economics ($15-60M savings) are compelling but only if the tool actually works at scale. One bad triage that leads to a regulatory violation or missed total loss could destroy carrier trust.

**Net assessment: Build this, but sell it as an operational workflow tool (triage + reasoning + compliance), not as a data product. The data layer is a commodity. The intelligence layer is the moat.**

---

## Sources

### Claims Leakage
- [Understanding Claims Leakage | VCA Software](https://vcasoftware.com/claims-leakage/)
- [Eliminating Claims Leakage | Spear Technologies](https://www.spear-tech.com/eliminating-claims-leakage/)
- [Claims Leakage Detection | Regure](https://www.getregure.com/blog/claims-leakage-detection/)
- [EY: Tackling Indemnity and Leakage in P&C Litigated Claims](https://www.ey.com/en_us/insights/insurance/claims-litigation)
- [Insurance System Integration: Why 87% of IT Spend Is Wasted | GenasysTech](https://www.genasystech.com/insurance-system-integration-hidden-cost/)

### LAE and Adjuster Costs
- [Industry Insured Losses for Los Angeles Wildfires | Milliman](https://www.milliman.com/en/insight/industry-insured-losses-for-los-angeles-wildfires)
- [Insurance Adjuster Fee Schedules | AdjusterPro](https://adjusterpro.com/fee-schedules/)
- [Independent Claims Adjuster Fee Schedules | Major Adjusters](https://majoradjusters.com/independent-claims-adjuster-fee-schedules/)
- [What Happens When CAT Adjusters Are Deployed | RoofPredict](https://roofpredict.com/blog/what-happens-when-cat-adjusters-are-deployed)
- [LAE Rising | RoofMarketplace](https://roofmarketplace.com/how-roofmarketplace-reduces-loss-adjustment-expense/)

### Attorney/PA Involvement and Social Inflation
- [How to Minimize Litigation Impact with AI | CLARA Analytics](https://claraanalytics.com/blog/how-to-minimize-litigation-impact-with-ai/)
- [How to Reduce Litigation Costs | CLARA Analytics](https://claraanalytics.com/blog/how-to-reduce-litigation-costs-in-your-claims-process/)
- [Swiss Re sigma 4/2024: Social Inflation](https://www.swissre.com/institute/research/sigma-research/sigma-2024-04-social-inflation.html)
- [Social Inflation Drives 57% Surge | Risk & Insurance](https://riskandinsurance.com/social-inflation-drives-57-surge-in-us-liability-claims-over-a-decade/)
- [Legal System Abuse Drives $230B in Losses | Triple-I / CAS](https://www.iii.org/press-release/legal-system-abuse-not-just-economic-inflation-drives-liability-insurance-losses-by-more-than-230-billion-over-past-10-years-new-triple-i-casualty-actuary-society-analysis-shows-103025)
- [Public Adjusters: Tread Cautiously | United Policyholders](https://uphelp.org/public-adjusters-can-help-consumers-with-fire-claims-but-tread-cautiously/?print=print)

### Policyholder Retention
- [2025 US Claims Digital Experience Study | JD Power](https://www.jdpower.com/business/press-releases/2025-us-claims-digital-experience-study)
- [2024 US Auto Claims Satisfaction Study | JD Power](https://www.jdpower.com/business/press-releases/2024-us-auto-claims-satisfaction-study)
- [Insurance Customer Retention Statistics | Insurance Back Office Hub](https://insurancebackofficehub.com/insurance-retention-statistics)
- [Customer Satisfaction in Insurance | EIS Group](https://www.eisgroup.com/customer-satisfaction-in-insurance/)
- [Insurance Claims Industry Statistics | WorldMetrics](https://worldmetrics.org/insurance-claims-industry-statistics/)

### Regulatory
- [California Fair Claims Settlement Practices Regulations | CDI](https://www.insurance.ca.gov/01-consumers/130-laws-regs-hearings/05-CCR/fair-claims-regs.cfm)
- [SB 876: Disaster Recovery Reform Act | Insurance Journal](https://www.insurancejournal.com/news/west/2026/01/07/853449.htm)
- [CDI Legal Action Against FAIR Plan | CDI Press Release](https://www.insurance.ca.gov/0400-news/0100-press-releases/2025/release054-2025.cfm)
- [California Claims Handling Requirements | Property Insurance Coverage Law](https://www.propertyinsurancecoveragelaw.com/blog/california-claims-handling-requirements/)
- [Wildfire Claims: Delay, Deny, Defend? | Insurance Journal](https://www.insurancejournal.com/news/west/2025/09/02/837381.htm)

### Market and Competitors
- [Tractable Revenue and Funding | GetLatka](https://getlatka.com/companies/tractable.ai)
- [Cape Analytics Revenue | Growjo](https://growjo.com/company/Cape_Analytics)
- [Global InsurTech Funding Report 2026 | BeInsure](https://beinsure.com/global-insurtech-funding-role-of-ai/)
- [InsurTech Market Size | Precedence Research](https://www.precedenceresearch.com/insurtech-market)
- [ICEYE Insurance Solutions](https://www.iceye.com/solutions/insurance)

### CAT Event Data
- [Verisk: Palisades and Eaton Fire Loss Estimates](https://www.verisk.com/company/newsroom/verisk-estimates-industry-insured-losses-for-the-palisades-and-eaton-fires-will-fall-between-usd-28-billion-and-usd-35-billion/)
- [CDI: $22.4B in Insurance Payments | CDI Alert](https://www.insurance.ca.gov/0400-news/0102-alerts/2025/$22-4-Billion-in-Insurance-Payments-are.cfm)
- [Swiss Re sigma 1/2025: Natural Catastrophes](https://www.swissre.com/institute/research/sigma-research/sigma-2025-01-natural-catastrophes-trend.html)
- [Insured Cat Losses 2025 | Swiss Re](https://www.reinsurancene.ws/2025-insured-nat-cat-losses-to-exceed-100bn-but-down-24-year-on-year-swiss-re/)

### AI in Insurance
- [McKinsey: The Future of AI in Insurance](https://www.mckinsey.com/industries/financial-services/our-insights/the-future-of-ai-in-the-insurance-industry)
- [McKinsey: Gen AI Insurance Use Cases](https://www.mckinsey.com/industries/financial-services/our-insights/reimagining-insurance-with-a-comprehensive-approach-to-gen-ai)
- [McKinsey: AI Implications for Insurance Investors](https://www.mckinsey.com/industries/financial-services/our-insights/ai-in-insurance-understanding-the-implications-for-investors)
- [Aviva: AI Saved GBP 60M in Claims | McKinsey](https://www.mckinsey.com/industries/financial-services/our-insights/the-future-of-ai-in-the-insurance-industry)

---

## Related Documents

- [[ICEYE_COMPETITIVE_ANALYSIS]] -- ICEYE as data supplier, not competitor
- [[SWISS_RE_BELLWETHER_ANALYSIS]] -- Swiss Re's Bellwether wildfire model and CatNet ecosystem
- [[EXISTING_SYSTEMS_COMPETITIVE_RESEARCH]] -- Full competitive landscape
- [[BUILDING_DAMAGE_FEATURES_RESEARCH]] -- Physics-based features for damage prediction
- [[DOMAIN_MASTERY_WUI_DAMAGE_PREDICTION]] -- Agent architecture and differentiation
- [[WILDFIRE_DATA_SOURCES_INVENTORY]] -- 57+ data sources available
